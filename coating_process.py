"""
PVD coating state machine.

Phases (configurable durations):
  STANDBY → PUMP_DOWN → PREHEAT → DEPOSITION → COOLDOWN → VENT → COMPLETE

Physics is updated on every collector tick via update(dt).
The state property returns a frozen snapshot safe to read from any thread.
"""
import time
import threading
from dataclasses import dataclass
from enum import Enum, auto


class Phase(Enum):
    STANDBY    = auto()
    PUMP_DOWN  = auto()
    PREHEAT    = auto()
    DEPOSITION = auto()
    COOLDOWN   = auto()
    VENT       = auto()
    COMPLETE   = auto()


_PHASE_ORDER = [
    Phase.STANDBY, Phase.PUMP_DOWN, Phase.PREHEAT,
    Phase.DEPOSITION, Phase.COOLDOWN, Phase.VENT, Phase.COMPLETE,
]

_DEFAULT_DURATIONS: dict[Phase, float] = {
    Phase.STANDBY:    5.0,
    Phase.PUMP_DOWN:  30.0,
    Phase.PREHEAT:    20.0,
    Phase.DEPOSITION: 60.0,
    Phase.COOLDOWN:   15.0,
    Phase.VENT:       10.0,
}


@dataclass(frozen=True)
class ProcessState:
    phase: Phase
    phase_elapsed: float    # seconds since phase start
    run_elapsed: float      # seconds since run start
    substrate_temp: float   # °C
    chamber_pressure: float # Torr
    film_thickness: float   # Å
    ar_flow: float          # sccm
    shutter_open: bool      # deposition shutter
    vent_valve_open: bool   # chamber vent valve


class CoatingProcess:
    def __init__(
        self,
        target_temp: float = 200.0,
        deposition_rate: float = 2.5,
        phase_durations: dict[str, float] | None = None,
    ) -> None:
        self.target_temp = target_temp
        self.deposition_rate = deposition_rate  # Å/s

        self._durations = dict(_DEFAULT_DURATIONS)
        if phase_durations:
            for name, secs in phase_durations.items():
                key = Phase[name.upper()]
                self._durations[key] = float(secs)

        self._phase_idx = 0
        self._phase_start = time.monotonic()
        self._run_start = time.monotonic()
        self._lock = threading.Lock()

        # mutable physics state (collector thread owns writes)
        self._temp = 25.0
        self._pressure = 760.0
        self._thickness = 0.0
        self._flow = 0.0
        self._shutter = False
        self._vent = False

        self._last_state = self._snapshot(0.0, 0.0)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def state(self) -> ProcessState:
        with self._lock:
            return self._last_state

    @property
    def is_complete(self) -> bool:
        with self._lock:
            return self._phase_idx >= len(_PHASE_ORDER) - 1

    def update(self, dt: float) -> ProcessState:
        """Advance physics by dt seconds and return the new state snapshot."""
        now = time.monotonic()
        with self._lock:
            phase_elapsed = now - self._phase_start
            run_elapsed   = now - self._run_start
            phase = _PHASE_ORDER[self._phase_idx]

            duration = self._durations.get(phase)
            if duration is not None and phase_elapsed >= duration:
                if self._phase_idx < len(_PHASE_ORDER) - 1:
                    self._phase_idx += 1
                    self._phase_start = now
                    phase_elapsed = 0.0
                    phase = _PHASE_ORDER[self._phase_idx]

            self._advance_physics(phase, dt)
            snap = self._snapshot(phase_elapsed, run_elapsed)
            self._last_state = snap
            return snap

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _advance_physics(self, phase: Phase, dt: float) -> None:
        if phase == Phase.STANDBY:
            pass

        elif phase == Phase.PUMP_DOWN:
            # exponential pressure decay toward base pressure
            self._pressure = max(1e-3, self._pressure * (1.0 - 0.15 * dt))

        elif phase == Phase.PREHEAT:
            # first-order rise toward target temp
            self._temp += (self.target_temp - self._temp) * 0.1 * dt

        elif phase == Phase.DEPOSITION:
            self._shutter = True
            self._flow = 50.0
            self._thickness += self.deposition_rate * dt
            # slight pressure rise from Ar backfill
            self._pressure = 5e-3 + 0.2e-3 * (self._thickness / 100.0)

        elif phase == Phase.COOLDOWN:
            self._shutter = False
            self._temp += (25.0 - self._temp) * 0.05 * dt
            self._flow = max(0.0, self._flow - 10.0 * dt)

        elif phase == Phase.VENT:
            self._vent = True
            self._flow = 0.0
            self._pressure = min(760.0, self._pressure * (1.0 + 2.5 * dt))

    def _snapshot(self, phase_elapsed: float, run_elapsed: float) -> ProcessState:
        return ProcessState(
            phase=_PHASE_ORDER[self._phase_idx],
            phase_elapsed=round(phase_elapsed, 3),
            run_elapsed=round(run_elapsed, 3),
            substrate_temp=round(self._temp, 3),
            chamber_pressure=round(self._pressure, 8),
            film_thickness=round(self._thickness, 3),
            ar_flow=round(self._flow, 3),
            shutter_open=self._shutter,
            vent_valve_open=self._vent,
        )
