from exceptions import InvalidDataError


def validate_record(record):

    """
    Validate a single sales record
    """

    try:

        product_name = record[0]
        quantity = int(record[1])
        amount = float(record[2])

        # Validate quantity
        if quantity <= 0:
            raise InvalidDataError(
                f"Invalid quantity for "
                f"{product_name}"
            )

        # Validate amount
        if amount <= 0:
            raise InvalidDataError(
                f"Invalid amount for "
                f"{product_name}"
            )

        return {
            "product_name": product_name,
            "quantity": quantity,
            "amount": amount
        }

    except ValueError:
        raise InvalidDataError(
            f"Non-numeric value found "
            f"in record: {record}"
        )