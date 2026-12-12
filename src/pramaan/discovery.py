"""Source ingestion, provenance grouping, data providers and feature ranking."""
import hashlib
from datetime import datetime
from collections import Counter
from math import sqrt
import re
from urllib.parse import urlsplit
from .language import norm, extract
from .verify import _text, _source_rows, _drishti_passages, _validate_url, _observation, _objects

DATES = ("published_at","retrieved_at","event_at","effective_at","valid_until","revised_at")

def timestamp(x):
    if x is None:
        return None
    if not isinstance(x, str):
        raise ValueError("Supply a timestamp with an offset.")
    t = datetime.fromisoformat(x)
    if t.utcoffset() is None:
        raise ValueError("Supply a timestamp with an offset.")
    return t

def state(citation, as_of):
    if as_of is None:
        return "undated_query"
    # Retrieval can occur later when auditing historical publications.
    if any(timestamp(citation[k]) > as_of for k in ("published_at","revised_at","effective_at","event_at")
           if citation[k]):
        return "future"
    if citation["valid_until"] and timestamp(citation["valid_until"]) <= as_of:
        return "expired"
    return "active" if any(citation[k] for k in ("published_at","effective_at","event_at","revised_at")) else "unknown"

def load(sources, as_of):
    docs, identities, urls, groups, parents = [], set(), set(), {}, {}
    def root(i):
        while parents[i] != i:
            i = parents[i]
        return i
    if len(_objects(sources,"sources"))>64:
        raise ValueError("At most 64 sources.")
    for s in sources:
        sid, publisher = _text(s, "id"), _text(s, "publisher")
        fmt = s.get("format","pipe")
        dr = "drishti" in s
        if dr == ("text" in s) or "csv_file" in s:
            raise ValueError("Supply exactly one inline source or DRISHTI response.")
        passages = _drishti_passages(s["drishti"]) if dr else []
        raw = "\n".join(p[0] for p in passages) if dr else s["text"]
        if not isinstance(raw,str) or len(raw)>64000:
            raise ValueError("Invalid text or document too long.")
        url = _text(s["drishti"] if dr else s,"source_url" if dr else "url")
        _validate_url(url,dr)
        if sid in identities or url in urls:
            raise ValueError("Repeated source id or URL.")
        identities.add(sid)
        urls.add(url)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        if "sha256" in s and s["sha256"] != digest:
            raise ValueError("Document digest mismatch.")
        dates = {k:s.get(k) for k in DATES}
        if dr:
            dates["retrieved_at"] = s["drishti"].get("retrieved_at") or dates["retrieved_at"]
            dates["published_at"] = s["drishti"]["data"].get("publication_timestamp") or dates["published_at"]
        times = {k:timestamp(v) for k,v in dates.items()}
        if times["effective_at"] and times["valid_until"] and times["effective_at"] >= times["valid_until"]:
            raise ValueError("Invalid validity interval.")
        if times["published_at"] and times["revised_at"] and times["revised_at"] < times["published_at"]:
            raise ValueError("Revision precedes publication.")
        origin = _text(s, "origin") if "origin" in s else publisher
        parents[sid] = sid
        for key in [("origin",norm(origin)),("publisher",norm(publisher)),("content",norm(raw)),
                    ("host",urlsplit(url).hostname or url)]:
            if key in groups:
                parents[root(sid)] = root(groups[key])
            groups[key] = sid
        authority = s.get("authority",0)
        if type(authority) not in (int,float) or not 0<=authority<=1 or type(s.get("primary",False)) is not bool:
            raise ValueError("Invalid authority or primary flag.")
        ref = dict(source_id=sid, publisher=publisher, url=url, sha256=digest, **dates,
                   authority=authority, primary=s.get("primary",False), origin=origin)
        ref["time_status"] = state(ref,as_of)
        def add(atom, quote, location):
            if len(docs)>=500 or len(quote)>2048:
                raise ValueError("Limit of 500 observations and 2048 characters per excerpt.")
            docs.append((atom, dict(ref, quote=quote, location=location)))
        if fmt=="prose":
            for text, loc in (passages if dr else [(raw,{})]):
                if not text.strip():
                    continue
                for row in extract(text):
                    if row["category"] in ("numeric","relation") and row.get("operator","eq")=="eq":
                        add(row,row["original"],dict(loc,span=row["span"]))
        else:
            if dr and fmt!="pipe":
                raise ValueError("DRISHTI accepts prose or pipe format.")
            for fields, quote, loc in _source_rows(s)[1]:
                dims, value = _observation(fields)
                add(dict(subject=dims[0],period=dims[1],metric=dims[2],unit=dims[3],
                         category="numeric",value=format(value,"f")),quote,loc)
    for _, ref in docs:
        ref["cluster"] = root(ref["source_id"])
    return docs

