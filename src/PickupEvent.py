"""
# PickupEvent.py
# Represents a single shopper pickup interaction and its outcome
# Author: Joseph Londono
"""

from Log import *


class PickupEvent:
    """
    Records one product pickup event, including hold duration and whether
    the product was returned before the timeout.

    Parameters:
    ----------
    slotId : int
        Slot number (1, 2, or 3)
    product : Product or str
        Product instance (or product name string when loaded from flash)
    pickupTime : float
        Timestamp in seconds when the product was lifted
    returnTime : float, optional
        Timestamp in seconds when the product was returned or timed out (default: None)
    isReturned : bool, optional
        True if returned before timeout, False if timed out ("not returned") (default: False)

    Examples:
    ---------
    1. ev = PickupEvent(1, laptop, pickupTime=10.0, returnTime=18.5, isReturned=True)
    2. secs = ev.getHoldSeconds()
    3. label = ev.classify()
    """

    def __init__(self, slotId, product, pickupTime, returnTime=None, isReturned=False, holdSeconds=None):
        self.slotId = slotId
        self.product = product
        self.productName = product.name if hasattr(product, "name") else str(product)
        self.pickupTime = pickupTime
        self.returnTime = returnTime if returnTime is not None else pickupTime
        self.isReturned = bool(isReturned)
        self._holdSeconds = round(float(holdSeconds), 1) if holdSeconds is not None else None

    def getHoldSeconds(self):
        """
        Return the handling duration in seconds (rounded to 1 decimal place).

        Examples:
        ---------
        1. hold = event.getHoldSeconds()
        """
        if self._holdSeconds is not None:
            return max(0.0, self._holdSeconds)
        diff = self.returnTime - self.pickupTime
        if diff < 0:
            diff = 0.0
        return round(diff, 1)

    def classify(self):
        """
        Classify the interaction based on return status and hold duration.

        Examples:
        ---------
        1. label = event.classify()
        """
        if not self.isReturned:
            return "Not Returned"
        if self.getHoldSeconds() < 5.0:
            return "Quick Glance"
        return "Interested"

    def toDict(self):
        """
        Serialize this event to a JSON-friendly dictionary.

        Examples:
        ---------
        1. d = event.toDict()
        """
        return {
            "slotId": self.slotId,
            "product": self.productName,
            "pickupTime": self.pickupTime,
            "returnTime": self.returnTime,
            "holdSeconds": self.getHoldSeconds(),
            "isReturned": self.isReturned,
            "classification": self.classify(),
        }

    @classmethod
    def fromDict(cls, data):
        """
        Reconstruct a PickupEvent from a saved dictionary.

        Parameters:
        ----------
        data : dict
            Dictionary previously produced by toDict()

        Examples:
        ---------
        1. ev = PickupEvent.fromDict(saved_dict)
        """
        return cls(
            slotId=data.get("slotId", 0),
            product=data.get("product", "Unknown"),
            pickupTime=data.get("pickupTime", 0),
            returnTime=data.get("returnTime", 0),
            isReturned=data.get("isReturned", False),
            holdSeconds=data.get("holdSeconds", None),
        )


if __name__ == "__main__":
    e1 = PickupEvent(1, "Laptop", 100.0, 103.2, True)
    e2 = PickupEvent(2, "TV", 200.0, 212.5, True)
    e3 = PickupEvent(3, "Phone", 300.0, 330.0, False)

    assert e1.classify() == "Quick Glance"
    assert e2.classify() == "Interested"
    assert e3.classify() == "Not Returned"
    assert PickupEvent.fromDict(e2.toDict()).getHoldSeconds() == 12.5

    Log.i(f"Event 1: {e1.toDict()}")
    Log.i(f"Event 2: {e2.toDict()}")
    Log.i(f"Event 3: {e3.toDict()}")
    Log.i("Testing complete - PickupEvent checks passed")
