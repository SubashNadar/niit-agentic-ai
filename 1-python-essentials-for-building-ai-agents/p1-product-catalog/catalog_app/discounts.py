def discount_calculator(percent):
    """
    Closure that returns a discount function.
    """

    def apply_discount(price):
        return price - (price * percent / 100)

    return apply_discount