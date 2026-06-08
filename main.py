#!/usr/bin/env python3
"""
Entry point for the Raspberry Pi coating-run data logger.

Loads config.yaml, spins up the coating process state machine and background
collector thread, then live-displays run status until completion or Ctrl-C.
"""
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

from coating_process import CoatingProcess
from collector import DataCollector
from logger import RunLogger
from sensors.flow import FlowSensor
from sensors.pressure import PressureSensor
from sensors.temperature import TemperatureSensor
from sensors.thickness import ThicknessSensor


def load_config(path: str = "config.yaml") -> dict:
    with open(path) as fh:
        return yaml.safe_load(fh)


def _status_line(state) -> str:
    bar_width = 28
    pct = min(1.0, state.film_thickness / 150.0)
    filled = int(bar_width * pct)
    bar = "█" * filled + "░" * (bar_width - filled)
    return (
        f"  [{state.phase.name:<10}]  "
        f"T={state.substrate_temp:6.1f} °C  "
        f"P={state.chamber_pressure:.2e} Torr  "
        f"Ar={state.ar_flow:5.1f} sccm  "
        f"Å [{bar}] {state.film_thickness:7.1f}  "
        f"t={state.run_elapsed:5.0f}s"
    )


def main() -> None:
    cfg = load_config()

    run_id = (
        f"{cfg['run']['run_id_prefix']}_"
        f"{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    )

    process = CoatingProcess(
        target_temp=cfg["process"]["target_temp_c"],
        deposition_rate=cfg["process"]["deposition_rate_angstrom_s"],
        phase_durations=cfg["process"]["durations"],
    )

    ch  = cfg["gpio"]["channels"]
    bus = cfg["gpio"]["spi_bus"]
    dev = cfg["gpio"]["spi_device"]

    sensors = [
        TemperatureSensor("temp_substrate",   ch["temperature"], process, bus, dev),
        PressureSensor(   "pressure_chamber", ch["pressure"],    process, bus, dev),
        ThicknessSensor(  "thickness_film",   ch["thickness"],   process, bus, dev),
        FlowSensor(       "flow_ar",          ch["flow"],        process, bus, dev),
    ]

    log_dir = Path(cfg["output"]["log_dir"])
    log_dir.mkdir(exist_ok=True)

    logger = RunLogger(
        run_id,
        log_dir,
        jsonl=cfg["output"]["jsonl"],
        csv_out=cfg["output"]["csv"],
    )

    collector = DataCollector(
        run_id=run_id,
        process=process,
        sensors=sensors,
        logger=logger,
        sample_rate_hz=cfg["run"]["sample_rate_hz"],
    )

    running = [True]

    def on_sigint(sig, frame):  # noqa: ANN001
        running[0] = False

    signal.signal(signal.SIGINT, on_sigint)

    collector.start()

    print(f"\nCoating run started — {run_id}")
    print(f"Logging to: {log_dir.resolve()}/\n")
    print("  Phase         Temp         Pressure        Ar flow    Thickness          t")
    print("  " + "-" * 90)

    try:
        while not process.is_complete and running[0]:
            print(f"\r{_status_line(process.state)}", end="", flush=True)
            time.sleep(0.25)
        # one final update so the terminal shows the last state
        print(f"\r{_status_line(process.state)}", flush=True)
    finally:
        collector.stop()
        logger.close()

    print(f"\n{'─' * 60}")
    print(f"  Run complete  |  {logger.record_count} records written")
    if logger.jsonl_path:
        print(f"  JSONL → {logger.jsonl_path}")
    if logger.csv_path:
        print(f"  CSV  → {logger.csv_path}")
    print(f"{'─' * 60}\n")


if __name__ == "__main__":
    main()
