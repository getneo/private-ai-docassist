import csv
import logging
import os
import re
from io import StringIO
from pathlib import Path
from threading import get_ident

from .domain import Section

DOCUMENT_TYPES = {".md", ".txt", ".csv", ".pdf", ".docx"}


def read_passages(path, on_pdf_warning=None):
    extension = path.suffix.lower()
    if extension == ".pdf":
        try:
            from pypdf import PdfReader
            from pypdf.errors import PdfReadError
        except ImportError as error:
            raise ValueError("Run uv sync --locked to read PDF files.") from error
        logger = logging.getLogger("pypdf._reader")
        thread_id = get_ident()

        def record_recovery(record):
            if record.thread == thread_id and record.getMessage().startswith(
                "Ignoring wrong pointing object "
            ):
                on_pdf_warning()
                return False
            return True

        if on_pdf_warning is not None:
            logger.addFilter(record_recovery)
        try:
            reader = PdfReader(path)
            for number, page in enumerate(reader.pages, 1):
                yield f"Page {number}", page.extract_text() or ""
        except PdfReadError as error:
            raise ValueError(f"Could not read {path.name}: {error}") from error
        finally:
            if on_pdf_warning is not None:
                logger.removeFilter(record_recovery)
        return
    if extension == ".docx":
        try:
            from docx import Document
            from docx.opc.exceptions import PackageNotFoundError
        except ImportError as error:
            raise ValueError("Run uv sync --locked to read Word files.") from error
        try:
            document = Document(path)
        except PackageNotFoundError as error:
            raise ValueError(
                f"Could not open {path.name} as a Word document."
            ) from error
        heading, paragraphs = path.stem, []
        for block in document.iter_inner_content():
            if hasattr(block, "paragraph_format"):
                if block.style and block.style.name.startswith("Heading "):
                    yield heading, "\n".join(paragraphs)
                    heading, paragraphs = block.text, []
                else:
                    paragraphs.append(block.text)
            else:
                paragraphs.extend(
                    " | ".join(cell.text for cell in row.cells) for row in block.rows
                )
        yield heading, "\n".join(paragraphs)
        return
    contents = path.read_text(encoding="utf-8-sig").strip()
    if extension == ".csv":
        rows = csv.reader(StringIO(contents, newline=""), strict=True)
        headers = next(rows, [])
        for number, row in enumerate(rows, 2):
            if not any(cell.strip() for cell in row):
                continue
            yield (
                f"Row {number}",
                " | ".join(
                    f"{headers[i]}: {cell}" if i < len(headers) else cell
                    for i, cell in enumerate(row)
                ),
            )
        return
    for block in re.split(r"(?m)(?=^#{1,6} )", contents):
        first, _, rest = block.strip().partition("\n")
        if re.match(r"^#{1,6} ", first):
            yield first.lstrip("# ").strip(), rest.strip()
        else:
            yield path.stem, block.strip()


def scan_documents(folder):
    def fail_walk(error):
        raise error

    files, sections, report = [], [], []
    for directory, dirs, names in os.walk(folder, onerror=fail_walk):
        dirs[:] = sorted(name for name in dirs if not name.startswith("."))
        for filename in sorted(names):
            if filename.startswith(("~$", ".")):
                continue
            path = Path(directory) / filename
            if path.is_symlink() or not path.is_file():
                continue
            name = path.relative_to(folder).as_posix()
            entry = {"file": name, "status": "unsupported"}
            report.append(entry)
            if path.suffix.lower() not in DOCUMENT_TYPES:
                continue
            pending = []

            def mark_pdf_recovery():
                entry["detail"] = (
                    "PDF has damaged internal references. Check the extracted text or export a fresh copy."
                )

            try:
                for heading, body in read_passages(path, mark_pdf_recovery):
                    remaining = body.strip()
                    while remaining:
                        end = len(remaining)
                        if end > 1200:
                            boundary = max(
                                remaining.rfind(" ", 0, 1200),
                                remaining.rfind("\n", 0, 1200),
                            )
                            end = boundary if boundary >= 600 else 1200
                        pending.append(
                            Section(
                                f"S{len(sections) + len(pending) + 1}",
                                name,
                                heading,
                                remaining[:end].strip(),
                            )
                        )
                        if end == len(remaining):
                            break
                        remaining = remaining[max(1, end - 150) :].lstrip()
            except Exception as error:
                # Treat parser failures as file-local and discard any partial passages.
                if isinstance(error, MemoryError):
                    raise
                entry["status"] = "unreadable"
                for kind, detail in (
                    (PermissionError, "Access denied."),
                    (UnicodeError, "Text must be encoded as UTF-8."),
                    (csv.Error, "Invalid CSV."),
                    (Exception, "The parser could not read this file."),
                ):
                    if isinstance(error, kind):
                        entry["detail"] = detail
                        break
                continue
            if pending:
                files.append(name)
                sections.extend(pending)
                entry["status"] = "indexed"
            else:
                entry["status"] = (
                    "needs_ocr" if path.suffix.lower() == ".pdf" else "empty"
                )
    return files, sections, report


def load_documents(folder):
    files, sections, _ = scan_documents(folder)
    if not sections:
        raise ValueError("The selected documents contain no extractable text.")
    return files, sections
