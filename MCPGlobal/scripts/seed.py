#!/usr/bin/env python3
"""
scripts/seed.py
Usage:
pip install psycopg2-binary
python scripts/seed.py --file seeds/seed_data.json
"""
import os
import json
import argparse
from urllib.parse import urlparse
import psycopg2
from psycopg2.extras import execute_values

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://truetable_user:changeme@localhost:5432/truetable_db")

def create_tables(conn):
    with conn.cursor() as cur:
        cur.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id TEXT PRIMARY KEY,
            name TEXT,
            contact_email TEXT,
            contact_whatsapp TEXT,
            lead_time_days INT,
            price_multiplier NUMERIC
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS items (
            sku TEXT PRIMARY KEY,
            name TEXT,
            unit TEXT,
            par_level INT,
            current_stock INT,
            price_per_unit NUMERIC,
            velocity NUMERIC
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS sales_history (
            id SERIAL PRIMARY KEY,
            sku TEXT REFERENCES items(sku),
            day_date DATE,
            qty NUMERIC
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id SERIAL PRIMARY KEY,
            po_number TEXT,
            supplier_id TEXT REFERENCES suppliers(id),
            status TEXT,
            total NUMERIC,
            created_at TIMESTAMP DEFAULT now()
        );
        """)
    conn.commit()

def seed(conn, data):
    with conn.cursor() as cur:
        # suppliers
        suppliers = [(s["id"], s["name"], s.get("contact_email"), s.get("contact_whatsapp"),
                     s.get("lead_time_days", 1), s.get("price_multiplier", 1.0)) for s in data.get("suppliers", [])]
        if suppliers:
            execute_values(cur,
                          "INSERT INTO suppliers (id,name,contact_email,contact_whatsapp,lead_time_days,price_multiplier) VALUES %s ON CONFLICT (id) DO UPDATE SET name=EXCLUDED.name, contact_email=EXCLUDED.contact_email, contact_whatsapp=EXCLUDED.contact_whatsapp, lead_time_days=EXCLUDED.lead_time_days, price_multiplier=EXCLUDED.price_multiplier",
                          suppliers)
        
        # items
        items = [(i["sku"], i["name"], i.get("unit"), i.get("par_level", 0), i.get("current_stock", 0),
                 i.get("price_per_unit", 0), i.get("velocity", 0)) for i in data.get("items", [])]
        if items:
            execute_values(cur,
                          "INSERT INTO items (sku,name,unit,par_level,current_stock,price_per_unit,velocity) VALUES %s ON CONFLICT (sku) DO UPDATE SET name=EXCLUDED.name, unit=EXCLUDED.unit, par_level=EXCLUDED.par_level, current_stock=EXCLUDED.current_stock, price_per_unit=EXCLUDED.price_per_unit, velocity=EXCLUDED.velocity",
                          items)
        
        # sales history (simple insert for provided daily arrays)
        from datetime import date, timedelta
        sales = data.get("sales", [])
        for s in sales:
            sku = s["sku"]
            arr = s.get("daily_sales_last_7_days", [])
            for idx, qty in enumerate(arr):
                day = date.today() - timedelta(days=(len(arr)-1-idx))
                cur.execute("INSERT INTO sales_history (sku, day_date, qty) VALUES (%s, %s, %s)", (sku, day, qty))
    conn.commit()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="seeds/seed_data.json")
    args = parser.parse_args()
    
    with open(args.file, "r") as f:
        data = json.load(f)
    
    conn = psycopg2.connect(DATABASE_URL)
    create_tables(conn)
    seed(conn, data)
    conn.close()
    print("Seeding complete.")

if __name__ == "__main__":
    main()