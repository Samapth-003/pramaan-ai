"""Loopback endpoint smoke test with temporary shared secrets and no external services."""
import os
import json
from pathlib import Path
from socket import socket
import secrets
import subprocess
import sys
import time
from urllib import request,error
ROOT=Path(__file__).resolve().parents[1]
name=ROOT.name.removesuffix("-ai")

def main():
    if name not in ("tarka","pramaan"):
        name_local=next(k for k in ("tarka","pramaan") if (ROOT/"src"/k).is_dir())
    else:
        name_local=name
    with socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    url=f"http://127.0.0.1:{port}/v2/"
    token=secrets.token_hex(32)
    env=dict(os.environ,PYTHONPATH=str(ROOT/"src"))
    env[name_local.upper()+"_API_KEY"]=token
    proc=subprocess.Popen([sys.executable,"-m","uvicorn",name_local+".api:create_app","--factory",
                          "--port",str(port),"--host","127.0.0.1","--log-level","error"],env=env,cwd=ROOT)
    opener=request.build_opener(request.ProxyHandler({}))
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("Service did not start.")
            try:
                with opener.open(url+"capabilities",timeout=1) as response:
                    raise RuntimeError("Unauthenticated request succeeded.")
            except error.HTTPError as exc:
                if exc.code!=401:
                    raise
                break
            except error.URLError:
                time.sleep(.05)
        else:
            raise TimeoutError("Service startup timed out.")
        route,example=("verify","assessment") if name_local=="pramaan" else ("solve","task")
        payload=(ROOT/"examples"/(example+".json")).read_bytes()
        req=request.Request(url+route,data=payload,headers={"Content-Type":"application/json",
                                                           "Authorization":"Bearer "+token})
        with opener.open(req,timeout=10) as response:
            result=json.load(response)
        if result["schema_version"]!=2:
            raise RuntimeError("Schema mismatch.")
        print(json.dumps(dict(engine=name_local,unauthorized=401,authorized=200,
                              result=result.get("summary") or result["status"])))
    finally:
        proc.terminate()
        proc.wait(timeout=10)

if __name__=="__main__":
    main()
