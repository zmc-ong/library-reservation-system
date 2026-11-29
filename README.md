# Library Seat Reservation System

A web-based seat reservation system for small university libraries. Students log in, view a grid of seats, and reserve one for a specific time slot. The system uses a **Finite State Machine (DFA)** to enforce the lifecycle of every reservation, preventing double-booking and informal "seat saving."

**Course:** Automata Theory and Formal Languages  
**Section:** CS205-2  
**Proponents:** Zophie Ong  

---

## The DFA

Each seat moves through four states. Every transition is validated by a transition table — an invalid input is rejected and the seat stays put.

```
            reserve              check_in
AVAILABLE ──────────► RESERVED ──────────► OCCUPIED
    ▲                    │                    │
    │                    │ end_session        │ end_session
    │                    │ (no-show cancel)   │
    │                    ▼                    ▼
    └──────────────── AVAILABLE ◄──────── COMPLETED
                          reset
```

| From      | Input         | To        |
| --------- | ------------- | --------- |
| AVAILABLE | reserve       | RESERVED  |
| RESERVED  | check_in      | OCCUPIED  |
| RESERVED  | end_session   | AVAILABLE |
| OCCUPIED  | end_session   | COMPLETED |
| COMPLETED | reset         | AVAILABLE |
| any       | invalid input | reject    |

`OCCUPIED → COMPLETED → AVAILABLE` is fired in a single handler call, so the student sees one smooth "Session ended" action while the DFA still records both transitions.

---

## Setup

Requires Python 3.10+.

```bash
# 1. Create and activate a virtual environment
python -m venv venv

# Windows (PowerShell)
venv\Scripts\Activate.ps1
# Windows (cmd)
venv\Scripts\activate.bat
# macOS / Linux
source venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create the database and seed demo data
python seed.py

# 4. Run the app
python app.py
```

Then open http://127.0.0.1:5000 in your browser.

### Demo accounts

| Role    | Username    | Password      |
| ------- | ----------- | ------------- |
| Student | `student1`  | `password123` |
| Student | `student2`  | `password123` |
| Admin   | `librarian` | `admin123`    |

---

## Project structure

```
library-seat-reservation/
├── app.py              # Flask routes and request handlers
├── fsm.py              # SeatStateMachine — the DFA (core logic)
├── models.py           # User, Seat, Reservation (SQLite)
├── seed.py             # Creates DB, 30 seats, 5 slots, demo users
├── requirements.txt
├── README.md
├── templates/
│   ├── login.html
│   ├── dashboard.html  # seat grid, reserve / check-in / end session
│   └── admin.html      # librarian: simulate time slot end
└── static/
    ├── style.css       # seat colors (green/yellow/blue/gray)
    └── app.js
```

---

## User manual (short version)

1. **Log in** with a student account. The dashboard shows a grid of 30 seats for the current time slot.
2. **Reserve** — click a green (AVAILABLE) seat, pick a time slot, confirm. The seat turns yellow (RESERVED) and a **Check In** button appears.
3. **Check in** — click **Check In** when you arrive. The seat turns blue (OCCUPIED).
4. **End session** — click **End Session** when you're done. The seat returns to green (AVAILABLE) for the next student.
5. **Troubleshooting** — if **Check In** doesn't respond, refresh the page. Trying to reserve an OCCUPIED seat is rejected with "Seat not available." Librarians can free a seat from the admin panel with **Simulate Time Slot End**.

---

## Demo video

[LINK](https://youtu.be/-YABbTFZ8iA)

---

## Limitations (from proposal)

- Single floor, 30 seats, 5 time slots per day.
- Manual check-in — the system cannot detect physical presence.
- No background clock; slot completion is triggered by the student's **End Session** or the librarian's **Simulate Time Slot End** button.
- Simple username/password auth — no university SSO integration.
- QR-code check-in is out of scope.
