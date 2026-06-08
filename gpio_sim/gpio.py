"""
Drop-in mock for RPi.GPIO.
Thread-safe pin state store; on real hardware replace this module with the
actual RPi.GPIO package and the rest of the codebase is unchanged.
"""
import threading

BCM = 11
BOARD = 10
OUT = 0
IN = 1
HIGH = 1
LOW = 0
PUD_UP = 22
PUD_DOWN = 21

_mode: int | None = None
_pin_state: dict[int, int] = {}
_lock = threading.Lock()


def setmode(mode: int) -> None:
    global _mode
    _mode = mode


def setup(pin: int, direction: int, pull_up_down: int | None = None,
          initial: int = LOW) -> None:
    with _lock:
        _pin_state[pin] = initial if direction == OUT else LOW


def input(pin: int) -> int:  # noqa: A001
    with _lock:
        return _pin_state.get(pin, LOW)


def output(pin: int, value: int) -> None:
    with _lock:
        _pin_state[pin] = value


def cleanup(pins: int | list[int] | None = None) -> None:
    with _lock:
        if pins is None:
            _pin_state.clear()
        else:
            targets = [pins] if isinstance(pins, int) else pins
            for p in targets:
                _pin_state.pop(p, None)
