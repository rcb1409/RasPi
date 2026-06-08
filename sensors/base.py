from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class SensorReading:
    sensor_id: str
    channel: int
    raw_counts: int   # 0-1023 (10-bit ADC)
    value: float
    units: str


class BaseSensor(ABC):
    def __init__(
        self,
        sensor_id: str,
        channel: int,
        spi_bus: int = 0,
        spi_device: int = 0,
    ) -> None:
        self.sensor_id = sensor_id
        self.channel = channel
        self.spi_bus = spi_bus
        self.spi_device = spi_device
        self._spi = None

    def open(self) -> None:
        import gpio_sim.spidev as spidev
        self._spi = spidev.SpiDev()
        self._spi.open(self.spi_bus, self.spi_device)
        self._spi.max_speed_hz = 1_350_000
        self._register_voltage_source()

    def close(self) -> None:
        if self._spi:
            self._spi.close()
            self._spi = None

    def _read_adc(self) -> int:
        """Read 10-bit counts from this sensor's ADC channel."""
        tx = [0x01, 0x80 | (self.channel << 4), 0x00]
        rx = self._spi.xfer2(tx)
        return ((rx[1] & 0x03) << 8) | rx[2]

    @abstractmethod
    def _register_voltage_source(self) -> None:
        """Register a voltage callback with the spidev mock."""

    @abstractmethod
    def read(self) -> SensorReading:
        """Return a calibrated reading from the sensor."""