def features(text):
    words = re.findall(r"\w+", norm(text))
    # A fixed concept vocabulary for retrieval only. Final identity checks are stricter.
    synonyms = {"sales":"revenue","turnover":"revenue","profit":"earnings","provides":"offer",
                "offers":"offer","provide":"offer","uptime":"availability"}
    vector = Counter(synonyms.get(w,w) for w in words)
    return set(words), vector

def score(query, ref, relation, seen, drop):
    keys, v = query
    terms, w = features(ref["quote"])
    cosine = sum(v[t]*w[t] for t in v)/sqrt(max(1,sum(n*n for n in v.values())*sum(n*n for n in w.values())))
    values = {"keyword":len(keys & terms)/max(1,len(keys)), "vector":cosine,
              "authority":ref["authority"], "independence":int(ref["cluster"] not in seen),
              "time":int(ref["time_status"]=="active"), "direct":int(ref["primary"]),
              "contradiction":int(relation=="contradicts")}
    weights = dict(keyword=.28,vector=.32,authority=.08,independence=.08,time=.08,direct=.08,contradiction=.08)
    if drop=="keyword_only":
        return values["keyword"]
    if drop=="vector_only":
        return cosine
    return round(sum(weights[k]*values[k] for k in values if k!=drop),6)

def from_memory(store, namespace, query, limit=5):
    """Import scoped SMRITI records with real, caller-supplied HTTP source references."""
    rows = store.search(namespace,query,limit=limit,method="hybrid")
    return [dict(id=row.memory_id, publisher=row.agent, url=row.source, text=row.content,
                 format="prose", valid_until=row.expires_at, retrieved_at=row.recorded_at)
            for _,row in rows if row.source and row.source.startswith(("https://","http://"))]

def discover(query, providers, retries=1):
    """Only application-supplied, read-only provider callables can run here."""
    if type(retries) is not int or not 0<=retries<=2 or len(providers)>8:
        raise ValueError("Provider limit exceeded.")
    sources, errors, seen = [], [], {}
    for name, provider in providers.items():
        for attempt in range(retries+1):
            try:
                rows = _objects(provider(query),"provider result")
                for s in rows:
                    sid = _text(s,"id")
                    if sid in seen and s!=seen[sid]:
                        raise ValueError("Conflicting provider IDs.")
                    if sid not in seen:
                        sources.append(s)
                        seen[sid]=s
                break
            except (TimeoutError,ConnectionError,ValueError) as error:
                if attempt==retries:
                    errors.append(dict(provider=name, error=type(error).__name__, attempts=attempt+1))
    return sources, errors

def sqlite_provider(connection, namespace):
    """Build a scoped read adapter for a trusted application-provided SQLite connection."""
    if not isinstance(namespace,str) or not namespace.strip():
        raise ValueError("Namespace required.")
    def search(query):
        words=re.findall(r"\w+",query.lower())[:8]
        if not words:
            return []
        where=" OR ".join(["instr(lower(body),?)>0"]*len(words))
        sql=("SELECT id,publisher,url,body,format FROM documents WHERE namespace=? AND ("+
             where+") ORDER BY id LIMIT 64")
        return [dict(id=k,publisher=p,url=u,text=t,format=f)
                for k,p,u,t,f in connection.execute(sql,(namespace,*words))]
    return search
