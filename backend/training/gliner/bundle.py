"""Pack what Colab needs into one zip: ``python -m training.gliner.bundle`` (from backend/).

The repository is private, so Colab cannot clone it. The notebook asks for this
zip instead: the training modules, the three data splits and the pretrained
model's baseline report - nothing from the application.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
BASELINE = BACKEND.parent / "docs" / "evaluation" / "gliner-baseline.json"
OUTPUT = BACKEND / "dist" / "gliner-training.zip"


def bundle(output: Path = OUTPUT) -> Path:
    """Write the zip and return its path."""
    package = BACKEND / "training"
    files = [
        package / "__init__.py",
        *sorted((package / "gliner").glob("*.py")),
        *sorted((package / "gliner" / "data").glob("*.jsonl")),
    ]
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(BACKEND).as_posix())
        archive.write(BASELINE, "gliner-baseline.json")
    return output


if __name__ == "__main__":
    print(bundle())  # noqa: T201 - a command-line tool's summary
