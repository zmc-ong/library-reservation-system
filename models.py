"""
models.py — SQLite schema and data-access helpers.

Three tables:
  users        — students and librarians
  seats        — 30 seats, each with a current state (a SeatState string)
  reservations — a log of every reserve/check-in/end-session, for history

The seat's `state` column is the authoritative FSM state. Every write to it
must go through app.py calling SeatStateMachine — models.py just persists.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime

DB_PATH = "library.db"

# Mirror of fsm.SeatState values, kept as plain strings for SQL readability.
SEAT_STATES = ("AVAILABLE", "RESERVED", "OCCUPIED", "COMPLETED")


@contextmanager
def get_db():
    """Context manager: yields a connection, commits on success, closes always."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row   # lets us access columns by name
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create tables if they don't exist. Safe to call every startup."""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL UNIQUE,
                password_hash TEXT    NOT NULL,
                role          TEXT    NOT NULL CHECK (role IN ('student', 'admin'))
            );

            CREATE TABLE IF NOT EXISTS seats (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                label      TEXT    NOT NULL UNIQUE,     -- e.g. "A1", "A2", ...
                state      TEXT    NOT NULL DEFAULT 'AVAILABLE'
                                   CHECK (state IN ('AVAILABLE','RESERVED','OCCUPIED','COMPLETED')),
                current_user_id INTEGER REFERENCES users(id),
                time_slot  TEXT                              -- e.g. "08:00-10:00"
            );

            CREATE TABLE IF NOT EXISTS reservations (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                seat_id    INTEGER NOT NULL REFERENCES seats(id),
                user_id    INTEGER NOT NULL REFERENCES users(id),
                event      TEXT    NOT NULL,                 -- reserve / check_in / end_session
                from_state TEXT    NOT NULL,
                to_state   TEXT    NOT NULL,
                created_at TEXT    NOT NULL
            );
        """)


# --- Seat helpers ---------------------------------------------------------

def list_seats():
    with get_db() as conn:
        return conn.execute("SELECT * FROM seats ORDER BY id").fetchall()


def get_seat(seat_id):
    with get_db() as conn:
        return conn.execute("SELECT * FROM seats WHERE id = ?", (seat_id,)).fetchone()


def update_seat_state(seat_id, new_state, owner_id=None, time_slot=None, actor_id=None):
    """
    Persist a state change and log it.

    owner_id  -> seats.current_user_id   (who owns the seat NOW; None when freeing)
    actor_id  -> reservations.user_id    (who triggered this transition; never None)
    """
    with get_db() as conn:
        current = conn.execute(
            "SELECT state FROM seats WHERE id = ?", (seat_id,)
        ).fetchone()
        if current is None:
            raise ValueError(f"Seat {seat_id} does not exist")
        from_state = current["state"]

        if actor_id is None:
            raise ValueError("update_seat_state requires actor_id (who did this?)")

        conn.execute(
            """UPDATE seats
               SET state = ?, current_user_id = ?, time_slot = ?
               WHERE id = ?""",
            (new_state, owner_id, time_slot, seat_id),
        )
        conn.execute(
            """INSERT INTO reservations
               (seat_id, user_id, event, from_state, to_state, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (seat_id, actor_id, "transition", from_state, new_state,
             datetime.utcnow().isoformat()),
        )

# --- User helpers ---------------------------------------------------------

def get_user_by_username(username):
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()


def get_user_by_id(user_id):
    with get_db() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()

def get_seat_history(seat_id):
    """All reservation events for a seat, newest last. Used by the demo."""
    with get_db() as conn:
        return conn.execute(
            """SELECT * FROM reservations
               WHERE seat_id = ?
               ORDER BY id ASC""",
            (seat_id,),
        ).fetchall()

def list_seats_with_holder():
    with get_db() as conn:
        return conn.execute("""
            SELECT s.*, u.username AS holder_username
            FROM seats s
            LEFT JOIN users u ON u.id = s.current_user_id
            ORDER BY s.id
        """).fetchall()