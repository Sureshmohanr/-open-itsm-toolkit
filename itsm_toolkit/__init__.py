"""Independent, educational IT service management utilities."""
from math import isfinite

def _level(value):
    if type(value) is not int or not 1 <= value <= 3:
        raise ValueError("Level must be an integer from 1 (low) to 3 (high).")
    return value

def incident_priority(impact, urgency):
    """Return P1–P4 using an illustrative, configurable-free scoring matrix."""
    score = _level(impact) + _level(urgency)
    return {6:"P1", 5:"P2", 4:"P3", 3:"P4", 2:"P4"}[score]

def change_risk(impact, complexity, reversibility_risk):
    """Return an illustrative risk band; not an approval decision."""
    score = sum(_level(x) for x in (impact, complexity, reversibility_risk))
    return "high" if score >= 8 else "medium" if score >= 5 else "low"

def sla_met(elapsed_minutes, target_minutes):
    """Check elapsed duration against a positive target; no business calendar."""
    for value in (elapsed_minutes, target_minutes):
        if type(value) not in (int, float) or not isfinite(value):
            raise ValueError("Durations must be finite numbers.")
    if elapsed_minutes < 0 or target_minutes <= 0:
        raise ValueError("Elapsed must be nonnegative and target positive.")
    return elapsed_minutes <= target_minutes

def change_success_rate(successful, total):
    """Percentage of completed changes that succeeded; None if no changes."""
    if type(successful) is not int or type(total) is not int or not 0 <= successful <= total:
        raise ValueError("Counts must be nonnegative integers, successful <= total.")
    return None if total == 0 else 100 * successful / total
