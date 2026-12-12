"""Controlled English claims. Unknown phrases stay visible and cannot become facts."""
import re

PERIOD = r"(?:FY\d{4}(?:-\d{2})?|\d{4}(?:-Q[1-4])?|Q[1-4] \d{4}|\d{4}-\d{2}-\d{2})"
NAME = r"[\w][\w&'-]*(?: [\w&'-]+){0,7}?"
NUMBER = r"[+-]?\d+(?:\.\d+)?"
NUMERIC = re.compile(
    rf"(?P<subject>{NAME})(?: reported | reports |'s )(?P<metric>{NAME}) "
    rf"(?:of |was |were |is )?(?P<op>at least |at most |more than |less than )?"
    rf"(?P<prefix>₹|INR |USD |EUR |\$)?\s*(?P<value>{NUMBER})"
    rf"\s*(?P<unit>%|[a-z]+(?: [a-z]+)?)?", re.I)
REL = re.compile(rf"(?P<subject>{NAME}) (?P<neg>does not |did not |never )?"
                 rf"(?P<verb>offers?|supports?|provides?|includes?|uses?|requires?|accepts?|allows?) "
                 rf"(?P<object>{NAME})", re.I)
QUALIFIER = re.compile(r"\b(if|unless|may|might|could|forecast|will|would|should|likely|expects?|"
                       r"believe|think|best|worst|probably|allegedly|predicted|estimated|rumou?red)\b", re.I)
OPS = {"at least": "gte", "at most": "lte", "more than": "gt", "less than": "lt"}
ALIASES = {"offer": "provide", "offers": "provide", "provides": "provide",
           "uses": "use", "requires": "require", "includes": "include",
           "supports": "support", "allows": "allow", "accepts": "accept"}

def norm(s):
    return " ".join(s.lower().split())

def _parse(text):
    body = text.strip().rstrip(".!")
    if text.endswith("?"):
        return {"category": "question"}
    if m := QUALIFIER.search(body):
        word = m[0].lower()
        kind = ("conditional" if word in ("if", "unless", "would") else
                "opinion" if word in ("believe", "think", "best", "worst", "should") else "prediction")
        return {"category": kind, "qualifier": m[0]}
    front = re.fullmatch(rf"In ({PERIOD}), (.+)", body, re.I)
    back = re.fullmatch(rf"(.+?) (?:in|for|during) ({PERIOD})", body, re.I)
    if front:
        period, body = front.groups()
    elif back:
        body, period = back.groups()
    else:
        return {"category": "unparsed"}
    if len(body) > 320 or re.search(r"\b(?:and|or|but|except|according to)\b", body, re.I):
        return {"category": "unparsed"}
    if m := NUMERIC.fullmatch(body):
        if re.search(r"\b(?:not|never|under|over|approximately|about|nearly)\b", body, re.I):
            return {"category": "unparsed"}
        unit = " ".join(s.strip() for s in (m["prefix"], m["unit"]) if s)
        if unit:
            return dict(subject=m["subject"], period=period, metric=m["metric"], value=m["value"],
                        unit=unit, operator=OPS.get(norm(m["op"] or ""), "eq"), category="numeric")
    if m := REL.fullmatch(body):
        verb = norm(m["verb"])
        if re.search(r"\b(?:not|no|never|without|only)\b", m["subject"]+" "+m["object"], re.I):
            return {"category": "unparsed"}
        return dict(subject=m["subject"], period=period, predicate=ALIASES.get(verb, verb),
                    object=m["object"], negative=bool(m["neg"]), category="relation")
    return {"category": "unparsed"}

def extract(text):
    """Split sentences and standalone clauses. Spans are half-open Python string offsets."""
    if not isinstance(text, str) or not text.strip() or len(text) > 64000:
        raise ValueError("Expected 1 to 64000 characters.")
    atoms = []
    start = 0
    for end in re.finditer(r"(?<=[.!?])\s+|[;\n]+|(?<!\s)\s+and\s+(?=In \d{4}, |In FY\d{4}, )|\Z", text):
        part = text[start:end.start()]
        offset = start + len(part) - len(part.lstrip())
        start = end.end()
        if part.strip():
            original = part.strip()
            atom = _parse(original)
            atoms.append({"id": f"c{len(atoms)+1}", "original": original,
                          "span": [offset, offset + len(original)], **atom})
    if not atoms:
        raise ValueError("No clauses found.")
    return atoms
