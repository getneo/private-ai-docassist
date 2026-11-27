from dataclasses import dataclass


@dataclass(frozen=True)
class Section:
    id: str
    file: str
    heading: str
    text: str

    def as_source(self):
        return {
            "id": self.id,
            "file": self.file,
            "heading": self.heading,
            "text": self.text,
        }
