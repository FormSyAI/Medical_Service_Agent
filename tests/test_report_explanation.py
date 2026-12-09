import json, unittest, httpx
from reports.config import ReportConfig
from reports.explanation import explain
from reports.privacy import approve
from reports.fields import extract_fields
from tests.test_report_fields import lines

class ExplanationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.a=approve(extract_fields(lines('症状：咳嗽3天，无发热','医嘱：多饮水，注意休息')))
        self.cfg=ReportConfig(model_url='https://example.invalid/v1/chat/completions',model_name='test',api_key='fake',allow_external=True)
    async def test_valid_one_call(self):
        seen=[]
        def handler(request):
            seen.append(json.loads(request.content));p=json.loads(seen[0]['messages'][1]['content'])
            items=[{'source_id':x['source_id'],'template_id':x['allowed_template_ids'][0]} for x in p['items']]
            return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps({'items':items})}}]})
        result=await explain(self.a,self.cfg,transport=httpx.MockTransport(handler))
        self.assertEqual(len(seen),1);self.assertEqual(result['status'],'available')
        self.assertIn('无发热',''.join(p['text'] for p in result['paragraphs']))
    async def test_missing_config_zero_calls(self):
        def handler(r):self.fail('must not send')
        r=await explain(self.a,ReportConfig(),transport=httpx.MockTransport(handler));self.assertEqual(r['status'],'unavailable')
    async def test_unsafe_response_rejected(self):
        for body in [{'items':[]},{'items':[], 'dose':'双倍'},{'items':[{'source_id':'bad','template_id':'diagnose'}]}]:
            def handler(r):return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps(body)}}]})
            with self.subTest(body=body):self.assertEqual((await explain(self.a,self.cfg,transport=httpx.MockTransport(handler)))['status'],'unavailable')
    async def test_no_retry_redirect_or_error(self):
        for code in [302,401,500]:
            calls=[]
            def handler(r):calls.append(1);return httpx.Response(code,headers={'Location':'https://elsewhere.invalid'})
            self.assertEqual((await explain(self.a,self.cfg,transport=httpx.MockTransport(handler)))['status'],'unavailable');self.assertEqual(len(calls),1)
    async def test_large_response(self):
        t=httpx.MockTransport(lambda r:httpx.Response(200,content=b'x'*300000))
        self.assertEqual((await explain(self.a,self.cfg,transport=t))['reason_code'],'model_response_invalid')
    async def test_model_timeout_no_retry(self):
        import asyncio
        calls=[]
        async def slow(r):calls.append(1);await asyncio.sleep(1);return httpx.Response(200,json={})
        cfg=ReportConfig(model_url=self.cfg.model_url,model_name='test',api_key='fake',allow_external=True,model_timeout=.02)
        result=await explain(self.a,cfg,transport=httpx.MockTransport(slow))
        self.assertEqual(result['reason_code'],'model_timeout');self.assertEqual(len(calls),1)
    async def test_cancel_during_model(self):
        import asyncio
        started=asyncio.Event();cancel=asyncio.Event();calls=[]
        async def slow(r):calls.append(1);started.set();await asyncio.sleep(60)
        task=asyncio.create_task(explain(self.a,self.cfg,cancel=cancel,transport=httpx.MockTransport(slow)))
        await started.wait();cancel.set()
        with self.assertRaises(asyncio.CancelledError):await task
        self.assertEqual(len(calls),1)
    async def test_duplicate_keys_and_tool_calls_rejected(self):
        for message in [{'content':'{"items":[],"items":[]}'},{'content':'{}','tool_calls':[{'id':'bad'}]}]:
            t=httpx.MockTransport(lambda r:httpx.Response(200,json={'choices':[{'message':message}]}))
            self.assertEqual((await explain(self.a,self.cfg,transport=t))['reason_code'],'model_response_invalid')
    async def test_malformed_envelopes_keep_partial(self):
        for body in [[],None,{'choices':[{'message':None}]},{'choices':[[]]}]:
            t=httpx.MockTransport(lambda r:httpx.Response(200,json=body) if body is not None else httpx.Response(200,content=b'null'))
            with self.subTest(body=body):self.assertEqual((await explain(self.a,self.cfg,transport=t))['reason_code'],'model_response_invalid')
