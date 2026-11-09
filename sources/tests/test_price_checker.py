from price_tracker.price_checker import price_changed


def test_price_changed():
    assert price_changed(45000, 41000)


def test_price_not_changed():
    assert not price_changed(45000, 45000)
