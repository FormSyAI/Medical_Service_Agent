"""Closed clinical grammar. Unknown text rejects the whole outbound request."""
import json,re
from dataclasses import dataclass

@dataclass(frozen=True)
class ApprovedPayload:
    payload: dict
    render: dict  # Local-only raw slots and OCR sources. Never serialized outbound.

SYMPTOMS={'咳嗽':'cough','发热':'fever','咽痛':'sore_throat','头痛':'headache','乏力':'fatigue','流涕':'runny_nose'}
ADVICE={'多饮水':'drink_water','注意休息':'rest','清淡饮食':'light_diet','遵医嘱用药':'follow_prescription'}
MEDS={'示例药':'synthetic_medication','氯雷他定片':'loratadine','盐酸氨溴索片':'ambroxol','对乙酰氨基酚片':'paracetamol'}


def approve(fields):
    items=[];render={}
    def add(template,raw,ids,code,slots=None,negation='absent'):
        sid='s'+str(len(items))
        items.append({'source_id':sid,'clinical_code':code,'negation':negation,
                      'bounded_slots':slots or {},'allowed_template_ids':[template]})
        render[sid]={'template_id':template,'raw':raw,'source_line_ids':list(ids)}
    for name in ('symptoms','advice','medications','follow_up'):
        f=fields[name]
        if f['status']=='missing': continue
        if f['status']!='found' or not f['source_line_ids']:return None
        values=[m['raw'] for m in f['value']] if name=='medications' else [f['value']]
        for raw in values:
            if not isinstance(raw,str) or '\n' in raw or len(raw)>300:return None
            if name in ('symptoms','advice'):
                pieces=re.split('[，,；;。]',raw)
                if pieces and not pieces[-1]:pieces.pop()
                for piece in pieces:
                    if name=='symptoms':
                        m=re.fullmatch(r'(无|否认)?(咳嗽|发热|咽痛|头痛|乏力|流涕)([1-9][0-9]?天)?',piece)
                        if not m:return None
                        add('symptom',piece,f['source_line_ids'],SYMPTOMS[m[2]],{'duration':m[3]} if m[3] else {},'present' if m[1] else 'absent')
                    else:
                        if piece not in ADVICE:return None
                        add('advice',piece,f['source_line_ids'],ADVICE[piece])
            elif name=='follow_up':
                m=re.fullmatch(r'([1-9][0-9]?)(天|周)后(复诊|随访)',raw)
                if not m:return None
                add('follow_up',raw,f['source_line_ids'],'return_visit',{'interval':m[1],'unit':'day' if m[2]=='天' else 'week'})
            else:
                m=re.fullmatch(r'(示例药|氯雷他定片|盐酸氨溴索片|对乙酰氨基酚片)\s+([0-9]{1,3}(?:\.[0-9]{1,3})?)\s*(mg|g|ml|mL|片|粒|袋)\s+每日([1-4])次\s+(口服|外用)\s+([1-9][0-9]?)天',raw)
                if not m:return None
                add('medication',raw,f['source_line_ids'],MEDS[m[1]],{'dose':m[2],'unit':m[3],'frequency':m[4],'route':'oral' if m[5]=='口服' else 'topical','days':m[6]})
    payload={'schema_version':1,'policy_version':'closed-clinical-v1','items':items}
    if not items or len(json.dumps(payload,ensure_ascii=False))>4000:return None
    return ApprovedPayload(payload,render)
