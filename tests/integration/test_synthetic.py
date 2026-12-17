import hashlib
from pathlib import Path

from dicom_copilot.harness.validation import validate_data
from dicom_copilot.simulator.synthetic import generate_synthetic_data


def snapshot(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in root.rglob("*")
        if path.is_file()
    }


def test_generation_is_byte_reproducible_and_seeded(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    generate_synthetic_data(first / "data", first / "evaluations", seed=42)
    generate_synthetic_data(second / "data", second / "evaluations", seed=42)
    assert snapshot(first) == snapshot(second)
    generate_synthetic_data(second / "data", second / "evaluations", seed=43)
    assert snapshot(first) != snapshot(second)


def test_committed_corpus_is_consistent(repository):
    root = repository.root.parent
    assert validate_data(repository.root, root / "evaluations/datasets") == []


def test_successful_control_has_different_supported_profile(repository):
    details = repository.scenario("SCN-015")
    mr, ct = [repository.read_json(ref) for ref in details.configuration_references]
    assert mr["film_size_id"] == "8INX10IN"
    assert ct["film_size_id"] == "14INX17IN"
    assert repository.print_job("JOB-015").status == "failed"
    assert repository.print_job("JOB-015-CT").status == "succeeded"
