"""Explicit preparation only. Runtime never downloads model assets."""
import argparse, hashlib, importlib.metadata, json, pathlib, shutil
ROOT=pathlib.Path(__file__).resolve().parents[1]
DEST=ROOT/'models/report-ocr'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:
        import sys
        sys.path.insert(0,str(ROOT))
        from reports.ocr_worker import model_config
        model_config();print('model hashes verified');return
    dist=importlib.metadata.distribution('rapidocr')
    package=pathlib.Path(dist.locate_file('rapidocr'))
    names={'Det':'PP-OCRv6_det_small.onnx','Cls':'ch_ppocr_mobile_v2.0_cls_mobile.onnx','Rec':'PP-OCRv6_rec_small.onnx'}
    DEST.mkdir(parents=True,exist_ok=True);assets={}
    for role,name in names.items():
        source=package/'models'/name
        shutil.copyfile(source,DEST/name)
        assets[role]={'file':name,'sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
    for entry in dist.files:
        if str(entry).endswith(('licenses/LICENSE','licenses/MODEL_LICENSES.md')):
            shutil.copyfile(dist.locate_file(entry),DEST/pathlib.Path(str(entry)).name)
    value={'schema_version':1,'engine':'rapidocr','version':dist.version,'source':'https://pypi.org/project/rapidocr/',
           'license':'Apache-2.0; see MODEL_LICENSES.md','dictionary':'embedded ONNX character metadata; covered by Rec hash','assets':assets}
    (DEST/'manifest.json').write_text(json.dumps(value,indent=2)+'\n')
    print('prepared',dist.version)
if __name__=='__main__': main()
