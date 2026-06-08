"""
DataCollector — timed background thread that drives the collection loop.

Each tick:
  1. Compute elapsed dt since last tick.
  2. Call process.update(dt) to advance physics and get the new state.
  3. Set digital GPIO outputs (shutter, vent valve).
  4. Read all sensors over SPI.
  5. Hand the bundle to the logger.

The collector owns the process clock; the main thread only reads process.state.
"""
import threading
import time

import gpio_sim.gpio as GPIO
from coating_process import CoatingProcess, ProcessState
from logger import RunLogger
from sensors.base import BaseSensor

# BCM GPIO pin assignments
PIN_SHUTTER    = 17   # output — deposition shutter enable
PIN_PUMP_STAT  = 27   # input  — pump running (driven by the process internally)
PIN_VENT_VALVE = 22   # output — chamber vent valve


class DataCollector:
    def __init__(
        self,
        run_id: str,
        process: CoatingProcess,
        sensors: list[BaseSensor],
        logger: RunLogger,
        sample_rate_hz: float = 2.0,
    ) -> None:
        self.run_id = run_id
        self._process = process
        self._sensors = sensors
        self._logger = logger
        self._interval = 1.0 / sample_rate_hz

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    def start(self) -> None:
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(PIN_SHUTTER,    GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(PIN_VENT_VALVE, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(PIN_PUMP_STAT,  GPIO.IN)

        for s in self._sensors:
            s.open()

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, name="collector", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5.0)
        for s in self._sensors:
            s.close()
        GPIO.cleanup()

    def _run(self) -> None:
        last_tick = time.monotonic()
        while not self._stop_event.is_set():
            now = time.monotonic()
            dt = now - last_tick
            last_tick = now

            state = self._process.update(dt)
            self._sync_gpio(state)
            readings = [s.read() for s in self._sensors]
            self._logger.write(state, readings)

            if self._process.is_complete:
                break

            # sleep for the remainder of the interval
            elapsed = time.monotonic() - now
            sleep_for = max(0.0, self._interval - elapsed)
            self._stop_event.wait(timeout=sleep_for)

    def _sync_gpio(self, state: ProcessState) -> None:
        GPIO.output(PIN_SHUTTER,    GPIO.HIGH if state.shutter_open    else GPIO.LOW)
        GPIO.output(PIN_VENT_VALVE, GPIO.HIGH if state.vent_valve_open else GPIO.LOW)
