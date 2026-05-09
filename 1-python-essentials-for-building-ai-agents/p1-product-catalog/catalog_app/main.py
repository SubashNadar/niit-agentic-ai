from products import add_product, add_products, get_all_products
from discounts import discount_calculator
from filters import (
    filter_by_price,
    apply_discount_to_products,
    display_products
)

def main():
    add_product("Laptop", 55000, "Electronics", stock=10, brand="Dell")
    add_product("Phone", 25000, "Electronics", stock=20)
    add_product("Shoes", 3000, "Fashion", stock=50)
    
    add_products(
        {"name": "Watch", "price": 5000, "category": "Accessories"},
        {"name": "Headphones", "price": 1500, "category": "Electronics"},
        {"name": "Bag", "price": 2200, "category": "Fashion"}
    )

    all_products = get_all_products()

    festival_discount = discount_calculator(20)

    filtered_products = filter_by_price(all_products, 2000)

    discounted_products = apply_discount_to_products(filtered_products, festival_discount)

    display_products(filtered_products, "Filtered Products (Price > ₹2000)")
    display_products(discounted_products, "Discounted Products (20% OFF)")


if __name__ == "__main__":
    main()