"""Read-only filesystem repository and future adapter contract."""

import json
import re
from pathlib import Path
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, TypeAdapter

from dicom_copilot.models.contracts import Scenario
from dicom_copilot.models.domain import DataSource, Evidence, IncidentRecord, PrintJob

T = TypeVar("T", bound=BaseModel)


class RepositoryError(Exception):
    """Corrupt or unavailable server-owned data."""


class RecordNotFound(RepositoryError):
    """Identifier does not exist."""


class DataRepository(Protocol):
    def read_json(self, reference: str) -> Any: ...
    def read_text(self, reference: str) -> str: ...
    def evidence(self) -> list[Evidence]: ...
    def sources(self) -> list[DataSource]: ...
    def scenarios(self) -> list[Scenario]: ...
    def scenario(self, scenario_id: str) -> Scenario: ...
    def print_job(self, job_id: str) -> PrintJob: ...
    def incident(self, incident_id: str) -> IncidentRecord: ...


def contained_path(root: Path, reference: str) -> Path:
    if not reference or "\\" in reference or ":" in reference:
        raise ValueError("Invalid repository reference")
    relative = Path(reference)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Invalid repository reference")
    root = root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Reference leaves repository")
    return path


class LocalDataRepository:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def read_json(self, reference: str):
        try:
            return json.loads(self.read_text(reference))
        except ValueError as exc:
            raise RepositoryError("Repository JSON invalid") from exc

    def read_text(self, reference: str) -> str:
        try:
            path = contained_path(self.root, reference)
            if path.stat().st_size > 4_000_000:
                raise RepositoryError("Artifact exceeds size limit")
            return path.read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            raise RepositoryError("Repository artifact unavailable") from exc

    def _list(self, reference: str, model: type[T]) -> list[T]:
        try:
            return TypeAdapter(list[model]).validate_python(self.read_json(reference))
        except ValueError as exc:
            raise RepositoryError("Invalid repository schema") from exc

    def sources(self) -> list[DataSource]:
        return self._list("source_manifest.json", DataSource)

    def scenarios(self) -> list[Scenario]:
        return self._list("shared/scenarios.json", Scenario)

    def scenario(self, scenario_id: str) -> Scenario:
        for item in self.scenarios():
            if item.scenario_id == scenario_id:
                return item
        raise RecordNotFound("Scenario not found")

    def _record(self, directory: str, identifier: str, model: type[T]) -> T:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", identifier):
            raise RecordNotFound("Invalid identifier")
        reference = f"{directory}/{identifier}.json"
        if not contained_path(self.root, reference).is_file():
            raise RecordNotFound("Record not found")
        try:
            return model.model_validate(self.read_json(reference))
        except ValueError as exc:
            raise RepositoryError("Invalid record schema") from exc

    def print_job(self, job_id: str) -> PrintJob:
        return self._record("diagnostic/print_jobs", job_id, PrintJob)

    def incident(self, incident_id: str) -> IncidentRecord:
        return self._record("incidents/synthetic_incidents", incident_id, IncidentRecord)

    def evidence(self) -> list[Evidence]:
        return self._list("shared/evidence.json", Evidence)
