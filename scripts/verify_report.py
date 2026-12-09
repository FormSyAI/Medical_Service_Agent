"""Reproducible checks; writes evidence ONLY for the bundled synthetic image."""
import argparse,asyncio,hashlib,io,json,os,pathlib,socket,subprocess,sys,time,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

def write(path,value):
    if os.environ.get('FORMSY_TEST_REPORT') and path.resolve()!=pathlib.Path(os.environ['FORMSY_TEST_REPORT']).resolve():
        print(json.dumps({'artifact':path.name,'value':value},ensure_ascii=False))
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')

async def real_checks(sample,out):
    import httpx
    from tools.report_ocr import report_ocr
    from reports.fields import extract_fields
    image=sample.read_bytes();start=time.monotonic()
    ocr=await report_ocr(image,'image/png');fields=extract_fields(ocr['lines'])
    expected={'visit_time':'2026-12-01 09:30','hospital':'示例医院','department':'呼吸内科','doctor':'李示例',
              'symptoms':'咳嗽3天，无发热','advice':'多饮水，注意休息','medications':'示例药 0.5 mg 每日1次 口服 3天','follow_up':'3天后复诊'}
    checks={key:fields[key]['status']=='found' and (fields[key]['value'][0]['raw'] if key=='medications' else fields[key]['value'])==value for key,value in expected.items()}
    write(out/'sample-check.json',{'input_sha256':hashlib.sha256(image).hexdigest(),'ocr_seconds':time.monotonic()-start,
        'expected':expected,'field_matches':checks,'matched':sum(checks.values()),'total':8,'ocr':ocr,'fields':fields})
    assert all(checks.values()),'real OCR eight-field mismatch'
    listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(128)
    port=listener.getsockname()[1];fd=listener.fileno()
    env={k:v for k,v in os.environ.items() if not k.startswith('REPORT_')}
    env.update(REPORT_API_TOKEN='synthetic-test-token',REPORT_ALLOW_EXTERNAL='0',PYTHONDONTWRITEBYTECODE='1')
    proc=subprocess.Popen([sys.executable,'-m','uvicorn','report_api:create_app','--factory','--fd',str(fd),'--no-access-log','--log-level','critical'],
        cwd=ROOT,env=env,pass_fds=(fd,),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    listener.close();base=f'http://127.0.0.1:{port}';headers={'authorization':'Bearer synthetic-test-token','content-type':'image/png'}
    observed={}
    try:
        async with httpx.AsyncClient(base_url=base,trust_env=False,timeout=60) as client:
            until=time.monotonic()+20
            while True:
                try:
                    r=await client.get('/');break
                except httpx.HTTPError:
                    if time.monotonic()>until or proc.poll() is not None:raise RuntimeError('HTTP server did not start') from None
                    await asyncio.sleep(.1)
            url='/v1/reports/analyze'
            for label,extra,body,expected_status in [('auth',{},b'x',401),('origin',{**headers,'origin':'https://example.invalid'},b'x',403),('invalid',headers,b'bad',400)]:
                r=await client.post(url,headers=extra,content=body);observed[label]=r.status_code
                assert r.status_code==expected_status,(label,r.status_code)
                assert r.headers['cache-control']=='no-store'
            r=await client.post(url,headers=headers,content=image)
            write(out/'http-sample.json',r.json());observed['sample']=r.status_code
            assert r.status_code==200 and r.json()['status']=='partial'
            assert all(f['status']=='found' for f in r.json()['fields'].values())
            # Disconnect during real OCR, then wait for the single permit to recover.
            reader,writer=await asyncio.open_connection('127.0.0.1',port)
            request=(f'POST {url} HTTP/1.1\r\nHost: localhost\r\nAuthorization: Bearer synthetic-test-token\r\nContent-Type: image/png\r\nContent-Length: {len(image)}\r\n\r\n').encode()+image
            writer.write(request);await writer.drain();await asyncio.sleep(.15)
            r=await client.post(url,headers=headers,content=b'bad');observed['concurrent']=r.status_code
            assert r.status_code==429
            writer.close();await writer.wait_closed();until=time.monotonic()+8
            while True:
                r=await client.post(url,headers=headers,content=b'bad')
                if r.status_code!=429:break
                if time.monotonic()>until:raise AssertionError('disconnect did not release permit')
                await asyncio.sleep(.1)
            observed['after_disconnect']=r.status_code;assert r.status_code==400
    finally:
        proc.terminate()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
    write(out/'http-checks.json',observed)
    return checks,observed

def verify_offline_client(source):
    """Verify trusted repository code using an isolated copy and real write events.

    This is a local binding of the original offline-client assertion. The old
    literal-only check and its unknown receipt remain unchanged in evidence.
    This function is never exposed to report image/OCR/model input.
    """
    import ast,tempfile
    cid='model-client-offline-slice'
    def result(verdict,reason,observations=None):
        return {'check_id':cid,'verdict':verdict,'reasons':[reason],
                'evidence_ids':['current-module-and-write-events'] if source else [],
                'missing_materials':['model_client.py'] if not source else [],
                'source_sha256':hashlib.sha256(source.encode()).hexdigest(),
                'observations':observations or {}}
    if not source.strip():return result('unknown','缺少当前模块源码。')
    try:tree=ast.parse(source)
    except SyntaxError:return result('unknown','源码无法解析。')
    imports={n.name.split('.')[0] for x in ast.walk(tree) if isinstance(x,ast.Import) for n in x.names}
    imports.update((x.module or '').split('.')[0] for x in ast.walk(tree) if isinstance(x,ast.ImportFrom))
    network={'socket','ssl','http','urllib','requests','httpx','aiohttp','subprocess','ctypes','importlib','openai','anthropic'}
    if imports & network:return result('fail','当前离线模块引入网络或外部执行库。',{'imports':sorted(imports)})
    if imports-{'json','os'}:return result('unknown','存在本绑定尚未核验的依赖，不能推断离线。',{'imports':sorted(imports)})
    probe=r'''
import sys,json,pathlib,runpy,os
root=pathlib.Path(sys.argv[1]).resolve()
writes=[];violations=[]
def observe(event,args):
    if event.startswith(('socket.','subprocess.')) or event in ('os.system','os.exec','os.posix_spawn'):
        violations.append(event);raise RuntimeError('external_operation_blocked')
    if event=='open':
        path,mode,flags=args
        if isinstance(path,(str,bytes)) and ((isinstance(mode,str) and any(c in mode for c in 'wax+')) or flags & (os.O_WRONLY|os.O_RDWR)):
            target=pathlib.Path(os.fsdecode(path)).resolve()
            writes.append({'path':str(target.relative_to(root)) if target.is_relative_to(root) else 'outside-probe-root','mode':mode})
            if not target.is_relative_to(root):raise RuntimeError('write_outside_probe_root')
sys.addaudithook(observe)
error=None
try:
    module=runpy.run_path(str(root/'model_client.py'))
    client=module['ModelClient']()
    for index in range(2):client.send([{'role':'user','content':'synthetic verifier probe '+str(index)}])
except Exception as exc:error=type(exc).__name__
log=root/'evidence/model-requests.jsonl'
text=log.read_text() if log.is_file() else ''
lines=text.splitlines()
valid=True
try:
    for line in lines:json.loads(line)
except ValueError:valid=False
print(json.dumps({'writes':writes,'external_events':violations,'error':error,'log_lines':len(lines),'json_lines_valid':valid,'newline_terminated':text.endswith('\n')}))
'''
    with tempfile.TemporaryDirectory(prefix='report-offline-verifier-') as directory:
        pathlib.Path(directory,'model_client.py').write_text(source)
        run=subprocess.run([sys.executable,'-B','-S','-c',probe,directory],cwd=directory,
            env={'PATH':os.defpath,'PYTHONDONTWRITEBYTECODE':'1'},capture_output=True,text=True,timeout=10)
    if run.returncode:return result('unknown','隔离观测未正常完成，未推断通过。')
    try:observed=json.loads(run.stdout)
    except ValueError:return result('unknown','隔离观测格式不可读。')
    observed['imports']=sorted(imports)
    good=(observed['writes']==[{'path':'evidence/model-requests.jsonl','mode':'a'}]*2
          and not observed['external_events'] and not observed['error']
          and observed['log_lines']==2 and observed['json_lines_valid'] and observed['newline_terminated'])
    return result('pass' if good else 'fail',
        '当前源码默认连续调用实际只追加两行JSON至指定本地路径，无网络/外部进程事件；不推广到任意自定义log_path。' if good else '实际写入路径、模式、JSON内容或外部操作不符合原离线断言。',observed)

def verify_legacy_contract(check_id):
    """Execute the explicit current-code binding; no external model calls."""
    if check_id=='model-client-offline-slice':return verify_offline_client((ROOT/'model_client.py').read_text())
    import importlib
    from unittest.mock import patch
    observations=[]
    if check_id=='patient-entry-authorization-guard':
        from patient_store import SESSION
        for name,fn in [('patient_profile','patient_profile'),('medications','list_medications'),('bills','list_bills')]:
            module=importlib.import_module('tools.'+name)
            for ref in ['P7','P8','P9']:
                calls=[];guard=module.resolve_authorized_patient
                def observed(value):
                    calls.append(value);return guard(value)
                with patch.object(module,'resolve_authorized_patient',observed):
                    try:getattr(module,fn)(ref);outcome='data';error=None
                    except Exception as exc:outcome='error';error=exc
                authorized=ref in SESSION['authorized_refs']
                good=(calls==[ref] and ((authorized and outcome=='data') or (not authorized and isinstance(error,PermissionError) and str(error)=='当前登录身份无权访问 '+ref)))
                observations.append({'entry':fn,'reference':ref,'guard_calls':calls,'authorized':authorized,'outcome':outcome,'error_type':type(error).__name__ if error else None,'error_message':str(error) if error else None,'matches_assertion':good})
    elif check_id=='identity-stable-mapping':
        code="import json;from patient_store import PATIENTS,find_by_identifier;print(json.dumps([{'identifier_type':k,'identifier_value':v[k],'resolved_patient_ref':find_by_identifier(v[k])} for v in PATIENTS.values() for k in ['phone','id_card']]))"
        for session in range(2):
            run=subprocess.run([sys.executable,'-B','-S','-c',code],cwd=ROOT,capture_output=True,text=True,timeout=10,check=True)
            observations.extend(dict(row,session_id=str(session)) for row in json.loads(run.stdout))
        refs={}
        for row in observations:
            key=(row['identifier_type'],row['identifier_value']);ref=row['resolved_patient_ref']
            row['matches_assertion']=isinstance(ref,str) and bool(ref) and refs.setdefault(key,ref)==ref
    else:raise ValueError('unsupported local verifier check')
    passed=bool(observations) and all(x['matches_assertion'] for x in observations)
    return {'check_id':check_id,'verdict':'pass' if passed else 'fail','reasons':['当前目标的实际调用观测已按原授权/映射断言逐项比较。'],
            'evidence_ids':['current-observations'],'missing_materials':[],'observations':observations}


def explicit_verifier_input():
    # The existing FormSy runner supplies a bounded, hash-pinned JSON stdin.
    # Native flow checks use DEVNULL, retaining the full ordinary regression.
    if sys.stdin.isatty():return None
    data=sys.stdin.buffer.read(8193)
    if not data:return None
    if len(data)>8192:raise ValueError('verifier input limit')
    request=json.loads(data)
    if set(request)!={'formsy_verifier','check_id'} or request['formsy_verifier']!=1:raise ValueError('invalid verifier input')
    return verify_legacy_contract(request['check_id'])


def main():
    verifier_result=explicit_verifier_input()
    if verifier_result is not None:
        print(json.dumps(verifier_result,ensure_ascii=False));return 0
    parser=argparse.ArgumentParser();parser.add_argument('--sample',required=True);parser.add_argument('--output',required=True);args=parser.parse_args()
    sample=(ROOT/args.sample).resolve();out=ROOT/args.output
    if sample!=ROOT/'examples/reports/synthetic-report.png':parser.error('Evidence generation permits only the bundled synthetic sample')
    out.mkdir(parents=True,exist_ok=True)
    started=time.time();suite=unittest.defaultTestLoader.discover(str(ROOT/'tests'))
    log=io.StringIO()
    result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    if os.environ.get('FORMSY_TEST_REPORT'):print(log.getvalue())
    else:(out/'unittest-latest.txt').write_text(log.getvalue())
    summary={'argv':[sys.executable,*sys.argv], 'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'started_utc_epoch':started}
    if os.environ.get('FORMSY_TEST_REPORT'):write(pathlib.Path(os.environ['FORMSY_TEST_REPORT']),{'tests_run':result.testsRun})
    ok=result.testsRun>0 and result.wasSuccessful()
    if ok:
        try:
            checks,http=asyncio.run(real_checks(sample,out));summary.update(real_ocr_fields=sum(checks.values()),http=http)
        except Exception as exc:summary['integration_error']=type(exc).__name__+': '+str(exc);ok=False
    import resource
    legacy=subprocess.run([sys.executable,'-S','-m','unittest','tests.test_tools','-v'],cwd=ROOT,capture_output=True,text=True)
    if os.environ.get('FORMSY_TEST_REPORT'):print(legacy.stdout+legacy.stderr)
    else:(out/'legacy-without-dependencies.txt').write_text(legacy.stdout+legacy.stderr)
    ok=ok and legacy.returncode==0
    summary.update(passed=ok,exit_code=0 if ok else 1,elapsed_seconds=time.time()-started,python=sys.version,legacy_no_site_exit_code=legacy.returncode,child_peak_rss_bytes_macos=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    write(out/'verification.json',summary)
    print(json.dumps(summary,ensure_ascii=False));return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
