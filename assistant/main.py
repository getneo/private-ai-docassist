"""Compose the local document store, retrieval service and web application."""

import csv
import http.client
import sys
from functools import partial

from waitress import create_server

from .catalog import Catalog, Index
from .config import ROOT, parse_settings
from .documents import scan_documents
from .ollama import embed, model_answer, require_local_model
from .profile import FolderProfile
from .search import DocumentSearch, HybridSearch
from .uploads import MAX_UPLOAD
from .web import create_app


def main():
    settings = parse_settings()
    try:

        def build(files, sections, require_hybrid=False):
            search = DocumentSearch(sections, settings.variants)
            retrieval = "keyword"
            if settings.embedding and sections:
                try:
                    require_local_model(settings.embedding)
                    search = HybridSearch(
                        sections, search, partial(embed, settings.embedding)
                    )
                    retrieval = "hybrid"
                except (
                    OSError,
                    ValueError,
                    http.client.HTTPException,
                    AttributeError,
                    TypeError,
                ):
                    if require_hybrid:
                        raise
                    print(
                        "Semantic search unavailable. Using keyword search.",
                        file=sys.stderr,
                    )
            return Index(search, files, retrieval)

        files, sections, report = scan_documents(settings.folder)
        index = build(files, sections)
        index = Index(index.search, index.files, index.retrieval, settings.folder)
        catalog = Catalog(index, report, scan_documents, build)
        generate = None
        if settings.model:
            generate = partial(model_answer, model=settings.model)
        profile = FolderProfile(ROOT / "data" / "profiles", settings.folder)
        app = create_app(
            index.search,
            index.files,
            settings,
            index.retrieval,
            profile,
            generate,
            catalog=catalog,
            managed_folder=ROOT / "data" / "documents",
        )
        server = create_server(
            app,
            host="127.0.0.1",
            port=settings.port,
            threads=4,
            connection_limit=32,
            max_request_body_size=MAX_UPLOAD,
            max_request_header_size=8192,
        )
        print(
            f"Open http://127.0.0.1:{settings.port} · {index.retrieval} search",
            flush=True,
        )
        try:
            server.run()
        finally:
            server.close()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"Could not start the document assistant: {error}")
