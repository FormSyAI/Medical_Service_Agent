# 数据契约 v1

本方案0.1的数据附件；请求内存所有，无持久表和迁移。所有结构禁止额外可执行字段，文本仅作为数据。
DATA-01 ReportInput：bytes非空≤10MiB、media_type枚举image/png|image/jpeg、request_id服务端随机UUID、cancel标志。API为所有者；不含patient_ref、路径或URL。图像解码≤20MP、单帧，子进程只读，结束释放。
DATA-02 OCRLine：id整数从0递增、text非空字符串、confidence有限浮点[0,1]、box四点坐标、image_width/height；最多2000行和100000字符。id在一次请求内唯一。OCR worker唯一写入；可疑行不丢弃，字段关联据原始行号。
DATA-03 ReportField：name属于visit_time/hospital/department/doctor/symptoms/advice/medications/follow_up，status found|missing|uncertain，value字符串或药物数组|null，source_line_ids整数数组，candidates数组、reason_code。非空值必须来源存在；missing的value为null、来源为空；uncertain保留候选，不进入模型。
Medication：raw原文字串、name/dose/unit/frequency/route/duration均string|null、source_line_ids、status。数值字符串保留小数与单位原写法，不float转换；不能从规格推服用剂量。每项子字段保留来源，无法分清药品行关系则uncertain。
DATA-04 ApprovedPayload：schema_version=1、匿名source_id、clinical_code、negation枚举、bounded_slots（原文数字字符串与允许单位/相对时间）、allowed_template_ids、policy_version。PRIVACY唯一写入，只有全量语法校验成功才创建；原始PII和自由残余词不进入。序列化长度≤4000字符。
DATA-05 ModelSelection：items[{source_id,template_id}]，恰好覆盖所需来源，不重复，不增加字段；schema严格拒绝额外属性。EXPLAIN校验后绑定本地槽，不从模型读取剂量或临床结论。Explanation：available|unavailable、paragraphs[{text,source_line_ids}]、reason_code、mode=model_selected_templates|unavailable。
DATA-06 ProcessingResult：schema_version=1、request_id、status ok|partial|error、ocr{lines,engine,model_manifest_sha}|null、fields固定八键|null、explanation、warnings[{code,message,field|null}]、error{code,message,next_action}|null。200结果也可能partial；ok要求有效解释且字段无uncertain，缺失字段明确warnings。OCR成功的缺字段可partial，不能捏造补全。
状态received→validated→ocr_ready→fields_ready→explanation_ready→ok；任一OCR前/中失败error；字段可用但解释失败/字段不确定partial。字段/解释只写当前请求，不写Agent.last_result或患者数据库。
原始字节、行、字段、准入片段、解释均在结束/失败/取消清理；外发后无法保证提供商删除。调用者保存的HTTP响应不由服务回收。模型manifest、配置别名和合成证据独立于患者数据，无自动备份患者内容。
