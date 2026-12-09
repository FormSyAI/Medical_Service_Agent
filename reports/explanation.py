"""One bounded HTTPS request; model selects IDs, never supplies clinical prose."""
import asyncio,json,pathlib,time
import httpx
from reports.types import MAX_RESPONSE,checkpoint,unavailable
from reports.privacy import ApprovedPayload
TEMPLATES=json.loads((pathlib.Path(__file__).with_name('clinical_templates.json')).read_text())
SYSTEM='从items中每个source_id选择其allowed_template_ids之一。只返回JSON对象 {"items":[{"source_id":"s0","template_id":"..."}]}，每项恰好一次，可调整顺序。不要输出任何其他字段、文本、诊断或剂量。'

def strict_json(text):
    def pairs(rows):
        result={}
        for key,value in rows:
            if key in result: raise ValueError('duplicate key')
            result[key]=value
        return result
    return json.loads(text,object_pairs_hook=pairs)

def selection(value,approved):
    if not isinstance(value,dict) or set(value)!={'items'} or not isinstance(value['items'],list):raise ValueError
    rows=value['items'];allowed=approved.render
    if len(rows)!=len(allowed):raise ValueError
    seen=set();paragraphs=[]
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'source_id','template_id'}:raise ValueError
        sid,tid=row['source_id'],row['template_id']
        if not isinstance(sid,str) or not isinstance(tid,str) or sid not in allowed or sid in seen:raise ValueError
        slot=allowed[sid]
        if tid!=slot['template_id']:raise ValueError
        seen.add(sid);paragraphs.append({'text':TEMPLATES[tid].format(raw=slot['raw']),'source_line_ids':slot['source_line_ids']})
    return {'status':'available','paragraphs':paragraphs,'reason_code':None,'mode':'model_selected_templates'}

async def explain(approved,config,*,cancel=None,deadline=None,transport=None):
    checkpoint(cancel,deadline)
    if not config.ready():return unavailable('external_disabled' if not config.allow_external else 'model_not_configured')
    if not isinstance(approved,ApprovedPayload):return unavailable('privacy_rejected')
    body={'model':config.model_name,'messages':[{'role':'system','content':SYSTEM},
         {'role':'user','content':json.dumps(approved.payload,ensure_ascii=False,separators=(',',':'))}], 'temperature':0,'max_tokens':1024}
    timeout=min(config.model_timeout, max(0,deadline-time.monotonic())) if deadline else config.model_timeout
    async def send():
        async with httpx.AsyncClient(verify=True,trust_env=False,follow_redirects=False,timeout=timeout,transport=transport) as client:
            async with client.stream('POST',config.model_url,headers={'Authorization':'Bearer '+config.api_key},json=body) as response:
                if response.status_code!=200:return unavailable('model_unavailable')
                raw=bytearray()
                async for chunk in response.aiter_bytes():
                    raw.extend(chunk)
                    if len(raw)>MAX_RESPONSE:return unavailable('model_response_invalid')
                value=strict_json(raw)
                if not isinstance(value,dict):raise ValueError
                if not isinstance(value.get('choices'),list) or len(value['choices'])!=1:raise ValueError
                message=value['choices'][0]['message']
                if not isinstance(message,dict):raise ValueError
                if message.get('tool_calls') or message.get('function_call') or message.get('refusal'):raise ValueError
                return selection(strict_json(message['content']),approved)
    task=asyncio.create_task(send());waiter=asyncio.create_task(cancel.wait()) if cancel else None
    try:
        done,_=await asyncio.wait([task]+([waiter] if waiter else []),timeout=timeout,return_when=asyncio.FIRST_COMPLETED)
        if cancel and cancel.is_set():raise asyncio.CancelledError
        if task not in done:return unavailable('model_timeout')
        return task.result()
    except (httpx.HTTPError, OSError):return unavailable('model_unavailable')
    except (ValueError,TypeError,KeyError,IndexError):return unavailable('model_response_invalid')
    finally:
        for t in [task]+([waiter] if waiter else []):
            if not t.done():t.cancel()
        await asyncio.gather(task,*([waiter] if waiter else []),return_exceptions=True)
