"""
# EventLogger.py
# Logs PickupEvent records to flash memory and calculates product statistics
# Author: Joseph Londono
"""

import json
from Log import *
from PickupEvent import PickupEvent


class EventLogger:
    """
    Stores PickupEvent history in memory, persists events to flash memory
    as JSON, and computes per-product engagement statistics.

    Parameters:
    ----------
    filename : str, optional
        Path to the JSON file stored on Pico flash (default: "events.json")

    Examples:
    ---------
    1. logger = EventLogger("events.json")
    2. logger.loadFromFile()
    3. logger.log(event)
    4. count = logger.getPickupCount("Laptop")
    """

    def __init__(self, filename="events.json"):
        self.filename = filename
        self.events = []

    def _productName(self, product):
        return product.name if hasattr(product, "name") else str(product)

    def _eventsFor(self, product):
        target = self._productName(product)
        return [e for e in self.events if e.productName == target]

    def log(self, event):
        """
        Add a PickupEvent to memory and save the updated log to flash.

        Parameters:
        ----------
        event : PickupEvent
            Completed pickup event (returned or not returned)

        Examples:
        ---------
        1. logger.log(event)
        """
        self.events.append(event)
        Log.i(f"EventLogger: logged {event.productName} (slot {event.slotId}, returned={event.isReturned}, hold={event.getHoldSeconds()}s)")
        self.saveToFile()

    def getPickupCount(self, product):
        """
        Return total number of pickups recorded for a product.

        Parameters:
        ----------
        product : Product or str
            Product instance or product name

        Examples:
        ---------
        1. total = logger.getPickupCount("Laptop")
        """
        return len(self._eventsFor(product))

    def getNotReturnedCount(self, product):
        """
        Return total number of pickups that timed out ("not returned") for a product.

        Parameters:
        ----------
        product : Product or str
            Product instance or product name

        Examples:
        ---------
        1. not_ret = logger.getNotReturnedCount("Laptop")
        """
        return len([e for e in self._eventsFor(product) if not e.isReturned])

    def getAvgHoldTime(self, product):
        """
        Return the average hold time (in seconds) of returned pickups for a product.

        Parameters:
        ----------
        product : Product or str
            Product instance or product name

        Examples:
        ---------
        1. avg = logger.getAvgHoldTime("Laptop")
        """
        returned = [e.getHoldSeconds() for e in self._eventsFor(product) if e.isReturned]
        if not returned:
            return 0.0
        return round(sum(returned) / len(returned), 1)

    def getInterestScore(self, product):
        """
        Calculate a simple combined engagement score: pickups * avg_hold_time.

        Parameters:
        ----------
        product : Product or str
            Product instance or product name

        Examples:
        ---------
        1. score = logger.getInterestScore("Laptop")
        """
        return round(self.getPickupCount(product) * self.getAvgHoldTime(product), 1)

    def getRecentEvents(self, limit=10):
        """
        Return the most recent events as dictionaries (newest first).

        Parameters:
        ----------
        limit : int, optional
            Maximum number of recent events to return (default: 10)

        Examples:
        ---------
        1. recent = logger.getRecentEvents(5)
        """
        recent = self.events[-limit:]
        return [e.toDict() for e in reversed(recent)]

    def saveToFile(self):
        """
        Write all logged events to flash memory as JSON.

        Examples:
        ---------
        1. logger.saveToFile()
        """
        try:
            data = [e.toDict() for e in self.events]
            with open(self.filename, "w") as f:
                json.dump(data, f)
        except Exception as e:
            Log.e(f"EventLogger: failed to save to {self.filename}: {e}")

    def loadFromFile(self):
        """
        Restore previously saved events from flash memory if the file exists.

        Examples:
        ---------
        1. logger.loadFromFile()
        """
        try:
            with open(self.filename, "r") as f:
                data = json.load(f)
            self.events = [PickupEvent.fromDict(item) for item in data]
            Log.i(f"EventLogger: loaded {len(self.events)} events from {self.filename}")
        except OSError:
            Log.i(f"EventLogger: no existing log file '{self.filename}', starting fresh")
            self.events = []
        except Exception as e:
            Log.e(f"EventLogger: failed to load {self.filename}: {e}")
            self.events = []


if __name__ == "__main__":
    import os

    test_file = "_test_events.json"
    logger = EventLogger(test_file)
    logger.log(PickupEvent(1, "Laptop", 10.0, 18.0, True))
    logger.log(PickupEvent(1, "Laptop", 30.0, 42.0, True))
    logger.log(PickupEvent(1, "Laptop", 50.0, 80.0, False))

    assert logger.getPickupCount("Laptop") == 3
    assert logger.getNotReturnedCount("Laptop") == 1
    assert logger.getAvgHoldTime("Laptop") == 10.0
    assert logger.getInterestScore("Laptop") == 30.0

    reloaded = EventLogger(test_file)
    reloaded.loadFromFile()
    assert len(reloaded.events) == 3

    try:
        os.remove(test_file)
    except OSError:
        pass

    Log.i("Testing complete - EventLogger checks passed")
