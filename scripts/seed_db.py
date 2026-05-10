"""
Deterministic seed script for ecommerce.db.
Generates 5,000 customers, 500 products, ~120K orders, ~300K order_items.
Fixed seed (42) for reproducibility.
"""

import sqlite3
import random
import os
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

SEED = 42
random.seed(SEED)
fake = Faker()
Faker.seed(SEED)

DB_PATH = Path(__file__).parent.parent / "data" / "ecommerce.db"
NUM_CUSTOMERS = 5_000
NUM_PRODUCTS = 500
START_DATE = datetime(2025, 10, 1)
END_DATE = datetime(2026, 3, 31)

SEGMENTS = ["Premium", "Regular", "New", "Churned"]
SEGMENT_WEIGHTS = [0.10, 0.50, 0.25, 0.15]

CATEGORIES = ["Electronics", "Clothing", "Home & Kitchen", "Books", "Sports", "Beauty", "Toys"]
CATEGORY_WEIGHTS = [0.20, 0.22, 0.18, 0.12, 0.12, 0.10, 0.06]

SUBCATEGORIES = {
    "Electronics": ["Smartphones", "Laptops", "Headphones", "Cameras", "Tablets"],
    "Clothing": ["Men's Wear", "Women's Wear", "Kids' Wear", "Footwear", "Accessories"],
    "Home & Kitchen": ["Cookware", "Bedding", "Furniture", "Decor", "Appliances"],
    "Books": ["Fiction", "Non-Fiction", "Academic", "Comics", "Self-Help"],
    "Sports": ["Fitness", "Outdoor", "Team Sports", "Yoga", "Cycling"],
    "Beauty": ["Skincare", "Haircare", "Makeup", "Fragrances", "Personal Care"],
    "Toys": ["Action Figures", "Board Games", "Educational", "Outdoor Play", "Puzzles"],
}

BRANDS = {
    "Electronics": ["Samsung", "Apple", "Sony", "LG", "Bosch"],
    "Clothing": ["Zara", "H&M", "Nike", "Adidas", "Levis"],
    "Home & Kitchen": ["IKEA", "Prestige", "Philips", "Bajaj", "Milton"],
    "Books": ["Penguin", "HarperCollins", "Oxford", "Scholastic", "Bloomsbury"],
    "Sports": ["Nike", "Adidas", "Puma", "Decathlon", "Reebok"],
    "Beauty": ["Lakme", "Loreal", "Nivea", "Dove", "Maybeline"],
    "Toys": ["Lego", "Hasbro", "Mattel", "Fisher-Price", "Funskool"],
}

PRICE_RANGES = {
    "Electronics": (500, 80000),
    "Clothing": (200, 5000),
    "Home & Kitchen": (300, 25000),
    "Books": (100, 1500),
    "Sports": (300, 15000),
    "Beauty": (100, 3000),
    "Toys": (200, 5000),
}

ORDER_STATUSES = ["Delivered", "Shipped", "Processing", "Cancelled", "Returned"]
ORDER_STATUS_WEIGHTS = [0.75, 0.10, 0.05, 0.07, 0.03]

PAYMENT_METHODS = ["Credit Card", "Debit Card", "UPI", "Net Banking", "COD", "Wallet"]
PAYMENT_WEIGHTS = [0.25, 0.20, 0.25, 0.10, 0.15, 0.05]

CITIES = [
    "Mumbai", "Delhi", "Bangalore", "Chennai", "Hyderabad",
    "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Lucknow",
]


