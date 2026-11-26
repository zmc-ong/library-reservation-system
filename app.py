"""
app.py — Flask routes for the Library Seat Reservation System.

Every route that changes a seat's state does three things, in this order:
  1. Load the current seat row from SQLite.
  2. Build a SeatStateMachine from its state and call .transition().
  3. If legal, persist the new state via models.update_seat_state().

If step 2 raises TransitionError, the route returns an error message and
nothing is written. This is the enforcement point for the DFA.
"""

from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, jsonify,
)
from werkzeug.security import check_password_hash

from fsm import SeatStateMachine, SeatState, SeatInput, TransitionError
import models
from seed import TIME_SLOTS

app = Flask(__name__)
app.secret_key = "dev-secret-change-me"   # fine for a class prototype

# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def login_required(role=None):
    """Decorator: require a logged-in user, optionally of a specific role."""
    def wrapper(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.", "error")
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("You don't have access to that page.", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return wrapper


@app.context_processor
def inject_user():
    return {
        "current_user": {
            "username": session.get("username"),
            "role": session.get("role"),
        } if "user_id" in session else None,
        "current_user_id": session.get("user_id"),
        "time_slots": TIME_SLOTS,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = models.get_user_by_username(username)
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash(f"Welcome, {user['username']}.", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required()
def dashboard():
    seats = models.list_seats()
    return render_template("dashboard.html", seats=seats, selected_slot=None)


@app.route("/seat/<int:seat_id>/history")
@login_required()
def seat_history(seat_id):
    seat = models.get_seat(seat_id)
    if not seat:
        return jsonify({"error": "Seat not found"}), 404
    rows = models.get_seat_history(seat_id)
    return jsonify([dict(r) for r in rows])


# --- Student actions -------------------------------------------------------

@app.route("/seat/<int:seat_id>/reserve", methods=["POST"])
@login_required(role="student")
def reserve(seat_id):
    slot = request.form.get("time_slot", "").strip()
    if slot not in TIME_SLOTS:
        flash("Please pick a valid time slot.", "error")
        return redirect(url_for("dashboard"))

    seat = models.get_seat(seat_id)
    if not seat:
        flash("Seat not found.", "error")
        return redirect(url_for("dashboard"))

    # ---- FSM enforcement ----
    machine = SeatStateMachine(SeatState(seat["state"]))
    try:
        new_state = machine.reserve()
    except TransitionError as e:
        flash(f"Seat not available. ({e})", "error")
        return redirect(url_for("dashboard"))

    models.update_seat_state(seat_id, new_state.value,
                         owner_id=session["user_id"],
                         time_slot=slot,
                         actor_id=session["user_id"])
    flash(f"Seat {seat['label']} reserved for {slot}.", "success")
    return redirect(url_for("dashboard"))


@app.route("/seat/<int:seat_id>/checkin", methods=["POST"])
@login_required(role="student")
def checkin(seat_id):
    seat = models.get_seat(seat_id)
    if not seat:
        flash("Seat not found.", "error")
        return redirect(url_for("dashboard"))
    if seat["current_user_id"] != session["user_id"]:
        flash("That seat isn't yours.", "error")
        return redirect(url_for("dashboard"))

    machine = SeatStateMachine(SeatState(seat["state"]))
    try:
        new_state = machine.check_in()
    except TransitionError as e:
        flash(f"Cannot check in. ({e})", "error")
        return redirect(url_for("dashboard"))

    models.update_seat_state(seat_id, new_state.value,
                         owner_id=session["user_id"],
                         time_slot=seat["time_slot"],
                         actor_id=session["user_id"])
    flash(f"Checked in to seat {seat['label']}.", "success")
    return redirect(url_for("dashboard"))


@app.route("/seat/<int:seat_id>/end", methods=["POST"])
@login_required(role="student")
def end_session(seat_id):
    seat = models.get_seat(seat_id)
    if not seat:
        flash("Seat not found.", "error")
        return redirect(url_for("dashboard"))
    if seat["current_user_id"] != session["user_id"]:
        flash("That seat isn't yours.", "error")
        return redirect(url_for("dashboard"))

    machine = SeatStateMachine(SeatState(seat["state"]))
    try:
        new_state = machine.end_session()   # handles RESERVED and OCCUPIED
    except TransitionError as e:
        flash(f"Cannot end session. ({e})", "error")
        return redirect(url_for("dashboard"))

    models.update_seat_state(seat_id, new_state.value,
                         owner_id=None,
                         time_slot=None,
                         actor_id=session["user_id"])
    flash(f"Session ended. Seat {seat['label']} is available.", "success")
    return redirect(url_for("dashboard"))


# --- Admin actions ---------------------------------------------------------

@app.route("/admin")
@login_required(role="admin")
def admin():
    seats = models.list_seats_with_holder()
    return render_template("admin.html", seats=seats)


@app.route("/admin/seat/<int:seat_id>/end_slot", methods=["POST"])
@login_required(role="admin")
def admin_end_slot(seat_id):
    """Librarian force-ends a slot: fire end_session from the current state."""
    seat = models.get_seat(seat_id)
    if not seat:
        flash("Seat not found.", "error")
        return redirect(url_for("admin"))
    machine = SeatStateMachine(SeatState(seat["state"]))
    try:
        new_state = machine.end_session()
    except TransitionError as e:
        flash(f"Not possible from {seat['state']}. ({e})", "error")
        return redirect(url_for("admin"))
    models.update_seat_state(seat_id, new_state.value,
                         owner_id=None,
                         time_slot=None,
                         actor_id=session["user_id"])
    flash(f"Seat {seat['label']} freed.", "success")
    return redirect(url_for("admin"))


# ---------------------------------------------------------------------------

if __name__ == "__main__":
    models.init_db()
    app.run(debug=True)