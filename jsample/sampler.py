"""Seeded sampling and balance helpers for JSONL datasets."""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path
from typing import Iterable, Iterator, Sequence

Record = dict[str, object]


class JsonlError(ValueError):
    """Raised when a JSONL line cannot be used as a record."""


def read_jsonl(path: str | Path) -> Iterator[Record]:
    """Yield object records from a JSONL file, skipping blank lines."""
    source = Path(path)
    with source.open("r", encoding="utf-8") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise JsonlError(f"{source}:{line_number}: invalid json") from exc
            if not isinstance(record, dict):
                raise JsonlError(f"{source}:{line_number}: expected a json object")
            yield record


def write_jsonl(path: str | Path, records: Iterable[Record]) -> None:
    """Write records as one compact JSON object per line."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")))
            handle.write("\n")


def reservoir_sample(records: Iterable[Record], n: int, seed: int) -> list[Record]:
    """Return up to n records using reservoir sampling with a fixed seed."""
    if n < 0:
        raise ValueError("sample size must be zero or greater")
    if n == 0:
        return []
    rng = random.Random(seed)
    chosen: list[Record] = []
    for index, record in enumerate(records):
        if index < n:
            chosen.append(record)
            continue
        slot = rng.randint(0, index)
        if slot < n:
            chosen[slot] = record
    return chosen


def split_records(records: Sequence[Record], test_fraction: float, seed: int) -> tuple[list[Record], list[Record]]:
    """Shuffle records and return a train/test split."""
    if not 0.0 <= test_fraction <= 1.0:
        raise ValueError("test fraction must be between zero and one")
    items = list(records)
    random.Random(seed).shuffle(items)
    test_count = int(round(len(items) * test_fraction))
    return items[test_count:], items[:test_count]


def count_labels(records: Iterable[Record], field: str) -> Counter[str]:
    """Count values for one field, using <missing> when the field is absent."""
    counts: Counter[str] = Counter()
    for record in records:
        value = record.get(field, "<missing>")
        if isinstance(value, (dict, list)):
            value = json.dumps(value, sort_keys=True)
        counts[str(value)] += 1
    return counts


def format_balance(field: str, counts: Counter[str]) -> str:
    """Format label counts as an aligned text report."""
    total = sum(counts.values())
    if total == 0:
        return f"{field}: no records"
    width = max(len(label) for label in counts)
    lines = [f"{field}    count  share"]
    for label, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        share = count / total
        lines.append(f"{label:>{width}} {count:>8} {share:6.1%}")
    return "\n".join(lines)
