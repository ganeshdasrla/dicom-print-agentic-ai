import copy
import json

import pytest

from dicom_copilot.tools.diagnostics import (
    analyze_logs,
    compare_configurations,
    filter_errors_by_job,
    identify_missing_fields,
    load_application_configuration,
    parse_application_logs,
    read_dicom_metadata,
    validate_configuration,
    validate_evidence_references,
)

EXPECTED = {
    1: set(),
    2: set(),
    3: set(),
    4: {"AE_TITLE_MISMATCH"},
    5: {"INVALID_ENDPOINT"},
    6: {"UNSUPPORTED_FILM_SIZE"},
    7: {"INVALID_IMAGE_BOX"},
    8: set(),
    9: set(),
    10: {"MISSING_FIELD"},
    11: {"INVALID_LAYOUT"},
    12: {"UPGRADE_INCOMPATIBILITY"},
    13: {"DUPLICATE_RETRY_RISK"},
    14: set(),
    15: {"UNSUPPORTED_FILM_SIZE"},
}


@pytest.mark.parametrize("number", range(1, 16))
def test_configuration_expected_issues(repository, number):
    scenario = repository.scenario(f"SCN-{number:03}")
    config = load_application_configuration(repository.root, scenario.configuration_references[0])
    result = validate_configuration(config, repository.read_json("validation/dicom_rules.json"))
    assert {issue.code for issue in result.issues} == EXPECTED[number]
    assert result.valid == (not EXPECTED[number])


def test_missing_fields_and_nested_comparison():
    assert identify_missing_fields({"a": 0, "b": None}, ["a", "b", "c"]) == ["b", "c"]
    result = compare_configurations(
        {"box": {"bits": 8}, "removed": None, "type": 1},
        {"box": {"bits": 16}, "added": None, "type": True},
    )
    assert {item.field: item.kind for item in result.differences} == {
        "/box/bits": "changed",
        "/removed": "removed",
        "/added": "added",
        "/type": "changed",
    }
    assert compare_configurations({"a/b": 1}, {"a/b": 2}).differences[0].field == "/a~1b"


def test_error_filter_is_job_scoped(repository):
    scenario = repository.scenario("SCN-015")
    content = repository.read_text(scenario.application_log)
    entries = parse_application_logs(content)
    assert len(filter_errors_by_job(entries, "JOB-015")) == 1
    assert not filter_errors_by_job(entries, "JOB-015-CT")
    assert analyze_logs(content, "JOB-015-CT").error_count == 0
    assert analyze_logs(content, "JOB-015").event_counts["MR_PROFILE_MISMATCH"] == 1


@pytest.mark.parametrize("content", ["not JSON", "{}\n", '{"level":"ERROR"}'])
def test_invalid_log_is_rejected(content):
    with pytest.raises(ValueError, match="line 1"):
        parse_application_logs(content)


def test_evidence_integrity_and_tampering(repository):
    evidence = repository.evidence()
    ids = [item.evidence_id for item in evidence]
    assert validate_evidence_references(repository, evidence, ids).valid
    corrupted = evidence[0].model_copy(update={"relevant_content": "tampered"})
    assert not validate_evidence_references(repository, [corrupted], [corrupted.evidence_id]).valid
    assert not validate_evidence_references(repository, evidence, ["UNKNOWN"]).valid
    assert not validate_evidence_references(repository, [evidence[0], evidence[0]], ids[:1]).valid
    escaped = evidence[0].model_copy(update={"source_reference": "../secret.json#/"})
    assert not validate_evidence_references(repository, [escaped], ids[:1]).valid


def test_dataset_metadata_allowlist(repository):
    result = read_dicom_metadata(
        repository.root, "diagnostic/dicom_datasets/synthetic_film_box.dcm"
    )
    assert result.sop_class_uid == "1.2.840.10008.5.1.1.2"
    assert result.film_size_id == "14INX17IN"
    assert result.contains_pixel_data is False
    assert "patient_name" not in result.model_dump()


@pytest.mark.parametrize("value", [[], {}, None, 0, True])
def test_malformed_configuration_values_produce_issues(repository, value):
    config = copy.deepcopy(repository.read_json("diagnostic/configurations/CFG-001.json"))
    for key in ("modality", "remote_ip", "image_display_format", "called_ae_title"):
        config[key] = value
    result = validate_configuration(config, repository.read_json("validation/dicom_rules.json"))
    assert not result.valid


def test_load_nonobject_configuration(tmp_path):
    (tmp_path / "array.json").write_text(json.dumps([]))
    with pytest.raises(ValueError, match="object"):
        load_application_configuration(tmp_path, "array.json")


@pytest.mark.parametrize(
    "change",
    [
        {"modality": "CT"},
        {"application_version": "9.9.9"},
        {"source_type": "print_job"},
        {"timestamp": None},
    ],
)
def test_evidence_scope_cannot_be_forged(repository, change):
    item = repository.evidence()[0].model_copy(update=change)
    assert not validate_evidence_references(repository, [item], [item.evidence_id]).valid
