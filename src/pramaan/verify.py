"""Check structured numeric claims and keep the supporting source excerpts."""

from collections import defaultdict
import csv
from decimal import Decimal
import io
from operator import eq, ge, gt, le, lt
import re
from urllib.parse import urlsplit


COMPARISONS = {"eq": eq, "gte": ge, "gt": gt, "lte": le, "lt": lt}
DIMENSIONS = ("subject", "period", "metric", "unit")
CSV_HEADER = ["subject", "period", "metric", "value", "unit"]
DECIMAL = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")


def _text(record, key):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be nonempty text.")
    return value.strip()


def _objects(items, label):
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise ValueError(f"{label} must be an array of objects.")
    return items


def _decimal(value):
    if len(value) > 50 or not DECIMAL.fullmatch(value):
        raise ValueError(f"Expected a plain decimal string, got {value!r}.")
    return Decimal(value)


def _key(values):
    return tuple(" ".join(value.casefold().split()) for value in values)


def _observation(fields):
    parts = [part.strip() for part in fields]
    if len(parts) != 5 or not all(parts):
        raise ValueError("Use five nonempty fields in the order subject, period, metric, value, unit.")
    subject, period, metric, value, unit = parts
    return _key((subject, period, metric, unit)), _decimal(value)


def _pipe_rows(excerpts):
    for quote, location in excerpts:
        if "|" in quote:
            yield quote.split("|"), quote, location


def _csv_rows(text):
    with io.StringIO(text.removeprefix("\ufeff"), newline="") as stream:
        lines = stream.readlines()
    reader = csv.reader(lines, strict=True)
    try:
        if next(reader, None) != CSV_HEADER:
            raise ValueError("CSV header must be subject,period,metric,value,unit.")
        start = reader.line_num + 1
        for row in reader:
            end = reader.line_num
            if row:
                location = {"line": start}
                if end != start:
                    location["end_line"] = end
                quote = "".join(lines[start - 1:end]).rstrip("\r\n")
                yield row, quote, location
            start = end + 1
    except csv.Error as error:
        raise ValueError(f"Malformed CSV near line {reader.line_num}: {error}") from error


def _drishti_passages(result):
    if not isinstance(result, dict) or type(result.get("schema_version")) is not int:
        raise ValueError("Supply a DRISHTI v1 result object.")
    if result["schema_version"] != 1 or result.get("validation_status") not in ("complete", "partial", "missing"):
        raise ValueError("Supply a completed DRISHTI v1 extraction.")
    data = result.get("data")
    if not isinstance(data, dict):
        raise ValueError("DRISHTI result is missing its data object.")
    passages = data.get("passages", [])
    if not isinstance(passages, list) or any(not isinstance(item, str) for item in passages):
        raise ValueError("DRISHTI passages must be an array of strings.")
    matched = {}
    for item in _objects(result.get("evidence"), "DRISHTI evidence"):
        if item.get("field") != "passages":
            continue
        index = item.get("index")
        if type(index) is not int or not 0 <= index < len(passages) or index in matched:
            raise ValueError("Invalid or repeated DRISHTI evidence index.")
        if item.get("text") != passages[index]:
            raise ValueError("DRISHTI passage and evidence text differ.")
        matched[index] = {"locator": _text(item, "locator")}
    if len(matched) != len(passages):
        raise ValueError("A DRISHTI passage is missing its evidence.")
    return [(text, matched[index]) for index, text in enumerate(passages)]


def _source_rows(source):
    if ("drishti" in source) == ("text" in source):
        raise ValueError("Provide exactly one of source text or a DRISHTI result.")
    if "drishti" in source:
        result = source["drishti"]
        rows = _drishti_passages(result)
        return _text(result, "source_url"), _pipe_rows(rows)

    url = _text(source, "url")
    text = source["text"]
    if not isinstance(text, str):
        raise ValueError("Source text must be a string.")
    source_format = source.get("format", "pipe")
    if source_format == "csv":
        return url, _csv_rows(text)
    if source_format != "pipe":
        raise ValueError("Source format must be pipe or csv.")
    excerpts = ((line, {"line": number}) for number, line in enumerate(text.splitlines(), 1))
    return url, _pipe_rows(excerpts)


def _validate_url(url, from_drishti):
    try:
        parsed = urlsplit(url)
        if any(character.isspace() or ord(character) < 32 for character in url):
            raise ValueError("Whitespace or control character in source URL.")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("Credentials in source URL.")
        if parsed.scheme in ("http", "https") and parsed.hostname:
            # Accessing port checks its syntax and range.
            port = parsed.port
            if port is None or port > 0:
                return
        if from_drishti and parsed.scheme == "file" and parsed.path and parsed.port is None:
            return
    except ValueError as error:
        raise ValueError(f"Invalid source URL: {error}") from error
    raise ValueError("Provide a valid HTTP(S) source URL or a DRISHTI file URL.")


def _evidence_index(sources):
    index = defaultdict(list)
    ids, urls = set(), set()
    for source in sources:
        source_id = _text(source, "id")
        publisher = _text(source, "publisher")
        url, rows = _source_rows(source)
        _validate_url(url, "drishti" in source)
        if source_id in ids or url in urls:
            raise ValueError(f"Repeated source ID or URL for {source_id!r}.")
        ids.add(source_id)
        urls.add(url)

        seen_facts = set()
        for fields, quote, location in rows:
            try:
                dimensions, amount = _observation(fields)
            except ValueError as error:
                raise ValueError(f"{source_id} at {location}: {error}") from error
            fact = (dimensions, amount)
            if fact in seen_facts:
                continue
            seen_facts.add(fact)
            citation = {
                "source_id": source_id,
                "publisher": publisher,
                "url": url,
                "quote": quote,
                "location": location,
                "observed_value": format(amount, "f"),
            }
            if "drishti" in source:
                published_at = source["drishti"]["data"].get("publication_timestamp")
                if isinstance(published_at, str):
                    citation["published_at"] = published_at
            index[dimensions].append((amount, citation))
    return index


def verify(claims, sources):
    """Return a PRAMAAN v1 report for claim and source lists."""
    claims = _objects(claims, "claims")
    index = _evidence_index(_objects(sources, "sources"))
    results, claim_ids = [], set()
    for claim in claims:
        claim_id = _text(claim, "id")
        if claim_id in claim_ids:
            raise ValueError(f"Repeated claim ID {claim_id!r}.")
        claim_ids.add(claim_id)
        dimensions = {key: _text(claim, key) for key in DIMENSIONS}
        comparison = _text(claim, "operator")
        if comparison not in COMPARISONS:
            raise ValueError(f"{claim_id}: unknown operator {comparison!r}.")
        target = _decimal(_text(claim, "value"))
        citations = [
            {**source, "relation": "supports" if COMPARISONS[comparison](amount, target) else "contradicts"}
            for amount, source in index.get(_key(dimensions.values()), [])
        ]
        relations = {citation["relation"] for citation in citations}
        status = {
            frozenset(): "insufficient",
            frozenset({"supports"}): "supported",
            frozenset({"contradicts"}): "contradicted",
            frozenset({"supports", "contradicts"}): "conflicting",
        }[frozenset(relations)]
        results.append({
            "claim_id": claim_id,
            "claim": {**dimensions, "operator": comparison, "value": format(target, "f")},
            "status": status,
            "citations": citations,
        })
    summary = dict.fromkeys(("supported", "contradicted", "conflicting", "insufficient"), 0)
    for result in results:
        summary[result["status"]] += 1
    return {"schema_version": 1, "kind": "pramaan_verdicts", "verdicts": results, "summary": summary}
