"""
Film thickness — quartz crystal microbalance (QCM) monitor.

Simplified analog output: 0–3.3 V represents 0–2000 Å.
Noise model: ±0.5 Å RMS (crystal frequency stability + digitization).
"""
import random
import gpio_sim.spidev as spidev
from sensors.base import BaseSensor, SensorReading

_VREF = 3.3
_MAX_ANGSTROM = 2000.0


class ThicknessSensor(BaseSensor):
    def __init__(self, sensor_id: str, channel: int, process,
                 spi_bus: int = 0, spi_device: int = 0) -> None:
        super().__init__(sensor_id, channel, spi_bus, spi_device)
        self._process = process

    def _register_voltage_source(self) -> None:
        def voltage() -> float:
            t = self._process.state.film_thickness
            noisy = t + random.gauss(0.0, 0.5)
            return max(0.0, noisy) / _MAX_ANGSTROM * _VREF

        spidev.register_channel(self.spi_bus, self.spi_device, self.channel, voltage)

    def read(self) -> SensorReading:
        counts = self._read_adc()
        thickness = counts / 1023.0 * _MAX_ANGSTROM
        return SensorReading(self.sensor_id, self.channel, counts, round(thickness, 1), "A")
