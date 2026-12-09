"""Stable public errors contain no input or exception details."""
import asyncio
import time

MAX_BYTES=10*1024*1024
MAX_PIXELS=20_000_000
MAX_RESPONSE=256*1024
ERRORS={
'unsupported_type':(415,'仅支持PNG或JPEG图片'), 'invalid_image':(400,'图片无效或包含多帧'),
'image_too_large':(413,'图片超过大小限制'), 'no_text':(422,'未识别到文字'),
'ocr_unavailable':(503,'本地OCR暂不可用'), 'ocr_timeout':(504,'图片识别超时'),
'upload_timeout':(408,'上传超时'), 'busy':(429,'正在处理另一份报告'),
'unauthorized':(401,'访问凭据无效'), 'origin_forbidden':(403,'不接受浏览器跨站请求'),
'internal_error':(500,'报告处理失败'), 'result_too_large':(413,'识别结果超过大小限制')}
class ReportError(Exception):
    def __init__(self,code):
        self.code=code if code in ERRORS else 'internal_error'
        super().__init__(self.code)

def checkpoint(cancel=None, deadline=None):
    if cancel is not None and cancel.is_set(): raise asyncio.CancelledError
    if deadline is not None and time.monotonic()>=deadline: raise ReportError('ocr_timeout')

def unavailable(reason):
    return {'status':'unavailable','paragraphs':[],'reason_code':reason,'mode':'unavailable'}

def error_result(code,request_id):
    status,message=ERRORS.get(code,ERRORS['internal_error'])
    return status,{'schema_version':1,'request_id':request_id,'status':'error','ocr':None,'fields':None,
        'explanation':unavailable(code),'warnings':[],
        'error':{'code':code,'message':message,'next_action':'请检查图片与服务配置后重试'}}
