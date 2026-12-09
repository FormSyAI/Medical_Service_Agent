import asyncio, io, unittest
from PIL import Image
from tools.report_ocr import report_ocr
from reports.types import ReportError

class OCRTests(unittest.IsolatedAsyncioTestCase):
    async def test_bad_type(self):
        with self.assertRaises(ReportError) as c: await report_ocr(b'bad','text/plain')
        self.assertEqual(c.exception.code,'unsupported_type')
    async def test_corrupt(self):
        with self.assertRaises(ReportError) as c: await report_ocr(b'bad','image/png')
        self.assertEqual(c.exception.code,'invalid_image')
    async def test_size(self):
        with self.assertRaises(ReportError) as c: await report_ocr(b'x'*(10*1024*1024+1),'image/png')
        self.assertEqual(c.exception.code,'image_too_large')
    async def test_actual_format_mismatch(self):
        b=io.BytesIO();Image.new('RGB',(100,100),'white').save(b,format='JPEG')
        with self.assertRaises(ReportError) as c: await report_ocr(b.getvalue(),'image/png')
        self.assertEqual(c.exception.code,'unsupported_type')
    async def test_cancel_before_spawn(self):
        cancel=asyncio.Event();cancel.set()
        with self.assertRaises(asyncio.CancelledError): await report_ocr(b'abc','image/png',cancel=cancel)
    async def test_blank_real_ocr(self):
        b=io.BytesIO();Image.new('RGB',(300,200),'white').save(b,format='PNG')
        with self.assertRaises(ReportError) as c: await report_ocr(b.getvalue(),'image/png')
        self.assertEqual(c.exception.code,'no_text')
    async def test_pixel_limit(self):
        b=io.BytesIO();Image.new('1',(5000,4001)).save(b,format='PNG')
        with self.assertRaises(ReportError) as c:await report_ocr(b.getvalue(),'image/png')
        self.assertEqual(c.exception.code,'image_too_large')
    async def test_multiframe(self):
        b=io.BytesIO();im=Image.new('RGB',(50,50));im.save(b,format='PNG',save_all=True,append_images=[Image.new('RGB',(50,50),'white')])
        with self.assertRaises(ReportError) as c:await report_ocr(b.getvalue(),'image/png')
        self.assertEqual(c.exception.code,'invalid_image')
    async def test_hanging_process_timeout_and_recovery(self):
        import sys,time
        from unittest.mock import patch
        actual=asyncio.create_subprocess_exec;processes=[]
        async def hanging(*args,**kw):
            proc=await actual(sys.executable,'-c','import time;time.sleep(60)',**kw);processes.append(proc);return proc
        with patch('tools.report_ocr.asyncio.create_subprocess_exec',hanging):
            with self.assertRaises(ReportError) as c:await report_ocr(b'abc','image/png',deadline=time.monotonic()+.2)
        self.assertEqual(c.exception.code,'ocr_timeout');self.assertIsNotNone(processes[0].returncode)
        with self.assertRaises(ReportError) as c:await report_ocr(b'abc','image/png')
        self.assertEqual(c.exception.code,'invalid_image')
    async def test_cancel_running_process(self):
        import sys
        from unittest.mock import patch
        actual=asyncio.create_subprocess_exec;processes=[];started=asyncio.Event();cancel=asyncio.Event()
        async def hanging(*args,**kw):
            proc=await actual(sys.executable,'-c','import time;time.sleep(60)',**kw);processes.append(proc);started.set();return proc
        with patch('tools.report_ocr.asyncio.create_subprocess_exec',hanging):
            task=asyncio.create_task(report_ocr(b'abc','image/png',cancel=cancel));await started.wait();cancel.set()
            with self.assertRaises(asyncio.CancelledError):await task
        self.assertIsNotNone(processes[0].returncode)
    async def test_child_credentials_absent(self):
        import os,sys,json
        from unittest.mock import patch
        actual=asyncio.create_subprocess_exec
        async def probe(*args,**kw):
            script='import os,json;print(json.dumps({"result":{"secret_present":any(k in os.environ for k in ["REPORT_MODEL_API_KEY","REPORT_API_TOKEN","OPENAI_API_KEY"])}}))'
            return await actual(sys.executable,'-c',script,**kw)
        with patch.dict(os.environ,{'REPORT_MODEL_API_KEY':'fake','REPORT_API_TOKEN':'fake','OPENAI_API_KEY':'fake'}),patch('tools.report_ocr.asyncio.create_subprocess_exec',probe):
            self.assertFalse((await report_ocr(b'abc','image/png'))['secret_present'])
    async def test_model_integrity_rejects_tampering(self):
        import tempfile,pathlib,json,hashlib
        from unittest.mock import patch
        from reports.ocr_worker import model_config
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d);base=root/'models/report-ocr';base.mkdir(parents=True)
            assets={}
            for role in ('Det','Cls','Rec'):
                p=base/(role+'.onnx');p.write_bytes(b'test-model');assets[role]={'file':p.name,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
            (base/'manifest.json').write_text(json.dumps({'assets':assets}))
            with patch('reports.ocr_worker.ROOT',root):
                model_config();(base/'Rec.onnx').write_bytes(b'tampered')
                with self.assertRaises(ReportError):model_config()
