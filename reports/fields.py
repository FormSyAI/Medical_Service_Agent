"""Conservative labelled-line extraction. Unknown layouts remain uncertain."""
import re

LABELS = {'visit_time': ('就诊时间','就诊日期','时间','日期'), 'hospital': ('医院',),
          'department': ('科室',), 'doctor': ('主治医生','医生'), 'symptoms': ('症状简述','症状','主诉'),
          'advice': ('医嘱',), 'medications': ('药物清单','药物','用药'), 'follow_up': ('下次随访要求','随访','复诊要求')}
LABEL_RE = re.compile('('+'|'.join(re.escape(x) for v in LABELS.values() for x in v)+r')\s*[:：]')

def medication(raw, ids):
    # Only explicitly separated dose syntax; package strengths are not doses.
    match = re.fullmatch(r'([^\s（）()]+)\s+([0-9]{1,3}(?:\.[0-9]{1,3})?)\s*(mg|g|ml|mL|片|粒|袋)\s+(每日[1-4]次)\s+(口服|外用)\s+([0-9]{1,2}天)',raw)
    keys = ('name','dose','unit','frequency','route','duration')
    result = dict(zip(keys, match.groups() if match else [None]*6))
    return {'raw':raw, **result, 'source_line_ids':ids, 'status':'found',
            'subfield_sources':{k:ids if result[k] is not None else [] for k in keys}}

def extract_fields(lines):
    fields={k:{'name':k,'status':'missing','value':None,'source_line_ids':[], 'candidates':[], 'reason_code':'not_found'} for k in LABELS}
    previous = None
    for line in lines:
        hits=list(LABEL_RE.finditer(line['text']))
        if not hits:
            if previous is not None:
                previous['value'] += '\n' + line['text']
                previous['source_line_ids'].append(line['id'])
                previous['uncertain'] = True
            continue
        previous = None
        for i,hit in enumerate(hits):
            key=next(k for k,v in LABELS.items() if hit[1] in v)
            raw=line['text'][hit.end():hits[i+1].start() if i+1<len(hits) else None].strip()
            if not raw: continue
            fields[key]['candidates'].append({'value':raw,'source_line_ids':[line['id']],
                'uncertain':line['confidence']<.85 or len(hits)>1})
            if key in ('symptoms','advice','medications','follow_up'):
                previous = fields[key]['candidates'][-1]
    for key,f in fields.items():
        cs=f['candidates']
        if not cs: continue
        ids=[i for c in cs for i in c['source_line_ids']]
        conflict=key!='medications' and len({c['value'] for c in cs})>1
        uncertain=conflict or any(c['uncertain'] for c in cs)
        f.update(status='uncertain' if uncertain else 'found', source_line_ids=ids,
                 reason_code='ambiguous_or_low_confidence' if uncertain else None,
                 value=None if uncertain else ([medication(c['value'],c['source_line_ids']) for c in cs] if key=='medications' else cs[0]['value']))
    return fields
