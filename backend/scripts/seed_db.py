"""
Seed the database with demo users and create all tables.

Usage (from the backend/ directory):
    python scripts/seed_db.py

The script is idempotent: it skips users that already exist.
"""
from __future__ import annotations

import sys
import os

# Allow imports from the project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mysql.connector

from app.config import settings
from app.core.security import hash_password
from app.database import create_tables

DEMO_USERS = [
    {
        "username": "alice_emp",
        "email": "alice@finsolve.com",
        "password": "demo123",
        "role": "employee",
        "department": "General",
    },
    {
        "username": "bob_finance",
        "email": "bob@finsolve.com",
        "password": "demo123",
        "role": "finance",
        "department": "Finance",
    },
    {
        "username": "carol_eng",
        "email": "carol@finsolve.com",
        "password": "demo123",
        "role": "engineering",
        "department": "Engineering",
    },
    {
        "username": "david_mkt",
        "email": "david@finsolve.com",
        "password": "demo123",
        "role": "marketing",
        "department": "Marketing",
    },
    {
        "username": "eve_ceo",
        "email": "eve@finsolve.com",
        "password": "demo123",
        "role": "c_level",
        "department": "Executive",
    },
    {
        "username": "judy_hr",
        "email": "judy@finsolve.com",
        "password": "demo123",
        "role": "hr",
        "department": "Human Resources",
    },
]


def create_database_if_not_exists() -> None:
    """Connect to MySQL without selecting a database and create finbot_db if missing."""
    conn = mysql.connector.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        charset="utf8mb4",
    )
    cursor = conn.cursor()
    cursor.execute(
        f"CREATE DATABASE IF NOT EXISTS `{settings.DB_NAME}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    cursor.close()
    conn.close()
    print(f"Database '{settings.DB_NAME}' is ready.")


def seed() -> None:
    print(f"Ensuring database '{settings.DB_NAME}' exists...")
    create_database_if_not_exists()

    print("Creating database tables...")
    create_tables()
    print("Tables created (or already exist).")

    conn = mysql.connector.connect(
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD,
        database=settings.DB_NAME,
        charset="utf8mb4",
    )
    cursor = conn.cursor()
    created = 0

    for u in DEMO_USERS:
        cursor.execute("SELECT id FROM users WHERE username = %s", (u["username"],))
        if cursor.fetchone():
            print(f"  skip: {u['username']} (already exists)")
            continue
        cursor.execute(
            "INSERT INTO users (username, email, hashed_password, role, department) VALUES (%s, %s, %s, %s, %s)",
            (u["username"], u["email"], hash_password(u["password"]), u["role"], u["department"]),
        )
        created += 1
        print(f"  created: {u['username']} ({u['role']})")

    conn.commit()
    cursor.close()
    conn.close()

    print(f"\nDone. {created} user(s) created.")
    print("\nDemo credentials (all passwords: demo123):")
    for u in DEMO_USERS:
        print(f"  {u['username']:20s}  role={u['role']}")


if __name__ == "__main__":
    seed()
