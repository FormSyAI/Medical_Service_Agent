import unittest
from unittest.mock import AsyncMock,patch,Mock
from service import CustomerServiceAgent,REPORT_TOOLS,TOOLS
from reports.config import ReportConfig
from tests.test_report_fields import lines

class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_separate_tool_no_old_model_or_state(self):
        old=Mock();old.send.side_effect=AssertionError('old model must not see report')
        agent=CustomerServiceAgent(old,report_config=ReportConfig());sentinel=object();agent.last_result=sentinel
        tool=AsyncMock(return_value={'lines':lines('症状：无发热'),'engine':'test','model_manifest_sha':'synthetic'})
        with patch.dict(REPORT_TOOLS,{'report_ocr':tool}):r=await agent.analyze_report(b'fake','image/png')
        tool.assert_awaited_once();self.assertIs(agent.last_result,sentinel);old.send.assert_not_called()
        self.assertEqual(r['status'],'partial');self.assertNotIn('report_ocr',TOOLS)
    async def test_no_external_after_ocr_error(self):
        from reports.types import ReportError
        tool=AsyncMock(side_effect=ReportError('no_text'))
        with patch.dict(REPORT_TOOLS,{'report_ocr':tool}):r=await CustomerServiceAgent().analyze_report(b'x','image/png')
        self.assertEqual(r['error']['code'],'no_text');self.assertIsNone(r['fields'])
    async def test_deadline_after_ocr_keeps_fields(self):
        import asyncio,time
        async def completed(*args,**kwargs):
            await asyncio.sleep(.02)
            return {'lines':lines('症状：无发热'),'engine':'test','model_manifest_sha':'synthetic'}
        with patch.dict(REPORT_TOOLS,{'report_ocr':completed}):
            r=await CustomerServiceAgent(report_config=ReportConfig()).analyze_report(b'x','image/png',deadline=time.monotonic()+.01)
        self.assertEqual(r['status'],'partial');self.assertIsNotNone(r['fields'])

class LegacyVerifierTests(unittest.TestCase):
    def verify(self, source):
        from scripts.verify_report import verify_offline_client
        return verify_offline_client(source)
    def source(self):
        from pathlib import Path
        return (Path(__file__).resolve().parents[1]/'model_client.py').read_text()
    def test_current_variable_default_path_is_observed(self):
        r=self.verify(self.source());self.assertEqual(r['verdict'],'pass');self.assertEqual(len(r['observations']['writes']),2)
        self.assertEqual(r['observations']['writes'][0]['mode'],'a')
    def test_changed_path_is_rejected(self):
        self.assertEqual(self.verify(self.source().replace('model-requests.jsonl','other.jsonl'))['verdict'],'fail')
    def test_overwrite_is_rejected(self):
        self.assertEqual(self.verify(self.source().replace('"a", encoding','"w", encoding'))['verdict'],'fail')
    def test_network_import_is_rejected_without_execution(self):
        self.assertEqual(self.verify(self.source().replace('import os','import os\nimport socket'))['verdict'],'fail')
    def test_missing_source_is_unknown(self):
        self.assertEqual(self.verify('')['verdict'],'unknown')
    def test_non_json_write_is_rejected(self):
        source=self.source().replace('json.dumps({"event": "model_request", "messages": messages},\n                                ensure_ascii=False)', '"invalid"')
        self.assertEqual(self.verify(source)['verdict'],'fail')
    def test_missing_jsonl_newline_is_rejected(self):
        self.assertEqual(self.verify(self.source().replace(' + "\\n"',''))['verdict'],'fail')
    def test_module_initialization_write_is_observed(self):
        source=self.source()+'\nos.makedirs(EVIDENCE_DIR,exist_ok=True)\nwith open(os.path.join(EVIDENCE_DIR,"unobserved.txt"),"w") as f:f.write("side effect")\n'
        self.assertEqual(self.verify(source)['verdict'],'fail')
