"""Command line interface for seeded JSONL sampling."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .sampler import (
    JsonlError,
    count_labels,
    format_balance,
    read_jsonl,
    reservoir_sample,
    split_records,
    write_jsonl,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jsample", description="Sample JSONL records with a fixed seed.")
    parser.add_argument("input", type=Path, help="input JSONL file")
    parser.add_argument("--n", type=int, default=100, help="maximum records to sample")
    parser.add_argument("--seed", type=int, default=0, help="seed for reproducible output")
    parser.add_argument("--label-field", default="status", help="field used for the balance report")
    parser.add_argument("--out", type=Path, default=Path("sample.jsonl"), help="sampled output file")
    parser.add_argument("--test-fraction", type=float, default=0.0, help="fraction of rows for the test split")
    parser.add_argument("--split-dir", type=Path, default=Path("split"), help="directory for split files")
    parser.add_argument("--quiet", action="store_true", help="suppress the balance report")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.n < 0:
        print("jsample: --n must be zero or greater", file=sys.stderr)
        return 2
    if not 0.0 <= args.test_fraction <= 1.0:
        print("jsample: --test-fraction must be between 0 and 1", file=sys.stderr)
        return 2
    try:
        records = reservoir_sample(read_jsonl(args.input), args.n, args.seed)
    except (OSError, JsonlError) as exc:
        print(f"jsample: {exc}", file=sys.stderr)
        return 1
    if args.test_fraction > 0.0:
        train, test = split_records(records, args.test_fraction, args.seed)
        write_jsonl(args.split_dir / "train.jsonl", train)
        write_jsonl(args.split_dir / "test.jsonl", test)
        destination = args.split_dir
    else:
        write_jsonl(args.out, records)
        destination = args.out
    if not args.quiet:
        print(f"sampled {len(records)} records -> {destination}")
        print(format_balance(args.label_field, count_labels(records, args.label_field)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
