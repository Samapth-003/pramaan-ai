"""Bounded v2 engine. Reranking never suppresses an opposing matched observation."""
from time import perf_counter
from uuid import uuid4
from .language import extract, norm
from .verify import _text, _objects
from .numbers import compare, calculate, amount
from .discovery import load, timestamp, score, features
from .inference import infer

def _structured(rows):
    for raw in _objects(rows, "claims"):
        keys = {"id","subject","metric","period","unit","operator","value","tolerance",
                "operation","base_period","base_metric"}
        if set(raw)-keys:
            raise ValueError("Unsupported claim fields.")
        c = {k:_text(raw,k) for k in raw}
        for key in ("id","subject","period","metric","unit","operator","value"):
            _text(raw,key)
        if c.get("operation","value") not in {"value","growth","difference","sum","ratio"}:
            raise ValueError("Unsupported operation.")
        if c.get("operation","value")!="value":
            if "base_period" not in c and "base_metric" not in c:
                raise ValueError("Provide a baseline metric or period.")
            if c["operation"]=="growth" and ("base_period" not in c or "base_metric" in c or
                                              norm(c["base_period"])==norm(c["period"])):
                raise ValueError("Growth needs a different base period and the same metric.")
        elif "base_period" in c or "base_metric" in c:
            raise ValueError("Baseline supplied without an operation.")
        yield {**c,"category":"numeric","original":dict(raw)}

def _matches(row, c, baseline=False):
    if row["category"]!=c["category"] or norm(row["subject"])!=norm(c["subject"]):
        return False
    period = c.get("base_period",c["period"]) if baseline else c["period"]
    if norm(row["period"])!=norm(period):
        return False
    if c["category"]=="relation":
        return all(norm(row[k])==norm(c[k]) for k in ("predicate","object"))
    metric = c.get("base_metric",c["metric"]) if baseline else c["metric"]
    return norm(metric)==norm(row["metric"])

def _check(c, docs, minimum, drop, classifier):
    cat = c["category"]
    valid = cat in ("numeric","relation")
    if cat=="numeric":
        compare(c,amount(c["value"]))
    derived = c.get("operation","value")!="value"
    base = [(a,r) for a,r in docs if _matches(a,c,True)] if derived else [(None,None)]
    candidates, citations, stale, issues, seen = [], [], [], [], set()
    query = features(" ".join(str(c.get(k,"")) for k in ("subject","predicate","object","metric","period","unit")))
    for row, ref in docs:
        related = valid and _matches(row,c)
        relation = None
        if related:
            if len(base)>32:
                raise ValueError("Too many competing baselines.")
            for prev, prevref in base:
                if prevref and prevref["source_id"]!=ref["source_id"]:
                    continue
                extra = {}
                if cat=="numeric":
                    x = calculate(c,row,prev)
                    if x is None:
                        issues.append("Incompatible units or undefined denominator.")
                        continue
                    extra["calculation"] = dict(operation=c.get("operation","value"),
                        inputs=[{k:d[k] for k in ("metric","period","unit","value")} for d in (row,prev) if d],
                        result=str(x), unit=c["unit"], target=c["value"], tolerance=c.get("tolerance","0"))
                    ok = compare(c,x)
                else:
                    ok = row["negative"]==c["negative"]
                    prediction = classifier(row,c)
                    extra["nli"] = prediction
                    if prediction["label"]!=("entailment" if ok else "contradiction"):
                        issues.append("Model and predicate comparison disagree.")
                        continue
                relation = "supports" if ok else "contradicts"
                citation = dict(ref,relation=relation,**extra)
                if prevref:
                    citation["baseline"] = prevref
                if ref["time_status"] in ("expired","future","unknown"):
                    stale.append(citation)
                else:
                    citations.append(citation)
                if len(citations)+len(stale)>128:
                    raise ValueError("Too many matched observations.")
        rank = score(query,ref,relation,seen,drop)
        # Exact scope alignment outranks lexical distractors, irrespective of polarity.
        if drop not in ("scope","keyword_only","vector_only"):
            rank = round(.65*rank+.35*int(related),6)
        candidates.append(dict(source_id=ref["source_id"],location=ref["location"],score=rank))
        seen.add(ref["cluster"])
    ranked = sorted(candidates,key=lambda i:-i["score"])[:5]
    sides = {r["relation"] for r in citations}
    n = len({r["cluster"] for r in citations})
    if not valid:
        status = "NOT_VERIFIABLE"
    elif len(sides)>1:
        status = "CONFLICTING_EVIDENCE"
    elif "Model and predicate comparison disagree." in issues:
        status = "INSUFFICIENT_EVIDENCE"
    elif not sides:
        status = "OUTDATED" if stale and all(r["time_status"]=="expired" for r in stale) else "INSUFFICIENT_EVIDENCE"
    elif n<minimum:
        status = "PARTIALLY_SUPPORTED" if "supports" in sides else "INSUFFICIENT_EVIDENCE"
    else:
        status = "SUPPORTED" if "supports" in sides else "REFUTED"
    if status=="INSUFFICIENT_EVIDENCE":
        issues.append("No decisive set of comparable observations.")
    if n<minimum and sides:
        issues.append("Independent source threshold unmet.")
    return dict(claim_id=c["id"],original=c["original"],span=c.get("span"),
                claim={k:v for k,v in c.items() if k not in ("original","span","id")},
                normalized={k:norm(v) if isinstance(v,str) else v for k,v in c.items()
                            if k not in ("original","span","id")},category=cat,verdict=status,
                confidence=None,citations=citations,excluded=stale,top_evidence=ranked,source_clusters=n,
                conflicts=[r["source_id"] for r in citations] if len(sides)>1 else [],
                limitations=sorted(set(issues)))

def assess(request, *, classifier=infer, drop=None):
    start = perf_counter()
    if not isinstance(request,dict) or set(request)-{"claims","text","sources","as_of","min_sources"}:
        raise ValueError("Invalid request keys.")
    if ("claims" in request)==("text" in request):
        raise ValueError("Supply either claims or text.")
    claims = extract(request["text"]) if "text" in request else list(_structured(request["claims"]))
    if not 1<=len(claims)<=40 or len(set(c["id"] for c in claims))!=len(claims):
        raise ValueError("Provide 1 to 40 unique claims.")
    minimum = request.get("min_sources",1)
    if type(minimum) is not int or not 1<=minimum<=10:
        raise ValueError("min_sources must be an integer from 1 to 10.")
    docs = load(request.get("sources",[]),timestamp(request.get("as_of")))
    if len(docs)*len(claims)>5000:
        raise ValueError("Exceeded 5000 comparisons.")
    rows = []
    for c in claims:
        started = perf_counter()
        row = _check(c,docs,minimum,drop,classifier)
        row["duration_ms"] = round(1000*(perf_counter()-started),3)
        rows.append(row)
    return dict(kind="pramaan_verdicts",schema_version=2,verification_id=uuid4().hex,
                as_of=request.get("as_of"),min_sources=minimum,verdicts=rows,
                summary={s:sum(r["verdict"]==s for r in rows) for s in sorted({r["verdict"] for r in rows})},
                methods=["controlled English","hybrid retrieval","exact rational arithmetic","predicate alignment"],
                versions={"pramaan":"0.3.0","nli":"alignment-1" if classifier is infer else "custom"},
                limitations=["Source authenticity is caller supplied.","No calibrated truth probabilities."],
                duration_ms=round(1000*(perf_counter()-start),3),errors=[])
