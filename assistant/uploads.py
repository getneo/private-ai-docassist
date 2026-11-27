"""Copy browser uploads into the managed document folder without overwriting files."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

MAX_UPLOAD = 25 * 1024 * 1024


def save_upload(folder, name, stream, length):
    if (
        not name
        or name.startswith((".", "~$"))
        or len(os.fsencode(name)) > 240
        or any(c in '/\\:<>"|?*' or ord(c) < 32 for c in name)
        or name.endswith((" ", "."))
        or Path(name).is_reserved()
    ):
        raise ValueError("Invalid file name.")
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    with NamedTemporaryFile(dir=folder, prefix=".", delete=False) as upload:
        temporary = Path(upload.name)
        try:
            while length:
                block = stream.read(min(length, 65536))
                if not block:
                    raise ValueError("Upload was incomplete.")
                upload.write(block)
                length -= len(block)
            upload.close()
            os.link(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
