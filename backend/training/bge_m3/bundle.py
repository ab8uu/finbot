"""Pack what Colab needs into one zip: ``python -m training.bge_m3.bundle`` (from backend/).

The repository is private, so Colab cannot clone it. The notebook asks for this
zip instead: the training modules, the generated pairs and corpus, and the M4
retrieval questions the result is also scored on - nothing from the application.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
RETRIEVAL_SET = Path("tests") / "fixtures" / "retrieval" / "questions.json"
OUTPUT = BACKEND / "dist" / "bge-m3-training.zip"


def bundle(output: Path = OUTPUT) -> Path:
    """Write the zip and return its path."""
    package = BACKEND / "training"
    files = [
        package / "__init__.py",
        *sorted((package / "bge_m3").glob("*.py")),
        *sorted((package / "bge_m3" / "data").glob("*.jsonl")),
        BACKEND / RETRIEVAL_SET,
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(BACKEND).as_posix())
    return output


if __name__ == "__main__":
    print(bundle())  # noqa: T201 - a command-line tool's summary
