from risk import score, priority

def test_known_exploited_is_p1():
    assert priority(score("Medium", 0.0, True), True) == "P1"

def test_low_risk_is_p3():
    assert priority(score("Low", 0.01, False), False) == "P3"
