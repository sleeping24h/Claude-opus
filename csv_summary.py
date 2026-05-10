"""
CSV Statistical Summary Tool
============================

Parses a CSV file and produces a per-column statistical summary for all
numeric columns, including:
  - count, mean, median, std, min, max
  - quartiles (Q1, Q3) and IQR
  - outliers detected via both the IQR rule and the Z-score rule

Usage
-----
    python csv_summary.py data.csv
    python csv_summary.py data.csv --output report.json
    python csv_summary.py data.csv --z-threshold 2.5 --iqr-factor 1.5

The script uses only the Python standard library, so no pandas/numpy
dependency is required.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ColumnSummary:
    """Statistical summary for a single numeric column."""

    name: str
    count: int
    mean: float
    median: float
    std: float
    min: float
    max: float
    q1: float
    q3: float
    iqr: float
    outliers_iqr: list[float] = field(default_factory=list)
    outliers_zscore: list[float] = field(default_factory=list)


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """Read a CSV file and return (headers, rows-as-dicts)."""
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise ValueError(f"CSV file {path} has no header row")
        headers = list(reader.fieldnames)
        rows = list(reader)
    return headers, rows


def extract_numeric(rows: list[dict[str, str]], column: str) -> list[float]:
    """Extract numeric values from a column, skipping empty/non-numeric cells."""
    values: list[float] = []
    for row in rows:
        raw = (row.get(column) or "").strip()
        if not raw:
            continue
        try:
            values.append(float(raw))
        except ValueError:
            # Non-numeric cell — skip silently; caller decides how to report.
            continue
    return values


def detect_outliers_iqr(values: list[float], factor: float = 1.5) -> list[float]:
    """Tukey's fences: values outside [Q1 - k*IQR, Q3 + k*IQR]."""
    if len(values) < 4:
        return []
    q1, q3 = statistics.quantiles(values, n=4)[0], statistics.quantiles(values, n=4)[2]
    iqr = q3 - q1
    low, high = q1 - factor * iqr, q3 + factor * iqr
    return [v for v in values if v < low or v > high]


def detect_outliers_zscore(values: list[float], threshold: float = 3.0) -> list[float]:
    """Z-score rule: |x - mean| / std > threshold."""
    if len(values) < 2:
        return []
    mean = statistics.fmean(values)
    std = statistics.stdev(values)
    if std == 0:
        return []
    return [v for v in values if abs((v - mean) / std) > threshold]


def summarize_column(
    name: str,
    values: list[float],
    iqr_factor: float,
    z_threshold: float,
) -> ColumnSummary | None:
    """Build a ColumnSummary; returns None if column has no numeric data."""
    if not values:
        return None

    n = len(values)
    mean = statistics.fmean(values)
    median = statistics.median(values)
    std = statistics.stdev(values) if n > 1 else 0.0

    if n >= 4:
        q1, _med, q3 = statistics.quantiles(values, n=4)
    else:
        q1 = q3 = median
    iqr = q3 - q1

    return ColumnSummary(
        name=name,
        count=n,
        mean=round(mean, 6),
        median=round(median, 6),
        std=round(std, 6),
        min=min(values),
        max=max(values),
        q1=round(q1, 6),
        q3=round(q3, 6),
        iqr=round(iqr, 6),
        outliers_iqr=detect_outliers_iqr(values, factor=iqr_factor),
        outliers_zscore=detect_outliers_zscore(values, threshold=z_threshold),
    )


def analyze(
    path: Path,
    iqr_factor: float = 1.5,
    z_threshold: float = 3.0,
) -> dict[str, Any]:
    """Full analysis pipeline; returns a JSON-serializable dict."""
    headers, rows = read_csv(path)
    summaries: list[ColumnSummary] = []
    skipped: list[str] = []

    for col in headers:
        values = extract_numeric(rows, col)
        summary = summarize_column(col, values, iqr_factor, z_threshold)
        if summary is None:
            skipped.append(col)
        else:
            summaries.append(summary)

    return {
        "file": str(path),
        "total_rows": len(rows),
        "numeric_columns": [asdict(s) for s in summaries],
        "skipped_columns": skipped,  # non-numeric or empty columns
    }


def print_report(report: dict[str, Any]) -> None:
    """Pretty-print a human-readable report to stdout."""
    print(f"\n=== CSV Summary: {report['file']} ===")
    print(f"Total rows: {report['total_rows']}")
    if report["skipped_columns"]:
        print(f"Skipped (non-numeric): {', '.join(report['skipped_columns'])}")

    for col in report["numeric_columns"]:
        print(f"\n[{col['name']}]")
        print(f"  n={col['count']}  mean={col['mean']}  median={col['median']}  std={col['std']}")
        print(f"  min={col['min']}  max={col['max']}  Q1={col['q1']}  Q3={col['q3']}  IQR={col['iqr']}")
        iqr_out = col["outliers_iqr"]
        z_out = col["outliers_zscore"]
        print(f"  outliers (IQR rule, {len(iqr_out)}): {iqr_out[:10]}{' ...' if len(iqr_out) > 10 else ''}")
        print(f"  outliers (Z-score, {len(z_out)}): {z_out[:10]}{' ...' if len(z_out) > 10 else ''}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CSV statistical summary tool")
    parser.add_argument("csv_path", type=Path, help="Path to the CSV file")
    parser.add_argument("--output", type=Path, help="Write full JSON report to this path")
    parser.add_argument("--iqr-factor", type=float, default=1.5, help="IQR multiplier (default 1.5)")
    parser.add_argument("--z-threshold", type=float, default=3.0, help="Z-score threshold (default 3.0)")
    args = parser.parse_args(argv)

    if not args.csv_path.exists():
        print(f"Error: file not found: {args.csv_path}", file=sys.stderr)
        return 1

    report = analyze(args.csv_path, iqr_factor=args.iqr_factor, z_threshold=args.z_threshold)
    print_report(report)

    if args.output:
        args.output.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        print(f"\nFull JSON report written to {args.output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
