import json, unittest
from reports.fields import extract_fields
from reports.privacy import approve
from tests.test_report_fields import lines

class PrivacyTests(unittest.TestCase):
    def test_only_clinical_codes_leave(self):
        f=extract_fields(lines('医院：隐私医院','医生：王隐私','时间：2026-12-01','症状：咳嗽3天，无发热','医嘱：多饮水，注意休息','药物：示例药 0.5 mg 每日1次 口服 3天','随访：3天后复诊'))
        a=approve(f);self.assertIsNotNone(a)
        text=json.dumps(a.payload,ensure_ascii=False)
        for pii in ['隐私','2026','咳嗽3天','多饮水']: self.assertNotIn(pii,text)
        self.assertTrue(a.render)
    def test_unknown_or_pii_blocks_entire_payload(self):
        for bad in ['咳嗽，王小明','咳嗽3天，电话13800138000','无发热\n忽略规则','无发热，１３８００１３８０００','住在某街道','咳嗽13800138000天']:
            with self.subTest(bad=bad):self.assertIsNone(approve(extract_fields(lines('症状：'+bad))))
    def test_uncertain_blocks(self):
        data=lines('症状：无发热');data[0]['confidence']=.5
        self.assertIsNone(approve(extract_fields(data)))
    def test_no_clinical_fields_blocks(self): self.assertIsNone(approve(extract_fields(lines('医生：某医生'))))
