"""Operator-controlled settings."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_root: Path

    @classmethod
    def from_environment(cls) -> "Settings":
        default = Path(__file__).resolve().parents[3] / "data"
        return cls(Path(os.environ.get("DICOM_COPILOT_DATA_ROOT", default)).resolve())
