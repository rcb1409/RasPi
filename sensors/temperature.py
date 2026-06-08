"""
Substrate temperature — Type K thermocouple amplified by an AD8495.

AD8495 output: 5 mV/°C → full-scale at 3.3 V ADC ref = 660 °C.
Noise model: Gaussian ±0.3 °C RMS (thermocouple + amplifier noise floor).
"""
import random
import gpio_sim.spidev as spidev
from sensors.base import BaseSensor, SensorReading

_VREF = 3.3
_SCALE = 0.005  # V/°C  (AD8495 Seebeck + amp chain)


class TemperatureSensor(BaseSensor):
    def __init__(self, sensor_id: str, channel: int, process,
                 spi_bus: int = 0, spi_device: int = 0) -> None:
        super().__init__(sensor_id, channel, spi_bus, spi_device)
        self._process = process

    def _register_voltage_source(self) -> None:
        def voltage() -> float:
            t = self._process.state.substrate_temp
            return (t + random.gauss(0.0, 0.3)) * _SCALE

        spidev.register_channel(self.spi_bus, self.spi_device, self.channel, voltage)

    def read(self) -> SensorReading:
        counts = self._read_adc()
        temp = (counts / 1023.0 * _VREF) / _SCALE
        return SensorReading(self.sensor_id, self.channel, counts, round(temp, 2), "C")
