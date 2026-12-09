"""Loopback, single-worker image upload API. Run with --factory and no access log."""
import asyncio,hmac,json,os,time,uuid
from fastapi import FastAPI,Request
from starlette.responses import JSONResponse
from starlette.requests import ClientDisconnect
from reports.config import ReportConfig
from reports.types import MAX_BYTES,MAX_RESPONSE,ERRORS,ReportError,error_result
from service import CustomerServiceAgent


def create_app(*,token=None,config=None,agent_factory=None,upload_timeout=15,total_timeout=90):
    token=os.environ.get('REPORT_API_TOKEN','') if token is None else token
    if not token or not token.isascii() or any(c.isspace() for c in token):raise ValueError('REPORT_API_TOKEN is required and must be an ASCII token')
    config=config or ReportConfig.from_env()
    agent_factory=agent_factory or (lambda:CustomerServiceAgent(report_config=config))
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.state.busy=False
    def failure(code):
        status,body=error_result(code,str(uuid.uuid4()))
        return JSONResponse(body,status_code=status,headers={'Cache-Control':'no-store'})
    @app.middleware('http')
    async def no_store(request,call_next):
        response=await call_next(request);response.headers['Cache-Control']='no-store';return response
    @app.post('/v1/reports/analyze')
    async def analyze(request:Request):
        if not hmac.compare_digest(request.headers.get('authorization','').encode(),('Bearer '+token).encode()):return failure('unauthorized')
        if 'origin' in request.headers:return failure('origin_forbidden')
        if request.url.query:return failure('invalid_image')
        media=request.headers.get('content-type','').split(';')[0].strip().lower()
        if media not in ('image/png','image/jpeg'):return failure('unsupported_type')
        try:
            if int(request.headers.get('content-length','0'))>MAX_BYTES:return failure('image_too_large')
        except ValueError:return failure('invalid_image')
        if app.state.busy:return failure('busy')
        app.state.busy=True
        deadline=time.monotonic()+total_timeout;cancel=asyncio.Event();watcher=None;work=None
        try:
            body=bytearray()
            try:
                async with asyncio.timeout(min(upload_timeout,total_timeout)):
                    async for chunk in request.stream():
                        if len(body)+len(chunk)>MAX_BYTES:raise ReportError('image_too_large')
                        body.extend(chunk)
            except TimeoutError:raise ReportError('upload_timeout') from None
            async def watch_disconnect():
                while True:
                    message=await request.receive()
                    if message['type']=='http.disconnect':cancel.set();return
            watcher=asyncio.create_task(watch_disconnect())
            work=asyncio.create_task(agent_factory().analyze_report(bytes(body),media,cancel=cancel,deadline=deadline))
            body.clear()
            # The Agent owns processing deadlines and partial fallback. Allow only
            # bounded teardown time here so it can return fields at the deadline.
            done,_=await asyncio.wait([work,watcher],timeout=max(0,deadline-time.monotonic())+2,return_when=asyncio.FIRST_COMPLETED)
            if watcher in done:
                cancel.set();work.cancel();await asyncio.gather(work,return_exceptions=True)
                return failure('internal_error')
            if work not in done:raise ReportError('ocr_timeout')
            result=work.result()
            if len(json.dumps(result,ensure_ascii=False).encode())>MAX_RESPONSE:raise ReportError('result_too_large')
            status=ERRORS.get((result.get('error') or {}).get('code'),(500,''))[0] if result.get('status')=='error' else 200
            return JSONResponse(result,status_code=status,headers={'Cache-Control':'no-store'})
        except ClientDisconnect:
            cancel.set();return failure('invalid_image')
        except ReportError as exc:return failure(exc.code)
        except Exception:return failure('internal_error')
        finally:
            cancel.set()
            for task in (work,watcher):
                if task and not task.done():task.cancel()
            await asyncio.gather(*(t for t in (work,watcher) if t),return_exceptions=True)
            app.state.busy=False
    return app

if __name__=='__main__':
    import uvicorn
    uvicorn.run(create_app(),host='127.0.0.1',port=8765,workers=1,access_log=False,log_level='warning')
