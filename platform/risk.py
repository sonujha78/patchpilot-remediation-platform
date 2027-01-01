BASE = {"Critical": 40, "High": 30, "Medium": 15, "Low": 5}

def score(severity, epss, in_kev):
    return round(BASE.get(severity, 0) + epss * 30 + (30 if in_kev else 0), 1)

def priority(points, in_kev):
    if in_kev or points >= 60:
        return "P1"
    return "P2" if points >= 30 else "P3"