def create_tables(conn: sqlite3.Connection):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id TEXT PRIMARY KEY,
            name TEXT,
            email TEXT,
            city TEXT,
            segment TEXT,
            signup_date DATE
        );

        CREATE TABLE IF NOT EXISTS products (
            product_id TEXT PRIMARY KEY,
            name TEXT,
            category TEXT,
            subcategory TEXT,
            brand TEXT,
            price REAL,
            rating REAL
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT,
            order_date DATE,
            order_month TEXT,
            total_amount REAL,
            discount_amount REAL,
            status TEXT,
            payment_method TEXT,
            city TEXT
        );

        CREATE TABLE IF NOT EXISTS order_items (
            item_id TEXT PRIMARY KEY,
            order_id TEXT,
            product_id TEXT,
            quantity INTEGER,
            unit_price REAL,
            total_price REAL
        );
    """)


def generate_customers() -> list[dict]:
    customers = []
    for i in range(NUM_CUSTOMERS):
        segment = random.choices(SEGMENTS, weights=SEGMENT_WEIGHTS, k=1)[0]
        signup_offset = random.randint(0, 730)
        signup_date = (START_DATE - timedelta(days=signup_offset)).strftime("%Y-%m-%d")
        customers.append({
            "customer_id": f"C{i:06d}",
            "name": fake.name(),
            "email": fake.email(),
            "city": random.choice(CITIES),
            "segment": segment,
            "signup_date": signup_date,
        })
    return customers


def generate_products() -> list[dict]:
    products = []
    for i in range(NUM_PRODUCTS):
        category = random.choices(CATEGORIES, weights=CATEGORY_WEIGHTS, k=1)[0]
        subcategory = random.choice(SUBCATEGORIES[category])
        brand = random.choice(BRANDS[category])
        low, high = PRICE_RANGES[category]
        price = round(random.uniform(low, high), 2)
        rating = round(random.uniform(3.0, 5.0), 1)
        products.append({
            "product_id": f"P{i:05d}",
            "name": f"{brand} {subcategory} {i+1}",
            "category": category,
            "subcategory": subcategory,
            "brand": brand,
            "price": price,
            "rating": rating,
        })
    return products


def _daily_order_probability(date: datetime, segment: str) -> float:
    day_of_month = date.day
    day_of_week = date.weekday()
    base_by_segment = {"Premium": 0.35, "Regular": 0.20, "New": 0.15, "Churned": 0.05}
    base = base_by_segment[segment]
    # Month-end boost (last 5 days — paydays / festival sales)
    if day_of_month >= 26:
        base += 0.15
    # Weekend boost for ecommerce
    if day_of_week >= 5:
        base += 0.08
    return min(base, 0.85)


def generate_orders(customers: list[dict], products: list[dict]) -> tuple[list[dict], list[dict]]:
    orders = []
    order_items = []
    order_counter = 0
    item_counter = 0
    delta_days = (END_DATE - START_DATE).days

    product_lookup = {p["product_id"]: p for p in products}
    product_ids = [p["product_id"] for p in products]

    for customer in customers:
        for day_offset in range(delta_days):
            date = START_DATE + timedelta(days=day_offset)
            prob = _daily_order_probability(date, customer["segment"])

            if random.random() > prob:
                continue

            order_id = f"ORD{order_counter:08d}"
            order_counter += 1

            # Each order has 1–4 items
            num_items = random.choices([1, 2, 3, 4], weights=[0.45, 0.30, 0.15, 0.10], k=1)[0]
            chosen_products = random.choices(product_ids, k=num_items)

            items_for_order = []
            order_total = 0.0
            for pid in chosen_products:
                product = product_lookup[pid]
                qty = random.randint(1, 3)
                unit_price = product["price"]
                total_price = round(unit_price * qty, 2)
                order_total += total_price
                items_for_order.append({
                    "item_id": f"ITM{item_counter:09d}",
                    "order_id": order_id,
                    "product_id": pid,
                    "quantity": qty,
                    "unit_price": unit_price,
                    "total_price": total_price,
                })
                item_counter += 1

            # Discount: Premium customers get higher discounts
            discount_pct = {"Premium": 0.15, "Regular": 0.08, "New": 0.05, "Churned": 0.02}
            disc_rate = discount_pct[customer["segment"]] * random.uniform(0.5, 1.5)
            discount = round(order_total * min(disc_rate, 0.30), 2)

            status = random.choices(ORDER_STATUSES, weights=ORDER_STATUS_WEIGHTS, k=1)[0]
            payment = random.choices(PAYMENT_METHODS, weights=PAYMENT_WEIGHTS, k=1)[0]

            orders.append({
                "order_id": order_id,
                "customer_id": customer["customer_id"],
                "order_date": date.strftime("%Y-%m-%d"),
                "order_month": date.strftime("%Y-%m"),
                "total_amount": round(order_total - discount, 2),
                "discount_amount": discount,
                "status": status,
                "payment_method": payment,
                "city": customer["city"],
            })
            order_items.extend(items_for_order)

    return orders, order_items


def seed():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(str(DB_PATH))
    create_tables(conn)

    print("Generating customers...")
    customers = generate_customers()
    pd.DataFrame(customers).to_sql("customers", conn, if_exists="append", index=False)
    print(f"  {len(customers)} customers inserted.")

    print("Generating products...")
    products = generate_products()
    pd.DataFrame(products).to_sql("products", conn, if_exists="append", index=False)
    print(f"  {len(products)} products inserted.")

    print("Generating orders and order items...")
    orders, order_items = generate_orders(customers, products)
    pd.DataFrame(orders).to_sql("orders", conn, if_exists="append", index=False)
    print(f"  {len(orders)} orders inserted.")
    pd.DataFrame(order_items).to_sql("order_items", conn, if_exists="append", index=False)
    print(f"  {len(order_items)} order items inserted.")

    # Indexes for query performance
    conn.executescript("""
        CREATE INDEX IF NOT EXISTS idx_order_date ON orders(order_date);
        CREATE INDEX IF NOT EXISTS idx_order_month ON orders(order_month);
        CREATE INDEX IF NOT EXISTS idx_order_status ON orders(status);
        CREATE INDEX IF NOT EXISTS idx_order_customer ON orders(customer_id);
        CREATE INDEX IF NOT EXISTS idx_order_city ON orders(city);
        CREATE INDEX IF NOT EXISTS idx_item_order ON order_items(order_id);
        CREATE INDEX IF NOT EXISTS idx_item_product ON order_items(product_id);
        CREATE INDEX IF NOT EXISTS idx_product_category ON products(category);
        CREATE INDEX IF NOT EXISTS idx_customer_segment ON customers(segment);
    """)

    conn.commit()
    conn.close()
    print(f"\nDatabase seeded at {DB_PATH}")


if __name__ == "__main__":
    seed()
