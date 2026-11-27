# Private AI Document Assistant

Ask questions about one local document folder and inspect the passages behind each answer. The app serves one desktop user at 127.0.0.1. Document parsing, retrieval and model inference run on that computer.

## Run

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the project directory.

```sh
uv sync --locked
uv run --locked app.py --lookup
```

On a fresh checkout create `data/documents/` and add a supported document. Open http://127.0.0.1:8765 and press Ctrl+C in the terminal to stop.

## Ask in everyday language

Start Ollama with local-only operation enabled. Install the models named in config.json, or choose installed equivalents. For the supplied configuration run `ollama pull embeddinggemma` and `ollama pull gemma4:26b` if needed. Start with `uv run --locked app.py`. Check for **hybrid search** beside the question button. Downloading models requires network access. After installation the app uses the local runtime.

In **Folder profile**, describe the collection and preferred sources. Define abbreviations one per line, such as `POD = proof of delivery`. Save once. Abbreviations expand matching queries immediately. The chat model receives the notes as context and must cite document passages. Review the displayed excerpts before acting on an answer.

## Add documents while the app is running

In **Upload files**, choose one or more files up to 25 MiB each. Uploads copy to `data/documents/`. Existing filenames are protected from overwrites. The managed folder refreshes automatically when it is active. From another folder, choose **Open managed folder** to search the uploads.

In **Change document folder**, enter an absolute local path and choose **Open folder**. The app reads that folder in place and keeps the current index available during validation. If the folder has no searchable documents or indexing fails, the current folder stays active. A successful switch loads that folder’s saved profile. Restarting uses the folder in the startup configuration.

## Configuration and files

| Setting | Purpose |
| --- | --- |
| documents | Source directory, relative to the config file or absolute. Defaults to data/documents. |
| variants | Optional JSON file mapping individual words to a common term. The default data folder uses variants.example.json when unset. |
| ollama, model | Enable generation and select the local chat model. |
| embedding_model | Select a local embedding model for hybrid retrieval in AI mode. Omit or set to null for keyword retrieval. |

`uv run --locked app.py --help` lists CLI overrides. Keep private configuration under `data/` and launch with `--config data/local.json`. After adding, changing or removing files, click **Refresh documents**. The panel shows which files passed validation and what needs attention. Restart after changing a model or configuration. Folder profiles apply immediately and live under `data/profiles/`.

Supported formats include Markdown, plain text, UTF-8 CSV with headings, DOCX paragraphs and tables, and PDFs with extractable text. Apply OCR to scanned PDFs first. Files are split into passages, each associated with a filename and heading, page or row. Answers target passage lookup. Whole-folder counts and totals require a separate structured extraction workflow.

## Development checks

After syncing, install the Git hook with `uv run --locked pre-commit install`. It checks staged Python files with Ruff and scans staged text files with detect-secrets. Run all hooks manually with `uv run --locked pre-commit run --all-files`.

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m unittest discover -s tests -v
```

Edit dependency ranges in `pyproject.toml` and commit `uv.lock` with the change. To audit runtime dependencies, export the locked runtime set with `uv export --locked --no-dev --no-emit-project --no-hashes --output-file <temporary-file>`, then run `uv run --locked pip-audit --disable-pip --no-deps -r <temporary-file>`. GitHub Actions runs these checks on Python 3.10 and 3.13.

## Maintenance

- [Architecture and design decisions](docs/design.md)
- [Operations, security and recovery](docs/operations.md)
- [HTTP API and development checks](docs/api.md)
- [Design review and SQLite proposal](docs/design-review.md)
- [Development tracker](docs/development-tracker.md)
- [Launch roadmap and timeline](docs/roadmap.md)
- [Project file guide and application workflow](docs/file-guide.md)
