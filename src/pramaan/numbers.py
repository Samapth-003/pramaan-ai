"""Exact rational comparisons on decimal inputs, including non-terminating ratios."""
from fractions import Fraction as F
from .verify import _decimal, COMPARISONS
from .language import norm

SCALES = {"thousand":1000, "lakh":100000, "million":1000000, "crore":10000000, "billion":1000000000}
UNITS = {"%":("percent",1), "percent":("percent",1), "bps":("percent",F(1,100)),
         "basis points":("percent",F(1,100)), "hours":("seconds",3600), "minutes":("seconds",60),
         "days":("seconds",86400), "seconds":("seconds",1), "kg":("grams",1000),
         "g":("grams",1), "km":("metres",1000), "m":("metres",1)}

def unit(name):
    name = norm(name).replace("₹","inr").replace("$","usd")
    parts = name.split()
    if parts and parts[0] in ("inr","usd","eur") and len(parts)==2 and parts[1] in SCALES:
        return parts[0], SCALES[parts[1]]
    return UNITS.get(name, (name, 1))

def amount(value):
    if not isinstance(value, str):
        raise ValueError("Numbers must be plain decimal strings.")
    return F(_decimal(value))

def compare(claim, x):
    target = amount(claim["value"])
    tol = amount(claim.get("tolerance","0"))
    op = claim["operator"]
    if op not in COMPARISONS or tol < 0 or (tol and op != "eq"):
        raise ValueError("Invalid comparison or tolerance. Only equality accepts nonnegative tolerance.")
    return abs(x-target) <= tol if op=="eq" else COMPARISONS[op](x,target)

def calculate(claim, current, base=None):
    """Return exact value in claim units or None if the comparison lacks a definition."""
    a, factor = unit(current["unit"])
    b, goal = unit(claim["unit"])
    x = amount(current["value"])*factor
    if not base:
        return x / goal if a == b else None
    previous, scale = unit(base["unit"])
    y = amount(base["value"])*scale
    if a!=previous:
        return None
    match claim["operation"]:
        case "growth":
            return (x-y)*100/y/goal if y>0 and b=="percent" else None
        case "ratio":
            return x/y if y and b=="ratio" else None
        case "difference":
            return (x-y)/goal if a==b else None
        case "sum":
            return (x+y)/goal if a==b else None
    raise ValueError("Unknown operation.")
