import argparse
import json
from dataclasses import dataclass
from pathlib import Path

from .search import words

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config.json"
DEFAULT_MODEL = "qwen3:4b-instruct"


@dataclass(frozen=True)
class Settings:
    folder: Path
    variants: dict
    model: str | None
    embedding: str | None
    port: int


def read_object(path):
    with path.open(encoding="utf-8-sig") as file:
        value = json.load(file)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object.")
    return value


def load_variants(path):
    variants = {}
    for variant, canonical in read_object(path).items():
        if (
            not isinstance(canonical, str)
            or len(words(variant)) != 1
            or len(words(canonical)) != 1
        ):
            raise ValueError(
                f"{path}: each search variant must map one word to one word."
            )
        variants[words(variant)[0]] = words(canonical)[0]
    return variants


def parse_settings():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="Read settings from a JSON file")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--ollama", action="store_true", help="Use an installed local Ollama model"
    )
    mode.add_argument("--lookup", action="store_true", help="Use keyword search only")
    parser.add_argument("--model", help="Ollama model name or tag from ollama list")
    parser.add_argument(
        "--documents", type=Path, help="Use a different local document folder"
    )
    parser.add_argument(
        "--variants", type=Path, help="Read optional word mappings from a JSON file"
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Use a port between 1024 and 65535.")
    try:
        config_path = (args.config or DEFAULT_CONFIG).expanduser().resolve()
        config = read_object(config_path) if args.config or config_path.exists() else {}
        unknown = config.keys() - {
            "documents",
            "variants",
            "model",
            "ollama",
            "embedding_model",
        }
        if unknown:
            raise ValueError(
                f"Unknown configuration setting(s): {', '.join(sorted(unknown))}."
            )
        for key in ("documents", "variants", "model", "embedding_model"):
            value = config.get(key)
            if value is not None and (not isinstance(value, str) or not value.strip()):
                raise ValueError(
                    f"Configuration setting '{key}' must be a non-empty string or null."
                )
        if not isinstance(config.get("ollama", False), bool):
            raise ValueError("Configuration setting 'ollama' must be true or false.")
        folder = args.documents or (
            config_path.parent / Path(config["documents"]).expanduser()
            if config.get("documents")
            else ROOT / "data" / "documents"
        )
        folder = folder.expanduser().resolve()
        sample = folder == (ROOT / "data" / "documents").resolve()
        variants_path = args.variants or (
            config_path.parent / Path(config["variants"]).expanduser()
            if config.get("variants")
            else ROOT / "variants.example.json"
            if sample
            else None
        )
        variants = load_variants(variants_path.expanduser()) if variants_path else {}
        model = (args.model or config.get("model") or DEFAULT_MODEL).strip()
        if not model or any(character.isspace() for character in model):
            raise ValueError("Use a model name from ollama list.")
        if ":" not in model.rsplit("/", 1)[-1]:
            model += ":latest"
        if not args.lookup and (args.ollama or args.model or config.get("ollama")):
            selected_model = model
        else:
            selected_model = None
        embedding = config.get("embedding_model") if selected_model else None
        if embedding and ":" not in embedding.rsplit("/", 1)[-1]:
            embedding += ":latest"
        return Settings(folder, variants, selected_model, embedding, args.port)
    except (OSError, ValueError) as error:
        parser.error(str(error))
