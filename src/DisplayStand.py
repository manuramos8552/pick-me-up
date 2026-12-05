"""
# DisplayStand.py
# Coordinates the three ProductSlots, shared LCDDisplay, PassiveBuzzer, and EventLogger
# Author: Joseph Londono
"""

import time
from Log import *


def _now_ms():
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.time() * 1000)


def _diff_ms(now, start):
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(now, start)
    return now - start


class DisplayStand:
    """
    Manages the 3-slot Pick Me Up display stand, running non-blocking sensor
    polling, shared 16x2 LCD updates, non-blocking buzzer tones, and event logging.

    Parameters:
    ----------
    standId : int
        Unique identifier for the stand
    location : str
        Physical location description (e.g., "Front Aisle")
    screen : Display, optional
        Shared 16x2 LCDDisplay instance (default: None)
    buzzer : Buzzer, optional
        Shared PassiveBuzzer instance (default: None)
    logger : EventLogger, optional
        EventLogger instance for saving pickup events (default: None)

    Examples:
    ---------
    1. stand = DisplayStand(1, "Demo Table", screen=lcd, buzzer=buzzer, logger=logger)
    2. stand.addSlot(slot1)
    3. stand.checkSlots()
    """

    def __init__(self, standId=1, location="Store Front", screen=None, buzzer=None, logger=None):
        self.standId = standId
        self.location = location
        self.slots = []
        self.screen = screen
        self.buzzer = buzzer
        self.logger = logger

        self._activeSlotId = None
        self._lastLcdLines = (None, None)
        self._buzzerStopAtMs = None

    def addSlot(self, slot):
        """
        Attach a ProductSlot to this stand.

        Parameters:
        ----------
        slot : ProductSlot
            Slot to add to the stand

        Examples:
        ---------
        1. stand.addSlot(slot1)
        """
        slot._stand = self
        self.slots.append(slot)
        Log.i(f"DisplayStand {self.standId}: added Slot {slot.slotId} ({slot.product.name})")

    def getSlot(self, slotId):
        """
        Find and return a ProductSlot by its slotId, or None if not found.

        Parameters:
        ----------
        slotId : int
            Slot number (1, 2, or 3)

        Examples:
        ---------
        1. slot = stand.getSlot(1)
        """
        for slot in self.slots:
            if slot.slotId == slotId:
                return slot
        return None

    def playTone(self, tone=600, durationMs=150):
        """
        Start a non-blocking tone on the shared buzzer; checkSlots() stops it.

        Parameters:
        ----------
        tone : int, optional
            Frequency in Hz (default: 600)
        durationMs : int, optional
            Tone duration in milliseconds (default: 150)

        Examples:
        ---------
        1. stand.playTone(660, 150)
        """
        if self.buzzer is None:
            return
        self.buzzer.play(tone)
        self._buzzerStopAtMs = _now_ms() + durationMs

    def _checkBuzzer(self):
        if self._buzzerStopAtMs is not None and _diff_ms(_now_ms(), self._buzzerStopAtMs) >= 0:
            if self.buzzer is not None:
                self.buzzer.stop()
            self._buzzerStopAtMs = None

    def onSlotPickup(self, slot):
        """Handle pickup feedback when a slot transitions to Lifted."""
        self._activeSlotId = slot.slotId
        self.playTone(tone=550 + (slot.slotId * 100), durationMs=150)
        self.updateScreen()

    def onSlotReturn(self, slot, event):
        """Handle logging and LCD update when a product is returned in time."""
        if self.logger is not None:
            self.logger.log(event)
        if self._activeSlotId == slot.slotId:
            self._activeSlotId = None
        self.updateScreen()

    def onSlotTimeout(self, slot, event):
        """Handle logging and LCD update when a slot times out (Needs Refill)."""
        if self.logger is not None:
            self.logger.log(event)
        if self._activeSlotId == slot.slotId:
            self._activeSlotId = None
        self.updateScreen()

    def startRefill(self, slotId):
        """
        Start the refill process on the specified slot (only if in Needs Refill).

        Parameters:
        ----------
        slotId : int
            Slot number to refill

        Examples:
        ---------
        1. ok = stand.startRefill(1)
        """
        slot = self.getSlot(slotId)
        if slot is None:
            Log.w(f"DisplayStand: unknown slotId {slotId}")
            return False
        return slot.startRefill()

    def _showLcd(self, line1, line2):
        """Write two padded 16-char lines to the LCD only if the content changed."""
        l1 = f"{line1[:16]:<16}"
        l2 = f"{line2[:16]:<16}"
        if (l1, l2) == self._lastLcdLines:
            return
        self._lastLcdLines = (l1, l2)
        if self.screen is not None:
            self.screen.showText(l1, 0, 0)
            self.screen.showText(l2, 1, 0)

    def updateScreen(self):
        """
        Refresh the shared 16x2 LCD based on current slot states.

        Examples:
        ---------
        1. stand.updateScreen()
        """
        # 1. Show the most recently lifted product (or any currently lifted product)
        active = self.getSlot(self._activeSlotId) if self._activeSlotId is not None else None
        if active is not None and active.status == active.LIFTED:
            l1, l2 = active.product.getLcdLines()
            self._showLcd(l1, l2)
            return

        for slot in self.slots:
            if slot.status == slot.LIFTED:
                self._activeSlotId = slot.slotId
                l1, l2 = slot.product.getLcdLines()
                self._showLcd(l1, l2)
                return

        # 2. If nothing is lifted, show refill alert if any slot needs a refill
        refill_slots = [str(s.slotId) for s in self.slots if s.status == s.NEEDS_REFILL]
        if refill_slots:
            self._showLcd("Needs Refill:", "Slot " + ", ".join(refill_slots))
            return

        # 3. Default idle message
        self._showLcd("Pick Me Up!", "Lift a product")

    def checkSlots(self):
        """
        Run one non-blocking pass over all slots and stop any finished buzzer tone.

        Examples:
        ---------
        1. stand.checkSlots()
        """
        self._checkBuzzer()
        for slot in self.slots:
            slot.checkSensor()

    def getSlotStatuses(self):
        """
        Return a list of dictionaries summarizing each slot's live status.

        Examples:
        ---------
        1. statuses = stand.getSlotStatuses()
        """
        return [
            {
                "slotId": s.slotId,
                "product": s.product.name,
                "price": s.product.price,
                "promotion": s.product.promotion,
                "status": s.status,
            }
            for s in self.slots
        ]


if __name__ == "__main__":
    from Product import Product
    from LightSensor import LightSensor
    from ProductSlot import ProductSlot
    from EventLogger import EventLogger
    import os

    test_file = "_test_stand_events.json"
    logger = EventLogger(test_file)
    stand = DisplayStand(1, "Test Stand", screen=None, buzzer=None, logger=logger)

    s1 = ProductSlot(1, Product(1, "Laptop", 499, "Electronics", "Buy this Laptop!"), LightSensor(26), debounceMs=0)
    s2 = ProductSlot(2, Product(2, "TV", 799, "Electronics", "Big TV for the Family!", lcdPromo="Big TV for All!"), LightSensor(27), debounceMs=0)
    stand.addSlot(s1)
    stand.addSlot(s2)

    s1.onPickup()
    assert stand._lastLcdLines[0].strip() == "Laptop $499"
    s1.onReturn()
    assert logger.getPickupCount("Laptop") == 1
    assert stand._lastLcdLines[0].strip() == "Pick Me Up!"

    try:
        os.remove(test_file)
    except OSError:
        pass

    Log.i("Testing complete - DisplayStand checks passed")
