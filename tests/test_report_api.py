import asyncio,unittest,httpx
from report_api import create_app
from reports.config import ReportConfig

class FakeAgent:
    async def analyze_report(self,*args,**kwargs):return {'status':'partial','schema_version':1}
class APITests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):self.app=create_app(token='test-only',config=ReportConfig(),agent_factory=FakeAgent)
    async def request(self,**kwargs):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='http://localhost') as c:
            return await c.post('/v1/reports/analyze',**kwargs)
    async def test_authorization(self):
        r=await self.request(content=b'x');self.assertEqual(r.status_code,401);self.assertEqual(r.headers['cache-control'],'no-store')
    async def test_origin(self):
        r=await self.request(headers={'authorization':'Bearer test-only','origin':'https://bad.invalid'},content=b'x');self.assertEqual(r.status_code,403)
    async def test_upload(self):
        r=await self.request(headers={'authorization':'Bearer test-only','content-type':'image/png'},content=b'x');self.assertEqual(r.status_code,200)
    async def test_oversize(self):
        r=await self.request(headers={'authorization':'Bearer test-only','content-type':'image/png'},content=b'x'*(10*1024*1024+1));self.assertEqual(r.status_code,413)
    async def test_busy_and_recovery(self):
        started=asyncio.Event();release=asyncio.Event()
        class Slow:
            async def analyze_report(self,*a,**k):started.set();await release.wait();return {'status':'partial'}
        self.app=create_app(token='test-only',config=ReportConfig(),agent_factory=Slow)
        kwargs={'headers':{'authorization':'Bearer test-only','content-type':'image/png'},'content':b'x'}
        task=asyncio.create_task(self.request(**kwargs));await started.wait()
        try:self.assertEqual((await self.request(**kwargs)).status_code,429)
        finally:release.set();await task
        self.assertEqual((await self.request(**kwargs)).status_code,200)
    async def test_token_required(self):
        with self.assertRaises(ValueError):create_app(token='',config=ReportConfig())
    async def test_stream_size_without_content_length(self):
        async def stream():
            for i in range(11):yield b'x'*(1024*1024)
        r=await self.request(headers={'authorization':'Bearer test-only','content-type':'image/png'},content=stream())
        self.assertEqual(r.status_code,413)
    async def test_upload_timeout_recovers(self):
        self.app=create_app(token='test-only',config=ReportConfig(),agent_factory=FakeAgent,upload_timeout=.02)
        async def slow():await asyncio.sleep(.1);yield b'x'
        kwargs={'headers':{'authorization':'Bearer test-only','content-type':'image/png'}}
        self.assertEqual((await self.request(**kwargs,content=slow())).status_code,408)
        self.assertEqual((await self.request(**kwargs,content=b'x')).status_code,200)
    async def test_query_cannot_select_model(self):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url='http://localhost') as c:
            r=await c.post('/v1/reports/analyze?model_url=https://bad.invalid',headers={'authorization':'Bearer test-only','content-type':'image/png'},content=b'x')
        self.assertEqual(r.status_code,400)
    async def test_total_deadline_preserves_completed_fields(self):
        from unittest.mock import patch,AsyncMock
        from service import REPORT_TOOLS
        from reports.explanation import explain as original
        from tests.test_report_fields import lines
        cfg=ReportConfig(model_url='https://example.invalid/v1/chat/completions',model_name='test',api_key='fake',allow_external=True)
        async def slow(r):await asyncio.sleep(1);return httpx.Response(200,json={})
        async def fake_model(a,c,**kw):return await original(a,c,transport=httpx.MockTransport(slow),**kw)
        self.app=create_app(token='test-only',config=cfg,total_timeout=.05)
        with patch.dict(REPORT_TOOLS,{'report_ocr':AsyncMock(return_value={'lines':lines('症状：无发热'),'engine':'test','model_manifest_sha':'test'})}),patch('reports.explanation.explain',fake_model):
            r=await self.request(headers={'authorization':'Bearer test-only','content-type':'image/png'},content=b'x')
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()['status'],'partial');self.assertIsNotNone(r.json()['fields'])
