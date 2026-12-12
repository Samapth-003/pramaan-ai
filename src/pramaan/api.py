"""Optional stateless loopback API. No file paths or remote provider configuration."""
import hmac
import json
import logging
import os
from uuid import uuid4
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from . import assess

LIMIT = 262144

def guard(obj, depth=0):
    if depth>15 or (isinstance(obj,str) and len(obj)>64000):
        raise ValueError("Oversized request.")
    if isinstance(obj,(list,dict)):
        if len(obj)>500:
            raise ValueError("Oversized array or object.")
        for x in (obj.values() if isinstance(obj,dict) else obj):
            guard(x,depth+1)
    if isinstance(obj,float) and not -1e100<=obj<=1e100:
        raise ValueError("Invalid number.")

def create_app():
    token = os.environ.get("PRAMAAN_API_KEY","")
    if len(token)<32 or not token.isascii() or any(c.isspace() for c in token):
        raise RuntimeError("Set PRAMAAN_API_KEY to at least 32 random ASCII characters.")
    app = FastAPI(title="pramaan",version="0.3.0",docs_url=None,redoc_url=None,openapi_url=None)
    log = logging.getLogger("pramaan.audit")
    @app.middleware("http")
    async def boundary(request: Request, call_next):
        request_id = uuid4().hex
        async def handle():
            authorization = request.headers.get("authorization","")
            if not hmac.compare_digest(authorization.encode(),("Bearer "+token).encode()):
                return JSONResponse({"error":"unauthorized"},401)
            if request.method=="POST":
                if request.headers.get("content-type","").split(";")[0].strip()!="application/json":
                    return JSONResponse({"error":"JSON required"},415)
                buf = bytearray()
                async for chunk in request.stream():
                    if len(buf)+len(chunk)>LIMIT:
                        return JSONResponse({"error":"payload too large"},413)
                    buf.extend(chunk)
                if request.url.path!="/v2/verify":
                    return JSONResponse({"error":"unknown operation"},404)
                try:
                    payload = json.loads(buf.decode("utf-8"))
                    guard(payload)
                    answer = await run_in_threadpool(assess,payload)
                    data = json.dumps(answer,allow_nan=False)
                    if len(data)>4_000_000:
                        raise ValueError("Answer too large.")
                    return JSONResponse(answer)
                except (ValueError,TypeError,KeyError,RecursionError,ArithmeticError,AttributeError):
                    return JSONResponse({"error":"invalid input or resource limit","request_id":request_id},422)
            return await call_next(request)
        response = await handle()
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Request-ID"]=request_id
        log.info("request=%s status=%s",request_id,response.status_code)
        return response

    @app.get("/v2/capabilities")
    def capabilities():
        return {"engine":"pramaan","version":"0.3.0","operations":["/v2/verify"],"network":False}
    return app
