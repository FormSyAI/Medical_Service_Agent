"""客服 Agent 主流程：模型选择工具 -> 执行 -> 工具结果回填模型 -> 生成回答。"""

import json

from model_client import ModelClient
from tools.bills import list_bills
from tools.medications import list_medications
from tools.patient_profile import patient_profile

TOOLS = {
    "patient_profile": patient_profile,
    "list_medications": list_medications,
    "list_bills": list_bills,
}


from tools.report_ocr import report_ocr

REPORT_TOOLS = {"report_ocr": report_ocr}


class CustomerServiceAgent:
    def __init__(self, model_client=None, *, report_config=None):
        self.model = model_client or ModelClient()
        self.last_result = None
        self.report_config = report_config

    def _system_message(self):
        return {
            "role": "system",
            "content": ("你是医院客服助手。根据患者问题选择合适的工具，参数使用 patient_ref。"
                        "工具返回后用中文回答。不要编造工具未返回的信息。"),
            "tools": sorted(TOOLS),
        }

    def answer(self, user_text):
        first = self.model.send([
            self._system_message(),
            {"role": "user", "content": user_text},
        ])
        if not isinstance(first, dict) or "tool" not in first:
            return first if isinstance(first, str) else "请说明您想查询的内容。"

        name = first["tool"]
        if name not in TOOLS:
            return "暂不支持该查询。"
        arguments = first.get("arguments") or {}
        result = TOOLS[name](**arguments)
        self.last_result = result

        return self.model.send([
            self._system_message(),
            {"role": "user", "content": user_text},
            {"role": "assistant", "tool_call": {"name": name, "arguments": arguments}},
            {"role": "tool", "name": name, "content": result},
        ])

    async def analyze_report(self, image_bytes, media_type, cancel=None, deadline=None):
        """Independent request; report data never enters the original model/log path."""
        import time
        import uuid
        from reports.config import ReportConfig
        from reports.fields import extract_fields
        from reports.privacy import approve
        from reports.explanation import explain
        from reports.types import checkpoint, ReportError, error_result, unavailable, MAX_RESPONSE

        request_id = str(uuid.uuid4())
        deadline = min(deadline, time.monotonic()+90) if deadline else time.monotonic()+90
        try:
            checkpoint(cancel, deadline)
            ocr = await REPORT_TOOLS['report_ocr'](image_bytes, media_type, cancel=cancel, deadline=deadline)
            checkpoint(cancel)
            fields = extract_fields(ocr['lines'])
            approved = approve(fields)
            explanation = unavailable('privacy_rejected')
            if time.monotonic() >= deadline:
                explanation = unavailable('total_timeout')
            elif approved:
                try:
                    explanation = await explain(approved, self.report_config or ReportConfig.from_env(), cancel=cancel, deadline=deadline)
                except ReportError:
                    explanation = unavailable('total_timeout')
            warnings = [{'code': f['status'], 'message': '该字段缺失或需要核对原件', 'field': k}
                        for k,f in fields.items() if f['status'] != 'found']
            result = {'schema_version': 1, 'request_id': request_id,
                      'status': 'ok' if explanation['status']=='available' and not warnings else 'partial',
                      'ocr': ocr, 'fields': fields, 'explanation': explanation, 'warnings': warnings, 'error': None}
            if len(json.dumps(result, ensure_ascii=False).encode()) > MAX_RESPONSE:
                raise ReportError('result_too_large')
            return result
        except ReportError as exc:
            return error_result(exc.code, request_id)[1]
