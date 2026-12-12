"""Compact offline walkthrough, with no dependency installation or credentials."""
from pathlib import Path
import json
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"src"))

from pramaan import assess

request=json.loads((root/"examples/assessment.json").read_text(encoding="utf-8"))
report=assess(request)
print("PRAMAAN AI  /  Local evidence check  /  Fictional example\n")
for row in report["verdicts"]:
    print(row["verdict"]," | ",row["original"])
    for ref in row["citations"]:
        print("    ",ref["relation"]," | ",ref["publisher"]," | ",ref["quote"])
print("\nTo check your own statements, edit examples/assessment.json.")
