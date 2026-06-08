"""
Argon mass-flow controller (MFC) — analog 0–5 V output for 0–100 sccm,
voltage-divided to 0–3.3 V for the MCP3008 input.

Noise model: ±0.2 sccm RMS (MFC dither + ADC LSB).
"""
import random
import gpio_sim.spidev as spidev
from sensors.base import BaseSensor, SensorReading

_VREF = 3.3
_MAX_SCCM = 100.0


class FlowSensor(BaseSensor):
    def __init__(self, sensor_id: str, channel: int, process,
                 spi_bus: int = 0, spi_device: int = 0) -> None:
        super().__init__(sensor_id, channel, spi_bus, spi_device)
        self._process = process

    def _register_voltage_source(self) -> None:
        def voltage() -> float:
            f = self._process.state.ar_flow
            noisy = max(0.0, f + random.gauss(0.0, 0.2))
            return noisy / _MAX_SCCM * _VREF

        spidev.register_channel(self.spi_bus, self.spi_device, self.channel, voltage)

    def read(self) -> SensorReading:
        counts = self._read_adc()
        flow = counts / 1023.0 * _MAX_SCCM
        return SensorReading(self.sensor_id, self.channel, counts, round(flow, 2), "sccm")
