from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from dicom_copilot.api.app import create_app
from dicom_copilot.core.settings import Settings
from dicom_copilot.repositories.local import LocalDataRepository

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repository():
    return LocalDataRepository(ROOT / "data")


@pytest.fixture
def client():
    with TestClient(create_app(Settings(ROOT / "data"))) as value:
        yield value
