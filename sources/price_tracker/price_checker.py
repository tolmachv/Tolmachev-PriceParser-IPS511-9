from decimal import Decimal


def price_changed(
    old_price: Decimal | float,
    new_price: Decimal | float,
) -> bool:
    return old_price != new_price
