"""从 data/products.csv 初始化 SQLite 商品库，重复执行会重建数据表。"""
import csv
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE_DIR, "data", "products.csv")
DB_PATH = os.path.join(BASE_DIR, "data", "products.db")


def main():
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS products")
    cursor.execute("""
        CREATE TABLE products (
            product_code TEXT PRIMARY KEY,
            product_name TEXT,
            material TEXT,
            size TEXT,
            color TEXT,
            brand TEXT,
            gender TEXT,
            stock_quantity INTEGER,
            price REAL
        )
    """)
    for row in rows:
        cursor.execute(
            "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                row["product_code"], row["product_name"], row["material"],
                row["size"], row["color"], row["brand"], row["gender"],
                int(row["stock_quantity"]), float(row["price"]),
            ),
        )
    conn.commit()
    conn.close()
    print(f"已导入 {len(rows)} 条商品数据 -> {DB_PATH}")


if __name__ == "__main__":
    main()
