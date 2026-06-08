#!/usr/bin/env python3
"""
Post-run log viewer.

Usage:
    python view_log.py logs/coating_20260608_180000.jsonl
    python view_log.py logs/coating_20260608_180000.jsonl --phase DEPOSITION
    python view_log.py logs/coating_20260608_180000.jsonl --summary
"""
import argparse
import json
import sys
from pathlib import Path


def load_records(path: Path) -> list[dict]:
    records = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def print_table(records: list[dict], phase_filter: str | None) -> None:
    header = (
        f"{'timestamp':<28} {'phase':<12} {'elapsed':>7}"
        f" {'T (°C)':>8} {'P (Torr)':>12} {'Ar (sccm)':>10} {'Å':>8}"
    )
    print(header)
    print("─" * len(header))
    for rec in records:
        if phase_filter and rec["phase"].upper() != phase_filter.upper():
            continue
        sv = {s["sensor_id"]: s["value"] for s in rec.get("sensors", [])}
        print(
            f"{rec['ts_iso']:<28} "
            f"{rec['phase']:<12} "
            f"{rec['run_elapsed_s']:>7.1f} "
            f"{sv.get('temp_substrate',   0.0):>8.1f} "
            f"{sv.get('pressure_chamber', 0.0):>12.4e} "
            f"{sv.get('flow_ar',          0.0):>10.2f} "
            f"{sv.get('thickness_film',   0.0):>8.1f}"
        )


def print_summary(records: list[dict]) -> None:
    if not records:
        print("No records.")
        return
    phases = {}
    for rec in records:
        ph = rec["phase"]
        phases.setdefault(ph, []).append(rec)

    final = records[-1]
    sv = {s["sensor_id"]: s["value"] for s in final.get("sensors", [])}
    total_time = final["run_elapsed_s"]
    final_thick = sv.get("thickness_film", 0.0)
    final_temp  = sv.get("temp_substrate", 0.0)

    print(f"\n  Run ID       : {final['run_id']}")
    print(f"  Total time   : {total_time:.1f} s")
    print(f"  Records      : {len(records)}")
    print(f"  Final thickness : {final_thick:.1f} Å")
    print(f"  Final temp      : {final_temp:.1f} °C")
    print()
    print(f"  {'Phase':<12} {'Records':>8}")
    print("  " + "─" * 22)
    for ph, recs in phases.items():
        print(f"  {ph:<12} {len(recs):>8}")


def main() -> None:
    ap = argparse.ArgumentParser(description="View a coating run JSONL log.")
    ap.add_argument("log", help="Path to .jsonl log file")
    ap.add_argument("--phase", help="Filter to one phase (e.g. DEPOSITION)")
    ap.add_argument("--summary", action="store_true", help="Print run summary only")
    args = ap.parse_args()

    path = Path(args.log)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)

    records = load_records(path)

    if args.summary:
        print_summary(records)
    else:
        print_table(records, args.phase)
        if not args.phase:
            print_summary(records)


if __name__ == "__main__":
    main()
