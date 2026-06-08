"""
Drop-in mock for spidev that simulates an MCP3008 10-bit ADC.

Sensor modules call register_channel() at open() time to inject a voltage
source callback for each (bus, device, channel) triple.  xfer2() runs the
MCP3008 single-ended read protocol and converts the callback's voltage to
10-bit counts, exactly as the real chip would.
"""
import threading
from typing import Callable

_channel_callbacks: dict[tuple[int, int, int], Callable[[], float]] = {}
_lock = threading.Lock()

VREF = 3.3  # ADC reference voltage (volts)


def register_channel(
    bus: int, device: int, channel: int, voltage_fn: Callable[[], float]
) -> None:
    """Inject a simulated voltage source for one ADC channel."""
    with _lock:
        _channel_callbacks[(bus, device, channel)] = voltage_fn


class SpiDev:
    def __init__(self) -> None:
        self._bus: int | None = None
        self._device: int | None = None
        self.max_speed_hz = 1_350_000
        self.mode = 0b00

    def open(self, bus: int, device: int) -> None:
        self._bus = bus
        self._device = device

    def xfer2(self, data: list[int]) -> list[int]:
        """
        MCP3008 SPI frame (3 bytes):
          TX[0] = 0x01          start bit
          TX[1] = 0x80 | ch<<4  single-ended, channel select
          TX[2] = 0x00          don't-care
          RX[1] bits[1:0] = high 2 bits of 10-bit result
          RX[2]           = low  8 bits of 10-bit result
        """
        if len(data) < 3:
            return [0, 0, 0]
        channel = (data[1] >> 4) & 0x07
        key = (self._bus, self._device, channel)
        with _lock:
            fn = _channel_callbacks.get(key)
        voltage = max(0.0, min(VREF, fn())) if fn is not None else 0.0
        counts = int(voltage / VREF * 1023)
        return [0, (counts >> 8) & 0x03, counts & 0xFF]

    def close(self) -> None:
        self._bus = None
        self._device = None
