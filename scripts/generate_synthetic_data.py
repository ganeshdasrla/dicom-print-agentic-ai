"""Run from repository root after editable installation."""

import argparse
from pathlib import Path

from dicom_copilot.simulator.synthetic import generate_synthetic_data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    print(generate_synthetic_data(root / "data", root / "evaluations/datasets", args.seed))


if __name__ == "__main__":
    main()
