"""
# LightSensor.py
# Non-blocking analog light sensor for Raspberry Pi Pico ADC pins (GP26-GP28)
# Author: Joseph Londono
"""

from Log import *


class LightSensor:
    """
    Non-blocking analog light sensor wrapper for Pico ADC pins.
    Reads a single 16-bit ADC value per poll (no sleep delays) so it works
    cleanly inside a 50 ms main loop.

    Parameters:
    ----------
    pin : int
        ADC-capable GPIO pin number (26, 27, or 28 on Raspberry Pi Pico 2 W)
    threshold : int, optional
        16-bit ADC threshold (0-65535) separating product present vs. lifted (default: 30000)
    lowActive : bool, optional
        If True, sensor is triggered (product lifted) when reading < threshold.
        If False, sensor is triggered when reading > threshold. (default: False)
    name : str, optional
        Human-readable sensor name for logging (default: "LightSensor")

    Examples:
    ---------
    1. sensor = LightSensor(pin=26, threshold=30000, lowActive=False, name="Slot 1 Sensor")
    2. raw = sensor.read()
    3. lifted = sensor.isTriggered()
    """

    def __init__(self, pin, threshold=30000, lowActive=False, name="LightSensor"):
        self.pin = pin
        self.threshold = threshold
        self.lowActive = lowActive
        self.name = name
        self._adc = None
        self._mockValue = 0

        try:
            from machine import ADC
            self._adc = ADC(pin)
            Log.i(f"LightSensor '{self.name}' initialized on GP{pin} (threshold={threshold}, lowActive={lowActive})")
        except ImportError:
            Log.w(f"machine.ADC unavailable - LightSensor '{self.name}' running in mock mode")

    def read(self):
        """
        Return the current 16-bit raw ADC reading (0-65535) without sleeping.

        Examples:
        ---------
        1. value = sensor.read()
        """
        if self._adc is not None:
            return self._adc.read_u16()
        return self._mockValue

    def setMockValue(self, value):
        """
        Set a simulated ADC value when running unit tests off the Pico.

        Parameters:
        ----------
        value : int
            Simulated 16-bit ADC reading (0-65535)

        Examples:
        ---------
        1. sensor.setMockValue(45000)
        """
        self._mockValue = value

    def isTriggered(self):
        """
        Return True when the sensor indicates the product has been lifted.

        Examples:
        ---------
        1. if sensor.isTriggered(): ...
        """
        val = self.read()
        if self.lowActive:
            return val < self.threshold
        return val > self.threshold


if __name__ == "__main__":
    sensor = LightSensor(pin=26, threshold=30000, lowActive=False, name="Test LDR")
    if sensor._adc is None:
        sensor.setMockValue(15000)
        assert not sensor.isTriggered()
        sensor.setMockValue(45000)
        assert sensor.isTriggered()
        Log.i(f"Mock readings verified: triggered={sensor.isTriggered()}")
    else:
        val = sensor.read()
        Log.i(f"Live ADC reading on GP26: {val} (triggered={sensor.isTriggered()})")

    Log.i("Testing complete - LightSensor checks passed")
