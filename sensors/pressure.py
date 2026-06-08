"""
Chamber pressure — capacitance manometer (MKS Baratron-style).

Encoding: log10(P [Torr]) mapped linearly across 0–3.3 V,
spanning 1e-4 Torr (0 V) → 1e3 Torr (3.3 V).
  V = (log10(P) + 4) / 7 * 3.3

Noise model: ±2% of reading, log-normally distributed.
"""
import math
import random
import gpio_sim.spidev as spidev
from sensors.base import BaseSensor, SensorReading

_VREF = 3.3
_LOG_MIN = -4.0   # log10(1e-4)
_LOG_MAX =  3.0   # log10(1e3)
_LOG_SPAN = _LOG_MAX - _LOG_MIN  # 7 decades


def _pressure_to_voltage(p_torr: float) -> float:
    p_torr = max(1e-4, min(1e3, p_torr))
    return (math.log10(p_torr) - _LOG_MIN) / _LOG_SPAN * _VREF


def _voltage_to_pressure(v: float) -> float:
    log_p = v / _VREF * _LOG_SPAN + _LOG_MIN
    return 10.0 ** log_p


class PressureSensor(BaseSensor):
    def __init__(self, sensor_id: str, channel: int, process,
                 spi_bus: int = 0, spi_device: int = 0) -> None:
        super().__init__(sensor_id, channel, spi_bus, spi_device)
        self._process = process

    def _register_voltage_source(self) -> None:
        def voltage() -> float:
            p = self._process.state.chamber_pressure
            noise_factor = random.gauss(1.0, 0.01)  # 1% RMS noise
            return _pressure_to_voltage(p * noise_factor)

        spidev.register_channel(self.spi_bus, self.spi_device, self.channel, voltage)

    def read(self) -> SensorReading:
        counts = self._read_adc()
        v = counts / 1023.0 * _VREF
        pressure = _voltage_to_pressure(v)
        return SensorReading(self.sensor_id, self.channel, counts, round(pressure, 6), "Torr")
