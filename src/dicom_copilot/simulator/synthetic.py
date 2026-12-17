"""Reproducible application fixtures. No sockets and no actual DICOM protocol stack."""

import json
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dicom_copilot.core.serialization import dump_json as dump
from dicom_copilot.models.contracts import Scenario
from dicom_copilot.models.domain import (
    EvaluationCase,
    Evidence,
    IncidentRecord,
    LogEntry,
    PrintJob,
)

# Each tuple: title, modality, cause, resolution, application event, simulated DIMSE event, rule.
SPECS = [
    (
        "Successful MR configuration",
        "MR",
        "No fault; MR configuration matches synthetic peer",
        "Retain validated configuration and record the baseline",
        "CONFIGURATION_VALIDATED",
        "N_ACTION_SUCCESS",
        None,
    ),
    (
        "Successful CT print job",
        "CT",
        "No fault; CT job completed",
        "Retain successful job as a comparison baseline",
        "PRINT_COMPLETE",
        "N_ACTION_SUCCESS",
        None,
    ),
    (
        "Successful DXR print job",
        "DXR",
        "No fault; DXR job completed",
        "Retain successful job as a comparison baseline",
        "PRINT_COMPLETE",
        "N_ACTION_SUCCESS",
        None,
    ),
    (
        "Incorrect AE Title",
        "MR",
        "Called AE Title differs from the configured peer",
        "Correct called AE Title to SYNTH_PRINT after approval",
        "AE_TITLE_ERROR",
        "ASSOCIATION_REJECTED_CALLED_AE",
        "AE_TITLE_MISMATCH",
    ),
    (
        "Invalid application IP and port",
        "CT",
        "Malformed IP address and out-of-range port",
        "Restore documented peer address and port after approval",
        "ENDPOINT_INVALID",
        "NOT_ATTEMPTED_INVALID_ENDPOINT",
        "INVALID_ENDPOINT",
    ),
    (
        "Unsupported film size",
        "DXR",
        "Selected film size is absent from the synthetic peer profile",
        "Select 14INX17IN supported by the synthetic peer",
        "FILM_SIZE_UNSUPPORTED",
        "N_CREATE_FILM_SIZE_REJECTED",
        "UNSUPPORTED_FILM_SIZE",
    ),
    (
        "Invalid Image Box attributes",
        "MR",
        "BitsStored exceeds BitsAllocated in the synthetic image box",
        "Set BitsStored and HighBit consistently with BitsAllocated",
        "IMAGE_BOX_INVALID",
        "N_SET_ATTRIBUTE_REJECTED",
        "INVALID_IMAGE_BOX",
    ),
    (
        "DICOM association rejection",
        "CT",
        "Synthetic peer does not authorize the calling AE",
        "Review the peer calling AE allowlist and authorize SYNTH_CT after approval",
        "ASSOCIATION_REJECTED",
        "ASSOCIATION_REJECTED_CALLING_AE",
        None,
    ),
    (
        "DICOM communication timeout",
        "CT",
        "Peer response delay of 45 seconds exceeds the 30 second application timeout",
        "Review application response timing and approved timeout policy; "
        "retry only with deduplication",
        "COMMUNICATION_TIMEOUT",
        "DIMSE_RESPONSE_TIMEOUT",
        None,
    ),
    (
        "Missing mandatory configuration",
        "MR",
        "Called AE Title is missing",
        "Populate called_ae_title from the approved peer profile",
        "CONFIGURATION_MISSING",
        "NOT_ATTEMPTED_MISSING_CONFIG",
        "MISSING_FIELD",
    ),
    (
        "Invalid print layout",
        "DXR",
        "Layout requests zero columns",
        "Use STANDARD\\2,2 within the synthetic image box capacity",
        "LAYOUT_INVALID",
        "N_CREATE_LAYOUT_REJECTED",
        "INVALID_LAYOUT",
    ),
    (
        "Configuration incompatibility after upgrade",
        "MR",
        "Application 2.0 requires profile 2 but migrated configuration remains profile 1",
        "Migrate to profile 2 and validate against the approved software compatibility matrix",
        "PROFILE_INCOMPATIBLE",
        "NOT_ATTEMPTED_PROFILE_MISMATCH",
        "UPGRADE_INCOMPATIBILITY",
    ),
    (
        "Duplicate job caused by retries",
        "CT",
        "Application retried an acknowledged job without deduplication",
        "Enable deduplication by stable correlation ID and reconcile retry acknowledgments",
        "DUPLICATE_JOB",
        "N_ACTION_SUCCESS_REPEATED",
        "DUPLICATE_RETRY_RISK",
    ),
    (
        "Application exception during processing",
        "DXR",
        "Synthetic render pipeline raises RenderPipelineError before N-ACTION",
        "Investigate RenderPipelineError in the software render pipeline "
        "and apply a verified software fix",
        "APPLICATION_EXCEPTION",
        "ASSOCIATION_RELEASED_BEFORE_ACTION",
        None,
    ),
    (
        "MR fails while CT succeeds",
        "MR",
        "MR selects 8INX10IN unsupported by the peer while CT selects supported 14INX17IN",
        "Align the MR film size with the approved modality-specific profile "
        "and retain CT as a control",
        "MR_PROFILE_MISMATCH",
        "N_CREATE_FILM_SIZE_REJECTED",
        "UNSUPPORTED_FILM_SIZE",
    ),
]


