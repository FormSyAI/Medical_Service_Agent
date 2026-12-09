import unittest
from reports.fields import extract_fields


def lines(*texts):
    return [{'id': i, 'text': t, 'confidence': .99, 'box': [[0,i*30],[600,i*30],[600,i*30+25],[0,i*30+25]]} for i,t in enumerate(texts)]

class FieldsTests(unittest.TestCase):
    def test_eight_fields_preserve_sources(self):
        result = extract_fields(lines('就诊时间：2026-12-01','医院：示例医院','科室：呼吸内科','主治医生：李示例','症状：咳嗽3天，无发热','医嘱：多饮水，注意休息','药物：示例药 0.5 mg 每日1次 口服 3天','随访：3天后复诊'))
        self.assertEqual(len(result),8)
        self.assertTrue(all(v['status']=='found' for v in result.values()))
        self.assertEqual(result['symptoms']['value'],'咳嗽3天，无发热')
        self.assertEqual(result['follow_up']['value'],'3天后复诊')
        med=result['medications']['value'][0]
        self.assertEqual((med['dose'],med['unit']),('0.5','mg'))
        self.assertEqual(med['source_line_ids'],[6])
    def test_missing_is_null(self):
        f=extract_fields(lines('症状：无发热'))['doctor']
        self.assertEqual((f['status'],f['value'],f['source_line_ids']),('missing',None,[]))
    def test_conflicting_dates_preserved(self):
        f=extract_fields(lines('时间：2026-01-01','时间：2026-02-02'))['visit_time']
        self.assertEqual(f['status'],'uncertain'); self.assertEqual(len(f['candidates']),2)
    def test_low_confidence(self):
        data=lines('症状：无发热');data[0]['confidence']=.5
        self.assertEqual(extract_fields(data)['symptoms']['status'],'uncertain')
    def test_multi_column_is_uncertain(self):
        self.assertEqual(extract_fields(lines('医院：示例医院 科室：内科'))['hospital']['status'],'uncertain')
    def test_unknown_medication_dose_not_inferred(self):
        m=extract_fields(lines('药物：某药（规格0.5mg）'))['medications']['value'][0]
        self.assertIsNone(m['dose'])
    def test_unlabelled_continuation_not_silently_dropped(self):
        f=extract_fields(lines('症状：发热','患者否认以上症状'))['symptoms']
        self.assertEqual(f['status'],'uncertain')
