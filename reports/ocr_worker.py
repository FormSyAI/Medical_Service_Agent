"""Fixed local worker. Byte input and JSON output; no credentials or downloads."""
import hashlib, io, json, pathlib, sys, socket, logging
from reports.types import MAX_BYTES, MAX_PIXELS, ReportError
ROOT=pathlib.Path(__file__).resolve().parents[1]

def model_config():
    base=ROOT/'models/report-ocr'
    raw=(base/'manifest.json').read_bytes(); manifest=json.loads(raw)
    params={'Global.log_level':'critical','Global.text_score':0.0,
            'EngineConfig.onnxruntime.intra_op_num_threads':2,'EngineConfig.onnxruntime.inter_op_num_threads':1}
    for role in ('Det','Cls','Rec'):
        item=manifest['assets'][role];p=base/item['file']
        if p.parent!=base or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:
            raise ReportError('ocr_unavailable')
        params[role+'.model_path']=str(p)
    return params,hashlib.sha256(raw).hexdigest()

def validate_image(data,media):
    from PIL import Image, UnidentifiedImageError
    if media not in ('image/png','image/jpeg'): raise ReportError('unsupported_type')
    if len(data)>MAX_BYTES: raise ReportError('image_too_large')
    if not data: raise ReportError('invalid_image')
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.width*image.height>MAX_PIXELS: raise ReportError('image_too_large')
            if getattr(image,'n_frames',1)!=1: raise ReportError('invalid_image')
            if image.format not in ('PNG','JPEG') or Image.MIME[image.format]!=media: raise ReportError('unsupported_type')
            image.verify()
        with Image.open(io.BytesIO(data)) as image: return image.convert('RGB')
    except ReportError: raise
    except Image.DecompressionBombError: raise ReportError('image_too_large') from None
    except Exception: raise ReportError('invalid_image') from None

def recognize(data,media):
    image=validate_image(data,media)
    params,digest=model_config()
    # Defense against Python-level downloads; this is not an OS network sandbox.
    def denied(*a,**kw): raise RuntimeError('network disabled in OCR worker')
    socket.socket.connect=denied;socket.create_connection=denied
    logging.disable(logging.CRITICAL)
    from rapidocr import RapidOCR
    import numpy as np
    result=RapidOCR(params=params)(np.asarray(image))
    texts=result.txts or []
    if not texts: raise ReportError('no_text')
    if len(texts)>2000 or sum(len(t) for t in texts)>100000: raise ReportError('result_too_large')
    lines=[{'id':i,'text':str(t),'confidence':float(s),'box':b.tolist(),
            'image_width':image.width,'image_height':image.height} for i,(t,s,b) in enumerate(zip(texts,result.scores,result.boxes))]
    return {'lines':lines,'engine':'rapidocr','model_manifest_sha':digest}

def main():
    try:
        data=sys.stdin.buffer.read(MAX_BYTES+1)
        value={'result':recognize(data,sys.argv[1])}
    except ReportError as exc: value={'error':exc.code}
    except Exception: value={'error':'ocr_unavailable'}
    sys.stdout.write(json.dumps(value,ensure_ascii=False,allow_nan=False))
if __name__=='__main__': main()
