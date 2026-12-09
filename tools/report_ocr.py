"""Async supervisor for a fresh credential-free OCR interpreter per request."""
import asyncio, json, os, pathlib, sys, time
from reports.types import MAX_BYTES, ReportError, checkpoint
ROOT=pathlib.Path(__file__).resolve().parents[1]

async def report_ocr(image_bytes,media_type,cancel=None,deadline=None):
    checkpoint(cancel,deadline)
    if media_type not in ('image/png','image/jpeg'): raise ReportError('unsupported_type')
    if not isinstance(image_bytes,bytes) or not image_bytes: raise ReportError('invalid_image')
    if len(image_bytes)>MAX_BYTES: raise ReportError('image_too_large')
    # subprocess spawn supplies a new minimal environment before any child import.
    env={'PATH':os.defpath,'PYTHONPATH':str(ROOT),'PYTHONDONTWRITEBYTECODE':'1', 'OMP_NUM_THREADS':'2'}
    proc=await asyncio.create_subprocess_exec(sys.executable,'-m','reports.ocr_worker',media_type,
        cwd=ROOT,env=env,stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
    comm=asyncio.create_task(proc.communicate(image_bytes))
    waiter=asyncio.create_task(cancel.wait()) if cancel else None
    try:
        timeout=min(45,max(0,deadline-time.monotonic())) if deadline else 45
        done,_=await asyncio.wait([comm]+([waiter] if waiter else []),timeout=timeout,return_when=asyncio.FIRST_COMPLETED)
        checkpoint(cancel,deadline)
        if comm not in done: raise ReportError('ocr_timeout')
        output,_=comm.result()
        if proc.returncode or len(output)>2*1024*1024: raise ReportError('ocr_unavailable')
        value=json.loads(output)
        if 'error' in value: raise ReportError(value['error'])
        return value['result']
    finally:
        if proc.returncode is None:
            proc.terminate()
            try: await asyncio.wait_for(proc.wait(),1)
            except asyncio.TimeoutError:
                proc.kill();await proc.wait()
        if waiter: waiter.cancel()
        if not comm.done(): comm.cancel()
        await asyncio.gather(comm,*([waiter] if waiter else []),return_exceptions=True)
