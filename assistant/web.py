"""WSGI boundary for the single-user browser client."""

import http.client
import json
from http import HTTPStatus
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import parse_qs

from .catalog import Index
from .profile import FolderProfile
from .service import answer_question
from .uploads import MAX_UPLOAD, save_upload

STATIC = Path(__file__).with_name("static")
MAX_BODY = 32768
SAMPLE_FILES = {"supplier-claims.md", "sample-loans.md", "design-desk.md"}


def create_app(
    search,
    files,
    settings,
    retrieval,
    profile,
    generate=None,
    *,
    catalog=None,
    managed_folder=None,
):
    host = f"127.0.0.1:{settings.port}"
    assets = {
        route: (mime, (STATIC / name).read_bytes())
        for route, name, mime in [
            ("/", "index.html", "text/html; charset=utf-8"),
            ("/app.js", "app.js", "text/javascript; charset=utf-8"),
            ("/app.css", "app.css", "text/css; charset=utf-8"),
        ]
    }
    inference_slot = BoundedSemaphore(1)

    def dispatch(env):
        method, path = env["REQUEST_METHOD"], env["PATH_INFO"]
        if env.get("HTTP_HOST") != host:
            return 403, {"error": "Use the local address printed at startup."}
        if method == "GET" and path in assets:
            return 200, assets[path]
        index, report, refresh_state, message = (
            catalog.snapshot()
            if catalog
            else (
                Index(search, files, retrieval),
                [{"file": file, "status": "indexed"} for file in files],
                "ready",
                "",
            )
        )
        active_profile = (
            FolderProfile(profile.directory, index.folder) if index.folder else profile
        )
        folder = str(index.folder) if index.folder else None
        if method == "GET" and path == "/api/health":
            return 200, {"status": "ready", "retrieval": index.retrieval}
        if method == "GET" and path == "/api/session":
            return 200, {
                "mode": "ollama" if settings.model else "search",
                "model": settings.model,
                "sample": SAMPLE_FILES.issubset(index.files),
                "files": index.files,
                "profile": active_profile.read(),
                "folder": folder,
                "managed_folder": str(managed_folder) if managed_folder else None,
                "retrieval": index.retrieval,
                "documents": report,
                "refresh_state": refresh_state,
                "refresh_message": message,
            }
        if path not in {"/api/ask", "/api/profile"} and not (
            catalog and path in {"/api/refresh", "/api/folder", "/api/upload"}
        ):
            return 404, {"error": "Unknown endpoint."}
        if method != "POST":
            return 405, {"error": "Use POST."}
        if env.get("HTTP_ORIGIN") != f"http://{host}":
            return 403, {"error": "Submit from the local app."}
        if path == "/api/upload":
            if managed_folder is None:
                return 404, {"error": "Uploads are unavailable."}
            try:
                length = int(env.get("CONTENT_LENGTH") or 0)
                if not 0 <= length <= MAX_UPLOAD:
                    return 413, {"error": "Files must be at most 25 MiB."}
                (name,) = parse_qs(env.get("QUERY_STRING", ""), errors="strict").get(
                    "name", []
                )
                save_upload(managed_folder, name, env["wsgi.input"], length)
            except FileExistsError:
                return 409, {"error": "A file with this name already exists."}
            except (ValueError, UnicodeError):
                return 400, {"error": "Invalid file name or incomplete upload."}
            except OSError:
                return 503, {"error": "Could not save the uploaded file."}
            return 201, {"file": name}
        if env.get("CONTENT_TYPE", "").partition(";")[0].lower() != "application/json":
            return 415, {"error": "Expected JSON."}
        try:
            length = int(env.get("CONTENT_LENGTH") or 0)
            if length > MAX_BODY:
                return 413, {"error": "Request too large."}
            if length <= 0:
                raise ValueError
            data = json.loads(env["wsgi.input"].read(length))
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return 400, {"error": "Expected a JSON object."}
        if path in {"/api/folder", "/api/refresh"}:
            target = None
            if path == "/api/folder":
                selected = data.get("folder")
                if not isinstance(selected, str) or not selected.strip():
                    return 400, {"error": "Enter a local folder path."}
                try:
                    target = Path(selected.strip()).expanduser()
                    if not target.is_absolute() or not target.is_dir():
                        return 400, {
                            "error": "Enter the full path to an existing local folder."
                        }
                    target = target.resolve(strict=True)
                except (OSError, RuntimeError, ValueError):
                    return 400, {"error": "Could not open that folder."}
            if catalog.refresh(target):
                return 202, {"refresh_state": "running"}
            return 409, {"error": "A refresh is already running."}
        if path == "/api/profile":
            notes = data.get("profile")
            if not isinstance(notes, str) or len(notes) > 2000:
                return 400, {"error": "Enter up to 2000 characters."}
            try:
                notes.encode("utf-8")
            except UnicodeError:
                return 400, {"error": "Invalid profile text."}
            if folder is not None and data.get("folder") != folder:
                return 409, {
                    "error": "The active folder changed. Reload before saving."
                }
            active_profile.save(notes.strip())
            return 200, {"saved": True}
        question = data.get("question")
        if not isinstance(question, str) or not 0 < len(question.strip()) <= 600:
            return 400, {"error": "Enter a question of 1 to 600 characters."}
        if not inference_slot.acquire(blocking=False):
            return 429, {
                "error": "Another question is being processed. Try again shortly."
            }
        try:
            return 200, answer_question(
                index.search, question.strip(), generate, active_profile.read()
            )
        except (http.client.HTTPException, ValueError, OSError):
            return 503, {
                "error": "Search is unavailable. Check the local runtime and retry."
            }
        finally:
            inference_slot.release()

    def application(env, start_response):
        try:
            status, result = dispatch(env)
        except OSError:
            status, result = (
                503,
                {"error": "Could not access the local folder profile."},
            )
        if isinstance(result, tuple):
            mime, body = result
        else:
            mime, body = "application/json", json.dumps(result).encode()
        headers = [
            ("Content-Type", mime),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            (
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'self'; "
                "img-src data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
            ),
        ]
        start_response(f"{status} {HTTPStatus(status).phrase}", headers)
        return [body]

    return application
