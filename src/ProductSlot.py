"""
# ProductSlot.py
# Manages the state machine (Ready, Lifted, Needs Refill, Refilling) for one display slot
# Author: Joseph Londono
"""

import time
from Log import *
from PickupEvent import PickupEvent


def _now_ms():
    """Return a monotonic millisecond timestamp (works on MicroPython and CPython)."""
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.time() * 1000)


def _diff_ms(now, start):
    """Return elapsed milliseconds between two timestamps."""
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(now, start)
    return now - start


class ProductSlot:
    """
    Tracks a single product slot's sensor, light feedback, timeout, and state transitions:
    Ready -> Lifted -> Ready (returned) OR Needs Refill (timeout) -> Refilling -> Ready.

    Parameters:
    ----------
    slotId : int
        Slot number (1, 2, or 3)
    product : Product
        Product assigned to this slot
    sensor : LightSensor
        Analog light sensor for this slot
    light : Light or LightStrip, optional
        Single LED (Light) or NeoPixel strip (LightStrip) (default: None)
    pixelIndex : int, optional
        Pixel index on the LightStrip if using a NeoPixel strip (default: None)
    buzzer : Buzzer, optional
        Optional slot buzzer reference (usually shared via DisplayStand) (default: None)
    timeoutSeconds : int, optional
        Seconds before a lifted product is logged as "not returned" (default: 30)
    debounceMs : int, optional
        Milliseconds a sensor state must hold steady before triggering (default: 300)

    Examples:
    ---------
    1. slot = ProductSlot(1, laptop, sensor, light=strip, pixelIndex=0, timeoutSeconds=30)
    2. slot.checkSensor()
    """

    READY = "Ready"
    LIFTED = "Lifted"
    NEEDS_REFILL = "Needs Refill"
    REFILLING = "Refilling"

    COLOR_OFF = (0, 0, 0)
    COLOR_LIFTED = (0, 0, 255)
    COLOR_NEEDS_REFILL = (255, 0, 0)
    COLOR_REFILLING = (255, 200, 0)

    def __init__(
        self,
        slotId,
        product,
        sensor,
        light=None,
        pixelIndex=None,
        buzzer=None,
        timeoutSeconds=30,
        debounceMs=300,
    ):
        self.slotId = slotId
        self.product = product
        self.sensor = sensor
        self.light = light
        self.pixelIndex = pixelIndex
        self.buzzer = buzzer
        self.timeoutSeconds = timeoutSeconds
        self.debounceMs = debounceMs

        self.status = self.READY
        self.isLifted = False
        self.liftTime = 0.0
        self._liftStartMs = 0
        self._debounceStartMs = None
        self._stand = None

        self._updateLight()

    def _updateLight(self):
        """Update this slot's NeoPixel pixel (or regular LED) to match its state."""
        if self.light is None:
            return
        if self.pixelIndex is not None and hasattr(self.light, "setPixel"):
            if self.status == self.LIFTED:
                color = self.COLOR_LIFTED
            elif self.status == self.NEEDS_REFILL:
                color = self.COLOR_NEEDS_REFILL
            elif self.status == self.REFILLING:
                color = self.COLOR_REFILLING
            else:
                color = self.COLOR_OFF
            self.light.setPixel(self.pixelIndex, color, show=True)
        elif hasattr(self.light, "on") and hasattr(self.light, "off"):
            if self.status == self.LIFTED:
                self.light.on()
            else:
                self.light.off()

    def _isSteady(self, condition, now_ms):
        """Return True once `condition` has remained True for at least `debounceMs`."""
        if condition:
            if self._debounceStartMs is None:
                self._debounceStartMs = now_ms
            elif _diff_ms(now_ms, self._debounceStartMs) >= self.debounceMs:
                self._debounceStartMs = None
                return True
        else:
            self._debounceStartMs = None
        return False

    def checkSensor(self):
        """
        Poll the slot's light sensor once (non-blocking) and advance the state machine.

        Examples:
        ---------
        1. slot.checkSensor()
        """
        now_ms = _now_ms()
        triggered = self.sensor.isTriggered()

        if self.status == self.READY:
            if self._isSteady(triggered, now_ms):
                self.onPickup()

        elif self.status == self.LIFTED:
            elapsed_ms = _diff_ms(now_ms, self._liftStartMs)
            if elapsed_ms >= self.timeoutSeconds * 1000:
                self._debounceStartMs = None
                self.markNeedsRefill()
            elif self._isSteady(not triggered, now_ms):
                self.onReturn()

        elif self.status == self.NEEDS_REFILL:
            # Ignore sensor until a logged-in manager starts a refill
            self._debounceStartMs = None

        elif self.status == self.REFILLING:
            # Ignore pickups; wait for replacement product to sit steadily on the sensor
            if self._isSteady(not triggered, now_ms):
                self.refill()

    def onPickup(self):
        """
        Transition Ready -> Lifted, activate feedback, and start the return timer.

        Examples:
        ---------
        1. slot.onPickup()
        """
        self.status = self.LIFTED
        self.isLifted = True
        self.liftTime = time.time()
        self._liftStartMs = _now_ms()
        self._updateLight()
        Log.i(f"Slot {self.slotId} ({self.product.name}): LIFTED")

        if self._stand is not None:
            self._stand.onSlotPickup(self)
        elif self.buzzer is not None:
            self.buzzer.play(600)

    def onReturn(self):
        """
        Transition Lifted -> Ready and return the logged PickupEvent.

        Examples:
        ---------
        1. event = slot.onReturn()
        """
        hold_sec = round(_diff_ms(_now_ms(), self._liftStartMs) / 1000.0, 1)
        event = PickupEvent(
            slotId=self.slotId,
            product=self.product,
            pickupTime=self.liftTime,
            returnTime=self.liftTime + int(round(hold_sec)),
            isReturned=True,
            holdSeconds=hold_sec,
        )
        self.status = self.READY
        self.isLifted = False
        self._updateLight()
        Log.i(f"Slot {self.slotId} ({self.product.name}): RETURNED after {event.getHoldSeconds()}s")

        if self._stand is not None:
            self._stand.onSlotReturn(self, event)
        return event

    def markNeedsRefill(self):
        """
        Transition Lifted -> Needs Refill after timeout and log a "not returned" event.

        Examples:
        ---------
        1. event = slot.markNeedsRefill()
        """
        event = PickupEvent(
            slotId=self.slotId,
            product=self.product,
            pickupTime=self.liftTime,
            returnTime=self.liftTime + self.timeoutSeconds,
            isReturned=False,
            holdSeconds=self.timeoutSeconds,
        )
        self.status = self.NEEDS_REFILL
        self.isLifted = False
        self._updateLight()
        Log.i(f"Slot {self.slotId} ({self.product.name}): TIMEOUT -> Needs Refill")

        if self._stand is not None:
            self._stand.onSlotTimeout(self, event)
        return event

    def startRefill(self):
        """
        Transition Needs Refill -> Refilling (only allowed from Needs Refill).

        Examples:
        ---------
        1. ok = slot.startRefill()
        """
        if self.status != self.NEEDS_REFILL:
            Log.w(f"Slot {self.slotId}: refill rejected (current status is '{self.status}')")
            return False
        self.status = self.REFILLING
        self._debounceStartMs = None
        self._updateLight()
        Log.i(f"Slot {self.slotId} ({self.product.name}): REFILLING started")

        if self._stand is not None:
            self._stand.updateScreen()
        return True

    def refill(self):
        """
        Transition Refilling -> Ready once a replacement product is detected.
        Leaves existing pickup records and pickup counts unchanged.

        Examples:
        ---------
        1. slot.refill()
        """
        if self.status != self.REFILLING:
            return False
        self.status = self.READY
        self.isLifted = False
        self._debounceStartMs = None
        self._updateLight()
        Log.i(f"Slot {self.slotId} ({self.product.name}): REFILL complete -> Ready")

        if self._stand is not None:
            self._stand.updateScreen()
        return True


if __name__ == "__main__":
    from Product import Product
    from LightSensor import LightSensor

    prod = Product(1, "Laptop", 499, "Electronics", "Buy this Laptop!")
    sensor = LightSensor(pin=26, threshold=30000, lowActive=False, name="Mock Slot 1")
    slot = ProductSlot(1, prod, sensor, timeoutSeconds=1, debounceMs=0)

    # 1. Pickup & return
    sensor.setMockValue(45000)
    slot.checkSensor()
    slot.checkSensor()
    assert slot.status == ProductSlot.LIFTED

    sensor.setMockValue(10000)
    slot.checkSensor()
    slot.checkSensor()
    assert slot.status == ProductSlot.READY

    # 2. Timeout -> Needs Refill -> Refilling -> Ready
    slot.onPickup()
    slot.markNeedsRefill()
    assert slot.status == ProductSlot.NEEDS_REFILL
    assert slot.startRefill() is True
    assert slot.status == ProductSlot.REFILLING

    sensor.setMockValue(10000)
    slot.checkSensor()
    slot.checkSensor()
    assert slot.status == ProductSlot.READY

    Log.i("Testing complete - ProductSlot state machine checks passed")
