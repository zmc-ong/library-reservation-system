"""
test_fsm.py — unit tests for the seat DFA.

Run with:  python test_fsm.py
(or:       python -m pytest test_fsm.py  if you have pytest installed)
"""

from fsm import (
    SeatStateMachine,
    SeatState,
    SeatInput,
    TransitionError,
    TRANSITIONS,
)


def check(description, actual, expected):
    status = "PASS" if actual == expected else "FAIL"
    print(f"[{status}] {description}")
    if actual != expected:
        print(f"       expected {expected!r}, got {actual!r}")
        return False
    return True


def expect_error(description, fn):
    try:
        fn()
    except TransitionError:
        print(f"[PASS] {description}")
        return True
    print(f"[FAIL] {description} (no error raised)")
    return False


def run():
    results = []

    # --- Happy path ------------------------------------------------------
    m = SeatStateMachine()
    results.append(check("starts AVAILABLE", m.state, SeatState.AVAILABLE))
    results.append(check("reserve -> RESERVED", m.reserve(), SeatState.RESERVED))
    results.append(check("check_in -> OCCUPIED", m.check_in(), SeatState.OCCUPIED))
    results.append(check("end_session -> AVAILABLE", m.end_session(), SeatState.AVAILABLE))

    # --- No-show cancel --------------------------------------------------
    m = SeatStateMachine()
    m.reserve()
    results.append(check("no-show: end_session -> AVAILABLE",
                         m.end_session(), SeatState.AVAILABLE))

    # --- Illegal transitions rejected -----------------------------------
    m = SeatStateMachine()  # AVAILABLE
    results.append(expect_error(
        "cannot check_in an AVAILABLE seat",
        lambda: m.check_in()))
    results.append(check("state unchanged after failed transition",
                         m.state, SeatState.AVAILABLE))

    m4 = SeatStateMachine()
    m4.reserve()  # AVAILABLE -> RESERVED
    results.append(expect_error(
        "cannot reserve a RESERVED seat",
        lambda: m4.reserve()))

    results.append(expect_error(
        "cannot reset an AVAILABLE seat",
        lambda: m.reset()))

    m2 = SeatStateMachine(SeatState.OCCUPIED)
    results.append(expect_error(
        "cannot reserve an OCCUPIED seat",
        lambda: m2.reserve()))

    # --- COMPLETED -> AVAILABLE via reset -------------------------------
    m3 = SeatStateMachine(SeatState.COMPLETED)
    results.append(check("COMPLETED reset -> AVAILABLE",
                         m3.reset(), SeatState.AVAILABLE))

    # --- Table integrity ------------------------------------------------
    results.append(check("table has exactly 5 transitions",
                         len(TRANSITIONS), 5))
    results.append(check("no transition leads to RESERVED except reserve",
                         [s for (f, e), s in TRANSITIONS.items()
                          if s == SeatState.RESERVED],
                         [SeatState.RESERVED]))

    total = len(results)
    passed = sum(results)
    print(f"\n{passed}/{total} tests passed")
    return passed == total


if __name__ == "__main__":
    import sys
    sys.exit(0 if run() else 1)