def generate_synthetic_data(root: Path, evaluation_root: Path, seed: int = 42) -> dict[str, int]:
    rng = random.Random(seed)
    base = datetime(2026, 1, 1, tzinfo=UTC)
    scenarios, all_evidence = [], []
    for number, spec in enumerate(SPECS, 1):
        title, modality, cause, resolution, event, protocol_event, rule = spec
        sid, jid, cid = f"SCN-{number:03}", f"JOB-{number:03}", f"CFG-{number:03}"
        stamp = base + timedelta(minutes=number)
        config = {
            "configuration_id": cid,
            "application_version": "2.0.0" if number == 12 else "1.0.0",
            "modality": modality,
            "calling_ae_title": f"SYNTH_{modality}",
            "called_ae_title": "SYNTH_PRINT",
            "remote_ip": "192.0.2.10",
            "remote_port": 11112,
            "film_size_id": "14INX17IN",
            "image_display_format": "STANDARD\\2,2",
            "timeout_seconds": 30.0,
            "retry_count": 0,
            "deduplicate_retries": True,
            "profile_version": "1",
            "image_box": {
                "BitsAllocated": 8,
                "BitsStored": 8,
                "HighBit": 7,
                "PixelRepresentation": 0,
            },
        }
        if number == 4:
            config["called_ae_title"] = "WRONG_PRINT"
        elif number == 5:
            config.update(remote_ip="999.1.1.1", remote_port=70000)
        elif number in {6, 15}:
            config["film_size_id"] = "8INX10IN"
        elif number == 7:
            config["image_box"].update(BitsStored=16, HighBit=15)
        elif number == 10:
            del config["called_ae_title"]
        elif number == 11:
            config["image_display_format"] = "STANDARD\\0,2"
        elif number == 13:
            config.update(retry_count=1, deduplicate_retries=False)
        config_ref = f"diagnostic/configurations/{cid}.json"
        dump(root / config_ref, config)
        config_refs = [config_ref]
        if number == 12:
            before = dict(config, configuration_id=f"{cid}-BEFORE", application_version="1.0.0")
            before_ref = f"diagnostic/configurations/{cid}-BEFORE.json"
            dump(root / before_ref, before)
            config_refs.append(before_ref)
        job = PrintJob(
            job_id=jid,
            scenario_id=sid,
            configuration_id=cid,
            modality=modality,
            application_version=config["application_version"],
            status="succeeded" if number <= 3 else "duplicated" if number == 13 else "failed",
            created_at=stamp,
            attempts=2 if number == 13 else 1,
            copies_produced=2 if number == 13 else 1 if number <= 3 else 0,
            correlation_id=f"CORR-{rng.getrandbits(48):012x}",
        )
        job_ref = f"diagnostic/print_jobs/{jid}.json"
        dump(root / job_ref, job.model_dump(mode="json"))
        log_ref = f"diagnostic/application_logs/{sid}.jsonl"
        dicom_ref = f"diagnostic/dicom_logs/{sid}.jsonl"
        app_entries, dicom_entries, evidence = [], [], []

        def add_log(
            job_record: PrintJob,
            code: str,
            message: str,
            protocol: bool,
            level: str,
            *,
            sid=sid,
            stamp=stamp,
            app_entries=app_entries,
            dicom_entries=dicom_entries,
            evidence=evidence,
            dicom_ref=dicom_ref,
            log_ref=log_ref,
        ) -> None:
            target = dicom_entries if protocol else app_entries
            eid = f"EV-{sid[4:]}-{'D' if protocol else 'A'}-{len(target) + 1}"
            entry = LogEntry(
                evidence_id=eid,
                timestamp=stamp + timedelta(seconds=len(target)),
                level=level,
                job_id=job_record.job_id,
                scenario_id=sid,
                component="simulated_dimse" if protocol else "print_application",
                event=code,
                message=message,
                modality=job_record.modality,
                application_version=job_record.application_version,
                protocol_origin="simulated" if protocol else "not_applicable",
            )
            target.append(entry)
            evidence.append(
                Evidence(
                    evidence_id=eid,
                    source_type="dicom_log" if protocol else "application_log",
                    source_reference=f"{dicom_ref if protocol else log_ref}#{eid}",
                    relevant_content=message,
                    modality=job_record.modality,
                    application_version=job_record.application_version,
                    timestamp=entry.timestamp,
                    synthetic=True,
                    verification_status="reference_validated",
                )
            )

        add_log(
            job, "PRINT_REQUESTED", f"Synthetic request {jid}; configuration={cid}", False, "INFO"
        )
        add_log(job, event, cause, False, "INFO" if number <= 3 else "ERROR")
        add_log(
            job,
            protocol_event,
            f"SIMULATED ONLY: {protocol_event}. {cause}",
            True,
            "INFO" if number <= 3 or number in {13, 14} else "ERROR",
        )
        job_ids = [jid]
        if number == 15:
            ct_config = dict(
                config,
                configuration_id=f"{cid}-CT",
                modality="CT",
                calling_ae_title="SYNTH_CT",
                film_size_id="14INX17IN",
            )
            ct_ref = f"diagnostic/configurations/{cid}-CT.json"
            dump(root / ct_ref, ct_config)
            config_refs.append(ct_ref)
            ct_job = PrintJob(
                **{
                    **job.model_dump(),
                    "job_id": f"{jid}-CT",
                    "configuration_id": f"{cid}-CT",
                    "modality": "CT",
                    "status": "succeeded",
                    "copies_produced": 1,
                    "correlation_id": f"{job.correlation_id}-CT",
                }
            )
            ct_job_ref = f"diagnostic/print_jobs/{ct_job.job_id}.json"
            dump(root / ct_job_ref, ct_job.model_dump(mode="json"))
            job_ids.append(ct_job.job_id)
            add_log(
                ct_job, "PRINT_COMPLETE", "CT control uses 14INX17IN and succeeds", False, "INFO"
            )
            add_log(
                ct_job, "N_ACTION_SUCCESS", "SIMULATED ONLY: CT N-ACTION succeeds", True, "INFO"
            )
            for suffix, ref, value, source_type in [
                ("CT-CONFIG", ct_ref, ct_config, "configuration"),
                ("CT-JOB", ct_job_ref, ct_job.model_dump(mode="json"), "print_job"),
            ]:
                evidence.append(
                    Evidence(
                        evidence_id=f"EV-{number:03}-{suffix}",
                        source_type=source_type,
                        source_reference=f"{ref}#/",
                        relevant_content=json.dumps(value, sort_keys=True),
                        modality="CT",
                        application_version="1.0.0",
                        synthetic=True,
                        verification_status="reference_validated",
                    )
                )
        for suffix, ref, value, source_type in [
            ("CONFIG", config_ref, config, "configuration"),
            ("JOB", job_ref, job.model_dump(mode="json"), "print_job"),
        ]:
            evidence.append(
                Evidence(
                    evidence_id=f"EV-{number:03}-{suffix}",
                    source_type=source_type,
                    source_reference=f"{ref}#/",
                    relevant_content=json.dumps(value, sort_keys=True),
                    modality=modality,
                    application_version=job.application_version,
                    synthetic=True,
                    verification_status="reference_validated",
                )
            )
        for ref, entries in [(log_ref, app_entries), (dicom_ref, dicom_entries)]:
            path = root / ref
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "".join(entry.model_dump_json() + "\n" for entry in entries),
                encoding="utf-8",
                newline="\n",
            )
        evidence_ids = [item.evidence_id for item in evidence]
        incident = IncidentRecord(
            incident_id=f"INC-{number:03}",
            scenario_id=sid,
            title=title,
            modality=modality,
            application_version=job.application_version,
            symptoms=[event],
            expected_root_cause=cause,
            expected_resolution=resolution,
            evidence_ids=evidence_ids,
        )
        dump(
            root / f"incidents/synthetic_incidents/{incident.incident_id}.json",
            incident.model_dump(mode="json"),
        )
        case = EvaluationCase(
            case_id=f"EVAL-{number:03}",
            scenario_id=sid,
            input_job_ids=job_ids,
            expected_root_cause=cause,
            expected_resolution=resolution,
            required_evidence_ids=evidence_ids,
            expected_rule_codes=[rule] if rule else [],
        )
        dump(evaluation_root / f"{case.case_id}.json", case.model_dump(mode="json"))
        scenario = Scenario(
            scenario_id=sid,
            title=title,
            modality=modality,
            job_ids=job_ids,
            configuration_references=config_refs,
            application_log=log_ref,
            dicom_log=dicom_ref,
            incident_id=incident.incident_id,
            evidence_ids=evidence_ids,
            evaluation_case_id=case.case_id,
        )
        scenarios.append(scenario.model_dump(mode="json"))
        all_evidence.extend(item.model_dump(mode="json") for item in evidence)
    dump(root / "shared/scenarios.json", scenarios)
    dump(root / "shared/evidence.json", all_evidence)
    dump(
        root / "shared/synthetic_manifest.json",
        {
            "seed": seed,
            "generator_version": "1.0",
            "synthetic": True,
            "timestamp_policy": "fixed 2026-01-01 UTC plus scenario offset",
            "protocol_origin": "simulated; no protocol implementation or network used",
            "scenario_count": 15,
            "print_job_count": 16,
        },
    )
    _write_dicom_fixture(root)
    return {"scenarios": len(scenarios), "print_jobs": 16, "evidence": len(all_evidence)}


def _write_dicom_fixture(root: Path) -> None:
    """Metadata-only Basic Film Box fixture; not a complete storage image or wire message."""
    from pydicom.dataset import FileDataset, FileMetaDataset
    from pydicom.uid import ExplicitVRLittleEndian

    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = "1.2.840.10008.5.1.1.2"
    meta.MediaStorageSOPInstanceUID = "1.2.826.0.1.3680043.10.543.1"
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    meta.ImplementationClassUID = "1.2.826.0.1.3680043.10.543.2"
    dataset = FileDataset(None, {}, file_meta=meta, preamble=b"\0" * 128)
    dataset.SOPClassUID = meta.MediaStorageSOPClassUID
    dataset.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    dataset.FilmSizeID = "14INX17IN"
    dataset.ImageDisplayFormat = "STANDARD\\2,2"
    directory = root / "diagnostic/dicom_datasets"
    directory.mkdir(parents=True, exist_ok=True)
    dataset.save_as(directory / "synthetic_film_box.dcm", enforce_file_format=True)
