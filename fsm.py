"""
fsm.py — Finite State Machine for library seat reservations.

This module is the single source of truth for what a seat is allowed to do.
Every route in app.py that changes a seat's status MUST go through
SeatStateMachine.transition(). Nothing else is permitted to write a seat's
state directly.

States:       AVAILABLE, RESERVED, OCCUPIED, COMPLETED
Alphabet:     reserve, check_in, end_session, reset
Accepting:    AVAILABLE (every seat must be able to return to AVAILABLE)
"""

from enum import Enum


class SeatState(str, Enum):
    """The four states a seat can be in. String-valued so it stores cleanly in SQLite."""
    AVAILABLE = "AVAILABLE"
    RESERVED = "RESERVED"
    OCCUPIED = "OCCUPIED"
    COMPLETED = "COMPLETED"


class SeatInput(str, Enum):
    """The events (alphabet) the machine responds to."""
    RESERVE = "reserve"
    CHECK_IN = "check_in"
    END_SESSION = "end_session"
    RESET = "reset"


class TransitionError(Exception):
    """Raised when an event is not valid from the current state."""
    def __init__(self, current: SeatState, event: SeatInput):
        self.current = current
        self.event = event
        super().__init__(
            f"Invalid transition: cannot '{event.value}' a seat in state "
            f"'{current.value}'."
        )


# --- The transition table -------------------------------------------------
# This is the entire DFA. Every legal move lives here and nowhere else.
TRANSITIONS: dict[tuple[SeatState, SeatInput], SeatState] = {
    (SeatState.AVAILABLE, SeatInput.RESERVE):     SeatState.RESERVED,
    (SeatState.RESERVED,  SeatInput.CHECK_IN):    SeatState.OCCUPIED,
    (SeatState.RESERVED,  SeatInput.END_SESSION): SeatState.AVAILABLE,  # no-show cancel
    (SeatState.OCCUPIED,  SeatInput.END_SESSION): SeatState.COMPLETED,
    (SeatState.COMPLETED, SeatInput.RESET):       SeatState.AVAILABLE,
}


class SeatStateMachine:
    """
    Wraps a seat's current state and validates every transition against the
    table above. Stateless in the sense that it holds no DB connection — it
    just answers "is this move legal, and what's the next state?"
    """

    def __init__(self, state: SeatState = SeatState.AVAILABLE):
        self.state = state

    def can_transition(self, event: SeatInput) -> bool:
        """True if the event is legal from the current state."""
        return (self.state, event) in TRANSITIONS

    def transition(self, event: SeatInput) -> SeatState:
        """
        Apply the event. Returns the new state.
        Raises TransitionError if the move is illegal — the state does not change.
        """
        key = (self.state, event)
        if key not in TRANSITIONS:
            raise TransitionError(self.state, event)
        self.state = TRANSITIONS[key]
        return self.state

    # Convenience wrappers so calling code reads naturally:
    #     machine.reserve()  instead of  machine.transition(SeatInput.RESERVE)
    def reserve(self) -> SeatState:
        return self.transition(SeatInput.RESERVE)

    def check_in(self) -> SeatState:
        return self.transition(SeatInput.CHECK_IN)

    def end_session(self) -> SeatState:
        """
        Handle "end session" from either RESERVED (no-show cancel) or OCCUPIED.

        OCCUPIED -> COMPLETED -> AVAILABLE (Option A: auto-fire reset)
        RESERVED -> AVAILABLE           (no-show cancel, no intermediate state)
        """
        self.transition(SeatInput.END_SESSION)
        # Only COMPLETED needs the follow-up reset to reach AVAILABLE.
        if self.state == SeatState.COMPLETED:
            self.transition(SeatInput.RESET)
        return self.state

    def reset(self) -> SeatState:
        """Force COMPLETED -> AVAILABLE (used by admin override)."""
        return self.transition(SeatInput.RESET)