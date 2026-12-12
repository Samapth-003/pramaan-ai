"""CPython source line coverage via sys.monitoring, including local CLI subprocesses."""
import dis
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import CodeType

def lines(code):
    result={n for _,n in dis.findlinestarts(code) if n and n>0}
    for obj in code.co_consts:
        if isinstance(obj,CodeType):
            result.update(lines(obj))
    return result

HOOK="""
import sys,atexit,json,os
from pathlib import Path
found={}
root=os.environ["PROFILE_SRC"]+os.sep
def observe(code,line):
    if code.co_filename.startswith(root):
        found.setdefault(code.co_filename,set()).add(line)
    return sys.monitoring.DISABLE
sys.monitoring.use_tool_id(3,"local-test-coverage")
sys.monitoring.register_callback(3,sys.monitoring.events.LINE,observe)
sys.monitoring.set_events(3,sys.monitoring.events.LINE)
@atexit.register
def finish():
    output=Path(os.environ["PROFILE_RESULTS"])/f"{os.getpid()}.json"
    output.write_text(json.dumps({k:list(v) for k,v in found.items()}))
"""
if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    src=root/"src"
    hits={}
    with TemporaryDirectory() as d:
        (Path(d)/"sitecustomize.py").write_text(HOOK)
        env=dict(os.environ,PROFILE_RESULTS=d,PROFILE_SRC=str(src),PYTHONPATH=os.pathsep.join([d,str(src)]))
        subprocess.run([sys.executable,"-m","unittest","discover","-s","tests","-v"],cwd=root,env=env,check=True)
        for f in Path(d).glob("*.json"):
            for path,seen in json.loads(f.read_text()).items():
                hits.setdefault(path,set()).update(seen)
    report={}
    for path in src.rglob("*.py"):
        possible=lines(compile(path.read_bytes(),str(path),"exec"))
        missed=possible-hits.get(str(path),set())
        report[path.name]=dict(hit=len(possible)-len(missed),total=len(possible),missed=sorted(missed))
    hit=sum(row["hit"] for row in report.values())
    total=sum(row["total"] for row in report.values())
    print(json.dumps(dict(hit=hit,total=total,fraction=hit/total,files=report),indent=2))
