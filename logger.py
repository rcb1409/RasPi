"""
Structured run logger.

Writes one record per collection cycle in two formats:
  • JSONL  — one JSON object per line, easy to stream and parse
  • CSV    — flat columns, one row per cycle (optional)

Record schema
-------------
{
  "ts_iso":       "2026-06-08T18:00:00.123456Z",
  "ts_unix":      1749398400.123456,
  "run_id":       "coating_20260608_180000",
  "phase":        "DEPOSITION",
  "run_elapsed_s": 65.3,
  "shutter_open": true,
  "vent_valve_open": false,
  "sensors": [
    {"sensor_id": "temp_substrate",   "channel": 0, "raw_counts": 412, "value": 195.3, "units": "C"},
    ...
  ]
}
"""
import csv
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

from sensors.base import SensorReading
from coating_process import ProcessState

_CSV_SENSOR_FIELDS = [
    ("temp_substrate",   "C"),
    ("pressure_chamber", "Torr"),
    ("thickness_film",   "A"),
    ("flow_ar",          "sccm"),
]


class RunLogger:
    def __init__(
        self,
        run_id: str,
        log_dir: Path,
        jsonl: bool = True,
        csv_out: bool = True,
    ) -> None:
        self.run_id = run_id
        self.record_count = 0
        self._lock = threading.Lock()

        self.jsonl_path: Path | None = None
        self.csv_path:   Path | None = None
        self._jsonl_fh = None
        self._csv_writer = None
        self._csv_fh = None

        if jsonl:
            self.jsonl_path = log_dir / f"{run_id}.jsonl"
            self._jsonl_fh = self.jsonl_path.open("w", encoding="utf-8")

        if csv_out:
            self.csv_path = log_dir / f"{run_id}.csv"
            self._csv_fh = self.csv_path.open("w", newline="", encoding="utf-8")
            fieldnames = (
                ["ts_iso", "ts_unix", "run_id", "phase", "run_elapsed_s",
                 "shutter_open", "vent_valve_open"]
                + [f"{sid}_{unit}" for sid, unit in _CSV_SENSOR_FIELDS]
                + [f"{sid}_counts" for sid, _ in _CSV_SENSOR_FIELDS]
            )
            self._csv_writer = csv.DictWriter(self._csv_fh, fieldnames=fieldnames)
            self._csv_writer.writeheader()

    def write(self, state: ProcessState, readings: list[SensorReading]) -> None:
        now = datetime.now(timezone.utc)
        ts_iso  = now.isoformat(timespec="microseconds")
        ts_unix = now.timestamp()

        reading_map = {r.sensor_id: r for r in readings}

        with self._lock:
            if self._jsonl_fh:
                record = {
                    "ts_iso":          ts_iso,
                    "ts_unix":         ts_unix,
                    "run_id":          self.run_id,
                    "phase":           state.phase.name,
                    "run_elapsed_s":   state.run_elapsed,
                    "shutter_open":    state.shutter_open,
                    "vent_valve_open": state.vent_valve_open,
                    "sensors": [
                        {
                            "sensor_id":  r.sensor_id,
                            "channel":    r.channel,
                            "raw_counts": r.raw_counts,
                            "value":      r.value,
                            "units":      r.units,
                        }
                        for r in readings
                    ],
                }
                self._jsonl_fh.write(json.dumps(record) + "\n")
                self._jsonl_fh.flush()

            if self._csv_writer:
                row: dict = {
                    "ts_iso":          ts_iso,
                    "ts_unix":         ts_unix,
                    "run_id":          self.run_id,
                    "phase":           state.phase.name,
                    "run_elapsed_s":   state.run_elapsed,
                    "shutter_open":    int(state.shutter_open),
                    "vent_valve_open": int(state.vent_valve_open),
                }
                for sid, unit in _CSV_SENSOR_FIELDS:
                    r = reading_map.get(sid)
                    row[f"{sid}_{unit}"]    = r.value      if r else ""
                    row[f"{sid}_counts"]    = r.raw_counts if r else ""
                self._csv_writer.writerow(row)
                self._csv_fh.flush()

            self.record_count += 1

    def close(self) -> None:
        with self._lock:
            if self._jsonl_fh:
                self._jsonl_fh.close()
            if self._csv_fh:
                self._csv_fh.close()
