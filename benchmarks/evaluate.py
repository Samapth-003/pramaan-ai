"""Local challenge set. No external leaderboards or truth calibration."""
from pathlib import Path
import json
from statistics import mean,median
import sys
import tracemalloc
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from pramaan import extract,assess
from pramaan.inference import infer,LABELS

def data(name):
    return json.loads((ROOT/"datasets"/(name+".json")).read_text())

def f1(rows,k):
    return 2*sum(a==b==k for a,b in rows)/max(1,sum((a==k)+(b==k) for a,b in rows))

def nli(data,temperature=1):
    probs=[]
    for a,b,label in data:
        pred=infer(extract(a)[0],extract(b)[0])
        p=[x**(1/temperature) for x in pred["scores"].values()]
        probs.append(([x/sum(p) for x in p],LABELS.index(label)))
    bins=[[] for _ in range(10)]
    for x,y in probs:
        bins[min(int(10*max(x)),9)].append(max(x)-(x.index(max(x))==y))
    return dict(count=len(probs),accuracy=mean(x.index(max(x))==y for x,y in probs),
                multiclass_brier=mean(sum((v-(i==y))**2 for i,v in enumerate(x)) for x,y in probs),
                ece=sum(abs(sum(b)) for b in bins)/len(probs),temperature=temperature)

def source(i,text):
    return dict(id=str(i),publisher=str(i),url=f"https://s{i}.example/",text=text,
                format="prose",published_at="2025-01-01T00:00:00Z")

def retrieval(ablation):
    scores=[]
    for i in range(10):
        texts=[f"Iris reported revenue of INR 2 crore in FY{2018+j}." for j in range(10)]
        sources=[source(j,s) for j,s in enumerate(texts)]
        sources[i]["text"]=f"In FY{2018+i}, Iris reported revenue of INR 20 million."
        for j,d in enumerate(sources):
            d["primary"] = j % 3 == 0
        verdict=assess(dict(text=texts[i],sources=sources),drop=ablation)["verdicts"][0]
        ids=[r["source_id"] for r in verdict["top_evidence"]]
        scores.append((str(i) in ids,ids[0]==str(i)))
    return dict(recall_5=mean(x for x,y in scores),top1=mean(y for x,y in scores))

def main():
    actual,expected=set(),set()
    for i,(s,labels) in enumerate(data("extraction")):
        actual.update((i,x["original"]) for x in extract(s) if x["category"] in ("numeric","relation"))
        expected.update((i,l) for l in labels)
    hits=len(actual & expected)
    pairs,trace,numeric,times,failures=[],[],[],[],[]
    tracemalloc.start()
    for i,(q,p,y) in enumerate(data("verification")):
        d=source(0,p)
        if y=="OUTDATED":
            d["valid_until"]="2026-01-01T00:00:00Z"
        req=dict(text=q,sources=[d],min_sources=2 if y=="PARTIALLY_SUPPORTED" else 1,as_of="2026-06-01T00:00:00Z")
        result=assess(req)
        times.append(result["duration_ms"])
        r=result["verdicts"][0]
        pairs.append((y,r["verdict"]))
        if y!=r["verdict"]:
            failures.append([i+1,y,r["verdict"]])
        if i+1 in (1,2,3,4,5,12,13,14,15,16,17):
            numeric.append(y==r["verdict"])
        for c in r["citations"]+r["excluded"]:
            trace.append(c["url"]==d["url"] and c["quote"]==p[slice(*c["location"]["span"])])
    peak=tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    dev=data("nli_dev")
    t=min([.75,1,1.25,1.5,2],key=lambda t:nli(dev,t)["multiclass_brier"])
    covered=[(a,b) for a,b in pairs if b in ("SUPPORTED","REFUTED")]
    report=dict(extraction=dict(gold=len(expected),precision=hits/len(actual),recall=hits/len(expected),
                                f1=2*hits/(len(actual)+len(expected))),
                verification=dict(n=len(pairs),macro_f1=mean(f1(pairs,k) for k in set(a for a,b in pairs)),
                  refutation_f1=f1(pairs,"REFUTED"),numeric_n=len(numeric),numeric_accuracy=mean(numeric),
                  trace_n=len(trace),traceability=mean(trace),abstention=1-len(covered)/len(pairs),
                  decisive_accuracy=mean(a==b for a,b in covered),errors=failures,
                  median_ms_profiled=median(times),peak_python_bytes=peak),
                nli=nli(data("nli_test")),nli_dev_temperature=nli(data("nli_test"),t),
                retrieval={k or "full":retrieval(k) for k in [None,"keyword_only","vector_only","keyword","vector",
                        "authority","time","independence","direct","contradiction","scope"]})
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    main()
