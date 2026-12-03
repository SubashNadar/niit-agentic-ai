product_catalog = []

def add_product(name, price, category, **kwargs):
    """
    Adds a single product to the catalog.
    kwargs can include stock, rating, brand, etc.
    """
    product = {
        "name": name,
        "price": price,
        "category": category
    }
    
    product.update(kwargs)

    product_catalog.append(product)


def add_products(*args):
    """
    Adds multiple products at once.
    Each argument should be a dictionary.
    """
    for product in args:
        if isinstance(product, dict):
            product_catalog.append(product)


def get_all_products():
    """Returns all products"""
    return product_catalog