"""Validate schemas and cross-artifact evidence references."""

from pathlib import Path

from dicom_copilot.harness.validation import validate_data


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    try:
        problems = validate_data(root / "data", root / "evaluations/datasets")
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(f"Data validation failed: {type(exc).__name__}") from exc
    for problem in problems:
        print(problem)
    if problems:
        raise SystemExit(1)
    print("Validated 15 scenarios, evaluation contracts, glossary and all evidence references.")


if __name__ == "__main__":
    main()
