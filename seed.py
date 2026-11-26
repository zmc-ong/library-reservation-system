"""
seed.py — populate the database with demo data.

Run once before the demo:
    python seed.py

Creates:
  - 3 users:   student1, student2 (password: password123)
               librarian (password: admin123)
  - 30 seats:  A1..A30, all AVAILABLE

Safe to re-run — it wipes and rebuilds the users and seats tables.
"""

import sqlite3
from werkzeug.security import generate_password_hash
from models import init_db, DB_PATH, get_db

TIME_SLOTS = [
    "08:00-10:00",
    "10:00-12:00",
    "12:00-14:00",
    "14:00-16:00",
    "16:00-18:00",
]


def seed():
    # Start clean so re-running always gives the same demo state.
    if __import__("os").path.exists(DB_PATH):
        __import__("os").remove(DB_PATH)

    init_db()

    with get_db() as conn:
        # Users
        users = [
            ("student1",  "password123", "student"),
            ("student2",  "password123", "student"),
            ("librarian", "admin123",    "admin"),
        ]
        for username, password, role in users:
            conn.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, generate_password_hash(password), role),
            )

        # Seats: A1..A30
        for n in range(1, 31):
            conn.execute(
                "INSERT INTO seats (label, state) VALUES (?, 'AVAILABLE')",
                (f"A{n}",),
            )

    print("Database seeded.")
    print(f"  Users:  student1 / password123")
    print(f"          student2 / password123")
    print(f"          librarian / admin123")
    print(f"  Seats:  30 (A1..A30, all AVAILABLE)")
    print(f"  Slots:  {', '.join(TIME_SLOTS)}")


if __name__ == "__main__":
    seed()