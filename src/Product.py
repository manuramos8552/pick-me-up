"""
# Product.py
# Represents a retail product displayed in a ProductSlot on the Pick Me Up stand
# Author: Joseph Londono
"""

from Log import *


class Product:
    """
    Stores product metadata shown on the 16x2 LCD and the manager dashboard.

    Parameters:
    ----------
    productId : int
        Unique identifier for the product
    name : str
        Short product name
    price : float
        Product price in USD
    category : str, optional
        Product category (default: "General")
    promotion : str, optional
        Full promotional message shown on the dashboard (default: "")
    lcdPromo : str, optional
        Short <=16 character promotional message for the 16x2 LCD (default: None)
    unitsSold : int, optional
        Optional units sold counter for future expansion (default: 0)

    Examples:
    ---------
    1. p = Product(1, "Laptop", 499, "Electronics", "Buy this Laptop!")
    2. info = p.getInfo()
    3. line1, line2 = p.getLcdLines()
    """

    def __init__(self, productId, name, price, category="General", promotion="", lcdPromo=None, unitsSold=0):
        self.productId = productId
        self.name = name
        self.price = float(price)
        self.category = category
        self.promotion = promotion
        self.lcdPromo = lcdPromo if lcdPromo is not None else promotion
        self.unitsSold = unitsSold

    def getInfo(self):
        """
        Return a concise text description of the product.

        Examples:
        ---------
        1. text = product.getInfo()
        """
        price_str = f"${int(self.price)}" if self.price == int(self.price) else f"${self.price:.2f}"
        if self.promotion:
            return f"{self.name} {price_str} - {self.promotion}"
        return f"{self.name} {price_str}"

    def getLcdLines(self):
        """
        Return two <=16-character strings formatted for a 16x2 LCD screen.

        Examples:
        ---------
        1. line1, line2 = product.getLcdLines()
        """
        price_str = f"${int(self.price)}" if self.price == int(self.price) else f"${self.price:.2f}"
        line1 = f"{self.name} {price_str}"[:16]
        line2 = self.lcdPromo[:16]
        return line1, line2

    def toDict(self):
        """
        Convert the product to a JSON-serializable dictionary.

        Examples:
        ---------
        1. data = product.toDict()
        """
        return {
            "productId": self.productId,
            "name": self.name,
            "price": self.price,
            "category": self.category,
            "promotion": self.promotion,
        }


if __name__ == "__main__":
    laptop = Product(1, "Laptop", 499, "Electronics", "Buy this Laptop!")
    tv = Product(2, "TV", 799, "Electronics", "Big TV for the Family!", lcdPromo="Big TV for All!")
    phone = Product(3, "Phone", 699, "Electronics", "Phone for All!")

    for item in (laptop, tv, phone):
        l1, l2 = item.getLcdLines()
        assert len(l1) <= 16 and len(l2) <= 16
        Log.i(f"Product info: {item.getInfo()} | LCD: [{l1}] / [{l2}]")

    Log.i("Testing complete - Product checks passed")
