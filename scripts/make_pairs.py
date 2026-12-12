"""Create labeled controlled pairs with disjoint entities, objects and periods."""
from pathlib import Path
from itertools import product
import json
base = Path(__file__).resolve().parents[1] / "datasets"
for split, firms, items, period in [
    ("train", ["Pine","Hill","Maple","Lake","Rain","Oak"], ["email","archives","messaging"], 2021),
    ("dev", ["Snow","Wind"], ["live chat","telemetry"], 2023),
    ("test", ["Willow","Cedar","Ash","Larch"], ["backup","analytics","voice"], 2025)]:
    rows = []
    for i, company in enumerate(firms):
        for j, item in enumerate(items):
            for p, h in product([0,1], repeat=2):
                def say(name, neg, obj, year, verb):
                    action = "does not "+verb if neg else verb+"s"
                    return f"{name} {action} {obj} in FY{year}."
                a = say(company, p, item, period, "offer")
                b = say(company, h, item, period, "provide")
                rows.append([a,b,"entailment" if p==h else "contradiction"])
                changes = [(firms[i-1],item,period,"offer"),(company,items[j-1],period,"offer"),
                           (company,item,period+1,"offer"),(company,item,period,"require")]
                for name, obj, year, verb in changes:
                    if (i+j+p+h)%2 == 0:
                        rows.append([a,say(name,h,obj,year,verb),"neutral"])
    (base/f"nli_{split}.json").write_text(json.dumps(rows,indent=2)+"\n")
