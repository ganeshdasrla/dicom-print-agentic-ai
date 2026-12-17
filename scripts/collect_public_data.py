"""Probe public sources; --download collects only permitted repository metadata."""

import argparse
from collections import Counter
from pathlib import Path

import httpx

from dicom_copilot.core.serialization import dump_json as dump
from dicom_copilot.repositories.local import LocalDataRepository
from dicom_copilot.repositories.public_collection import USER_AGENT, PublicDataCollector


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--source-id", action="append", default=[])
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 30 or args.delay < 0.5:
        parser.error("timeout must be 1..30 seconds and delay must be at least 0.5 seconds")
    root = Path(__file__).resolve().parents[1] / "data"
    sources = LocalDataRepository(root).sources()
    unknown = set(args.source_id) - {source.source_id for source in sources}
    if unknown:
        parser.error(f"Unknown source IDs: {sorted(unknown)}")
    results = []
    with httpx.Client(
        timeout=httpx.Timeout(args.timeout),
        headers={"User-Agent": USER_AGENT},
        follow_redirects=False,
    ) as client:
        collector = PublicDataCollector(client, root, delay=args.delay)
        for source in sources:
            if args.source_id and source.source_id not in args.source_id:
                continue
            result = collector.collect(source, download=args.download, refresh=args.refresh)
            results.append(result)
            print(f"{source.source_id}: {result['status']}", flush=True)
    dump(root / "source_manifest.json", [source.model_dump(mode="json") for source in sources])
    dump(root / "collection_report.json", {"results": results})
    print(dict(Counter(result["status"] for result in results)))


if __name__ == "__main__":
    main()
