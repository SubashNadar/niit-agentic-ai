def filter_by_price(products, min_price):
    """
    Filters products above a given price.
    """
    return list(filter(lambda p: p["price"] > min_price, products))


def filter_by_category(products, category):
    """
    Filters products by category.
    """
    return list(filter(lambda p: p["category"].lower() == category.lower(), products))


def apply_discount_to_products(products, discount_func):
    """
    Applies discount using map()
    """
    return list(map(
        lambda p: {
            **p,
            "discounted_price": round(discount_func(p["price"]), 2)
        },
        products
    ))


def display_products(products, title="Products"):
    """
    Pretty print products
    """
    print(f"\n--- {title} ---")
    for p in products:
        print(f"Name: {p['name']}")
        print(f"Price: ₹{p['price']}")
        if "discounted_price" in p:
            print(f"Discounted Price: ₹{p['discounted_price']}")
        print(f"Category: {p['category']}")
        print("-" * 30)