"""Offline collaboration through public SDKs. Only uses trusted local projects."""
import argparse
import sys
import json
from pathlib import Path
from tempfile import TemporaryDirectory
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("drishti","smriti","pramaan","tarka"):
        parser.add_argument("--"+name,type=Path,default=ROOT.parent/(name+"-ai"))
    args=parser.parse_args()
    for name,path in vars(args).items():
        if (path/"src"/name).is_dir():
            sys.path.insert(0,str((path/"src").resolve()))
    try:
        from drishti import extract
        from smriti import MemoryStore
        from pramaan import assess,from_memory
        from tarka import solve
    except ImportError as exc:
        parser.exit(2,json.dumps(dict(error="dependency_unavailable",package=exc.name,
                                     hint="Install all four wheels or provide the project paths."))+"\n")
    with TemporaryDirectory() as tmp:
        db=Path(tmp)/"demo.sqlite3"
        memory=MemoryStore(db)
        namespace="side-c1"
        memory.create(namespace,"Aster offers backups in 2026-Q4.",agent="lab",
                      source="https://lab.example/report",idempotency_key="lab-report-v1")
        evidence=from_memory(memory,namespace,"Aster backups")
        if not evidence:
            raise RuntimeError("SMRITI evidence missing.")
        doc=extract(file=ROOT/"examples"/"aster-notice.html",fields=["passages","publication_timestamp"])
        if doc["validation_status"]!="complete":
            raise RuntimeError("DRISHTI failed to extract the demo.")
        evidence.append(dict(id="aster",publisher="Aster",primary=True,drishti=doc))
        evidence.append(dict(id="birch",publisher="Birch",url="https://birch.example/service",
                             text="Birch | 2026-Q4 | availability | 99.70 | percent"))
        request=dict(text="Aster's availability was at least 99.9% in 2026-Q4. "
                     "Aster offers backups in 2026-Q4. Birch's availability was at least 99.9% in 2026-Q4.",
                     sources=evidence)
        checked=assess(request)
        statuses=[v["verdict"] for v in checked["verdicts"]]
        if statuses!=["SUPPORTED","SUPPORTED","REFUTED"]:
            raise RuntimeError("Unexpected claim status.")
        first=checked["verdicts"][0]["citations"][0]
        if "locator" not in first["location"] or not first.get("published_at"):
            raise RuntimeError("Missing DOM evidence or publication time.")
        task=dict(objective="Compare two fictional service providers",steps=[
            dict(id="compare",tool="rank",args=dict(report=checked,
                 criteria=[dict(id="cost",weight=1,direction="min",max=8000)],
                 options=[dict(id="Aster",scores=dict(cost=7000),required=["c1","c2"]),
                          dict(id="Birch",scores=dict(cost=6500),required=["c3"])]))])
        report=solve(task)
        outcome=report["trace"][0]["result"]
        if not outcome or outcome["selected"]!=["Aster"]:
            raise RuntimeError("Unexpected decision.")
        item=memory.create(namespace,json.dumps(report),source="TARKA local run",category="procedural",
                           idempotency_key=report["task_id"])
        reopened=MemoryStore(db).get(namespace,item.memory_id)
        if json.loads(reopened.content)!=report:
            raise RuntimeError("Decision round trip failed.")
        print(json.dumps(dict(drishti_locator=first["location"]["locator"],
                              published_at=first["published_at"],pramaan=statuses,tarka=outcome["selected"],
                              smriti_round_trip=True),indent=2))

if __name__=="__main__":
    main()
