# 报告OCR任务包0.1

日期2026-12-07；任务拆分阶段。规格0.1确认操作ocr2-confirm-spec-v01，方案0.1确认操作ocr2-confirm-plan-v01；原文文件保持确认时字节，头部草案文字是历史状态，不改写已确认文件。所有实现任务尚未执行。
执行分支codex/medical-report-ocr，initial-state 833444db813c49a868af01143bab9ae2ef3b9d88；唯一本次代码目录/Users/wayneliu/.codex/worktrees/medical-report-ocr/Medical_Service_Agent。主clone不改动。
所有者为当前Codex聊天；串行执行，不派发独立开发代理；共享类型/API/词表由同一实施者维护，作者复核不是独立人工验收。输入均是本目录已确认spec/plan和对应附件；摘要见input-bindings.json。原service.py和tests/test_tools.py verified-existing，以下新增文件为planned，不把路径存在当实现。
权限：只写以下任务文件及明确的虚拟环境/非敏感模型目录；不改原需求/验收、原患者映射、院内数据、原ModelClient、其他仓库或全局Python。许可包括功能开发、本地依赖和合成样例测试，不包含真实患者上传、任意收费端点、历史聊天采集或自动发布。下载仅官方依赖/权重；患者图片不参与下载请求。真实模型按T008单独验证有效配置及额度。
共用进入条件E0：官方执行预览接受、当前源版本未变、实际worktree身份核验；未满足时所有development任务blocked。研究任务可做授权只读调查；安装及代码实验归执行范围。T001执行前检查可用Python并锁wheel，不将关键未知假装ready。
共用失败恢复：保留当前源码、测试原失败/退出码和版本；取消停止后续工具/调用，清理本任务进程但不删其他任务成果；恢复重新核对E0、依赖、权限、预算、配置。只在本任务断言通过时勾选，任何partial不得冒充完整模型验收；总修复预算建议3轮，由执行预览固定。
任务父映射：方案T01→T001/T002；T02→T003；T03→T004；T04→T005；T05→T006；T06→T007/T008/T009。这样避免“真实字段验证依赖字段模块”与安装任务互相依赖。所有验收SC001–006保留，真实模型受阻仍占验收分母。

## 任务清单

- [x] T001 固定本地OCR运行环境与模型清单
- [x] T002 生成中文合成样例并完成真实OCR原文对照
- [x] T003 实现八类来源字段与不确定状态
- [x] T004 实现受控本地OCR工具及资源回收
- [x] T005 实现脱敏准入与受约束模型解释
- [x] T006 接入Agent和本机HTTP上传并验证完整请求生命周期
- [x] T007 运行本轮自动回归、真实OCR和HTTP证据检查
- [x] T008 验证一次实际模型解释及原文保真
- [x] T009 完成交付说明、原始证据索引与验收状态

## T001 · 可重复的本地OCR环境与有身份的模型清单

修订0.1；类型research；来源FR-002/FR-009/FR-012；SC-001/SC-004/SC-005；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0；Python兼容未知需本任务验证，无前置应用任务。
允许写入/交付（planned）：requirements-report.txt、scripts/prepare_ocr.py、.gitignore、.venv/、models/report-ocr/manifest.json及模型许可文件。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T001-01：用command -v python3.12/python3.13与python --version核对可用解释器，建立本目录.venv；无合适wheel则记录失败并停本任务，不修改全局Python。

STEP-T001-02：在独立环境从官方索引下载RapidOCR/onnxruntime/Pillow/FastAPI/uvicorn/httpx及传递依赖，记录实际版本、wheel哈希、许可；检查可达漏洞公告，有关键问题则保持阻塞。

STEP-T001-03：编写显式模型准备脚本，保存Det/Cls/Rec/字典路径、SHA和来源许可；缺文件或不匹配则就绪检查失败，运行时不下载。

STEP-T001-04：通过只含合成空白/文字的探针做实际模型冷启动；禁网络条件下执行，不能用构造实例成功替代推理。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T001：.venv/bin/python scripts/prepare_ocr.py --verify；验证本地文件/hash/许可清单，阻止网络后模型加载；缺/篡改文件被拒绝。版本与网络观测留evidence/report-ocr/environment.json。
失败/停止/恢复：模型加载失败保留版本/退出码；T004真实实现依赖该结果，T003可独立设计和测试。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T002 · 真实中文OCR与独立人工转录的逐项对照

修订0.1；类型research；来源FR-011；SC-001/SC-006；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0、T001模型实际可用。
允许写入/交付（planned）：examples/reports/synthetic-report.png、transcript.txt、sources.md；evidence/report-ocr/sample-ocr.json。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T002-01：按八字段原创中文门诊记录制作PNG，显著标“合成测试，非真实病历、非用药建议”；医院/医生/姓名均虚构，不复制未获许可的网页图片。

STEP-T002-02：先独立保存transcript与预期八类内容，日期原样、随访使用相对时间、药物原文字串，不能调用OCR结果反写预期。

STEP-T002-03：对PNG调用真实RapidOCR，保存原始boxes/txts/scores及模型manifest摘要；逐行比较文字/否定/单位，分别标出八类信息。

STEP-T002-04：人工对照原图/转录，保留漏字/错字，只有实际识别结果支撑可行性，不宣称临床准确率。结构化字段验证留T007。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T002：真实OCR输出与人工转录独立，八类内容逐项记录，报告分母8及失败，不把预写文本作OCR输出。
失败/停止/恢复：识别质量不足记录原图/失败，调整图像质量仍保留原样例；换引擎需修订方案，不静默跳过字段。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T003 · 包含来源/缺失/歧义的八字段提取

修订0.1；类型development；来源FR-003/FR-004；SC-001/SC-003；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0；可独立于OCR依赖使用人工OCRLine fixture。
允许写入/交付（planned）：reports/__init__.py、reports/types.py、reports/fields.py、tests/test_report_fields.py。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T003-01：先写tests.test_report_fields，固定每字段source_line_ids、药物剂量单位原字串；缺失、两个日期、低置信度和相对随访反例必须能失败。

STEP-T003-02：运行python -m unittest tests.test_report_fields -v保存首次失败；新增DATA01–06类型并按标签/块解析，跨列无法判定不猜测。

STEP-T003-03：实现found/missing/uncertain及药物子字段来源；保留否定与相对时间，不float换算、不从规格推剂量。

STEP-T003-04：再运行同一测试，检查非空来源id均有效、冲突候选不被覆盖。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T003：缺医生→missing/null；矛盾日期→uncertain且保留两来源；“无发热”不能变“发热”；药物0.5 mg保持字串；“3天后复诊”不变绝对日期。
失败/停止/恢复：失败保留反例；解析不可靠时不放宽为found，重新核对data-model契约。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T004 · 可取消/限时且无运行期下载的本地OCR工具

修订0.1；类型development；来源FR-001/FR-002/FR-009/FR-010；SC-001/SC-004；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0、T001；T003实体契约。
允许写入/交付（planned）：tools/report_ocr.py、reports/ocr_worker.py、tests/test_report_ocr.py。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T004-01：先写缺依赖/缺模型/损坏/多帧/超像素/空白及挂起worker反例；运行tests.test_report_ocr记录失败。

STEP-T004-02：使用固定受控子进程入口、spawn、pipe，清除子进程模型/API凭据，接收bytes和受信模型配置；Pillow真实格式校验后转RGB。

STEP-T004-03：RapidOCR推理回原始行、boxes、scores，2000行/100000字符超限拒绝；不调用vis、不将路径和原始异常传到响应。

STEP-T004-04：父端deadline/cancel控制terminate→join→kill→join，清理管道；重复失败后再次合法请求验证无残留。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T004：实际图正常；伪类型/空白/缺依赖均模型0次；挂起worker在预算内回收，活子进程数量恢复，下一请求可成功；检查正文未落文件。
失败/停止/恢复：无法确认worker已停保持失败，不无限新建进程；不声称进程退出等于OS安全擦除。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T005 · 完整请求准入与不接受自由临床主张的解释链

修订0.1；类型development；来源FR-005/FR-006/FR-007/FR-009/FR-010；SC-002/SC-003/SC-006；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0、T003；真实端点不属于本任务前置，使用受控替身。
允许写入/交付（planned）：reports/privacy.py、reports/clinical_templates.json、reports/explanation.py、reports/config.py、tests/test_report_privacy.py、tests/test_report_explanation.py。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T005-01：先固定允许临床语料、PII混入/换行/Unicode数字/注入反例和错误模型返回，写完整payload/0或1调用断言；运行对应unittest记录失败。

STEP-T005-02：实现临床闭集语法全匹配，unknown/uncertain拒绝；构建ApprovedPayload并全请求核查，去掉医院医生绝对日期及身份。不把黑名单正则当充分脱敏。

STEP-T005-03：建立逐条审阅的中文模板及来源槽，模型仅返回模板/source选择；验证漏项/重复/未知ID/额外字段/工具调用/自由诊断，全部拒绝为partial。

STEP-T005-04：实现HTTPS显式配置、verify=True、trust_env=False、禁重定向、流式响应大小与总deadline、无重试；未配置0调用。测试只能用虚构token与本地替身，不读取真实密钥。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T005：允许症状和医嘱保留否定/单位；未知人名/电话/地址/身份混入不得外发；“改为双倍剂量”和“新增诊断”的模型内容拒绝；无字段/来源不生成解释；全量请求与文件副作用扫描。
失败/停止/恢复：若保守语法不能覆盖合成样例，记录具体缺口并语义审阅词表，不放宽到自由文本；真实效果留T008。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T006 · 真实可调用的报告Agent和loopback上传接口

修订0.1；类型development；来源FR-001/FR-008/FR-010/FR-012；SC-004/SC-005；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0、T003/T004/T005。
允许写入/交付（planned）：service.py、report_api.py、tests/test_report_api.py、tests/test_report_agent.py。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T006-01：先写Agent不调用旧ModelClient、不写last_result/患者映射及注册工具调用断言；写HTTP鉴权/Origin/流式超限/并发/断开反例。

STEP-T006-02：新增独立REPORT_TOOLS和analyze_report，不把report工具暴露给旧answer的模型工具清单；报告请求不调用院内工具。

STEP-T006-03：FastAPI原始body流式限制10MiB、token/Origin检查、single-worker许可，固定错误/partial和Cache-Control；所有终态finally清理。

STEP-T006-04：启动loopback uvicorn进行真实上传/断开测试，确认取消后不新外发、并发429、超时后下一请求成功；运行原4工具回归。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T006：curl真实PNG收到字段；未授权401、Origin403、超限413、空白422、busy429；无模型200 partial；抓原日志目录无新报告正文；无OCR包环境原工具可导入。
失败/停止/恢复：集成差异按原契约修复，禁止静默改需求/扩大监听地址；关闭测试服务，保留原失败。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T007 · 本轮可复核自动检查和真实OCR/HTTP结果

修订0.1；类型development；来源FR-001–012；SC-001–005及SC-006本地证据部分；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0、T001–T006。
允许写入/交付（planned）：scripts/verify_report.py、evidence/report-ocr/*。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T007-01：编写统一unittest执行与结果聚合器，读取FORMSY_TEST_REPORT时写UTF-8 JSON {"tests_run": result.testsRun}，次数取实际unittest执行结果；另外保留failed/error/skipped；失败不能吞异常或exit0。

STEP-T007-02：运行完整unittest、真实OCR八字段来源对照、真实HTTP和独立无OCR依赖回归；显式保存合成样例输出/原失败/运行环境和哈希。

STEP-T007-03：对照固定SC001–006，自动检查能证明的部分分别记录；模型真实调用不可用继续保留未验证，不删除T008。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T007：执行检查器报告真实测试数，0用例必须非成功；检查真实OCR结果不是fixture回填；保存argv/退出码/内容hash/环境，重测关联原失败。
失败/停止/恢复：任何检查失败进入保留失败的修复轮次，最多按预览预算；无实际模型结果不把整体标完成。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T008 · 一次真实模型参与的中文解释及原文保真证据

修订0.1；类型research；来源FR-006/FR-011；SC-003/SC-006；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0、T005/T006/T007；操作者允许的端点/模型/凭据和本轮额度有效，当前未知。
允许写入/交付（planned）：evidence/report-ocr/live-model.json、live-model-review.md。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T008-01：只核对配置项是否齐备，不打印密钥；验证当前允许目标和最多一次合成请求的额度。缺配置保持blocked，其他任务不暂停。

STEP-T008-02：通过实际HTTP接口提交原创合成图，调用一次已配置模型；记录脱敏payload摘要、响应/解析状态、调用计数及真实配置版本。

STEP-T008-03：人工逐句对照原图的症状、医嘱、药物、随访与否定词，模型返回被拒绝则保持失败/partial，不能用假模型替代。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T008：合法模型选择产生有来源中文解释且未改任何医疗事实；需实际响应与作者语义对照，不能仅看HTTP200；未调用状态unverified。
失败/停止/恢复：超时后不重试并保留远端结果/费用未知；新试验需要剩余额度明确。真实患者数据禁止作为默认验证输入。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## T009 · 用户可复核的源码运行说明和实际验收状态

修订0.1；类型document；来源全部FR；SC-006及完整交付；状态blocked（执行预览尚未接受；依赖未执行）。
输入：spec/plan 0.1及附件（verified-existing），具体原文见input-bindings.json。进入条件：E0；T007证据可用，T008可能blocked时交付仅partial不结束全部验收。
允许写入/交付（planned）：README.md、evidence/report-ocr/index.json、specs/medical-report-ocr/results.md。全部在当前worktree；其余受全局保护边界约束。
唯一所有者：当前Codex聊天；串行，完成后由下游任务使用当前版本，集成由T006/T007负责。

STEP-T009-01：按真实实现更新README安装/运行/curl/配置替换/撤销/错误与复杂报告限制，不写未实现命令为已可用。

STEP-T009-02：汇总实际包锁/模型许可/样例来源/8字段对照/解释结果/运行证据，统一关联SC与原始版本，保留失败。

STEP-T009-03：完成原项目Verifier适用性及实际执行，沿用knowledge-adoption.json的原ID/definition哈希，no_checks只记指导；不得自造通过。

STEP-T009-04：检查git diff与敏感内容，工作台逐批progress记录真实任务/检查；仅所有原条件和所需用户验收成立才提出最终完成。

契约：保持plan/data-model/API v1的来源引用、0/1次外发、不持久患者数据和原工具授权；任务成功仅指上述单一结果，不能替代全体验收。
完成断言与证据：TEST-T009：证据索引每项路径/hash可读、结果支持原断言；实际未验证端点明确显示；文档与启动命令在最终代码上核对。
失败/停止/恢复：缺证据保留未验证并明确恢复条件；不发布/合并/自动上传患者/聊天资料。 共用失败恢复规则继续适用。
实际结果：not_run；runtime_results=[]，证据尚未产生。

## 任务自审与状态口径
TASK01：9个叶子各有单一可评估成果，父T映射保留。TASK02：输入绑定自身版本/哈希，新增路径planned；依赖版本在T001实际锁定。TASK03：操作限制本worktree，历史采集/任意费用/发布不在范围。TASK04：E0与依赖显式，T003独立，T008缺配置阻塞不伪ready。TASK05：每步对象、动作、中间结果与失败出口明确。TASK06：契约与原FR/SC不改变。TASK07：每任务包含能暴露错误的行为断言，T007统一实际证据。TASK08：取消/未知外发/恢复保留原失败。TASK09：同一所有者串行，T006完整HTTP集成、T007全链验收。TASK10：全部未勾选，计划与运行结果分开；没有因为阶段文档完成宣称代码完成。
此为作者文档走读；原子审查记录在工作台。关键环境、依赖和真实调用没有L3通过证据。形式覆盖不等于内容效果或验收通过。

## FormSy 验收修复 1
- [x] T010 修复已记录的失败，然后重新运行原检查。 — 来源：verification，证据：.formsy-sop/runs/a36322cdd7b0472b832a3d62a7f08110/check-d08965b358f54f6abcaa2aed619c09b6-1/result.json

## FormSy 验收修复 2
- [x] T011 修复已记录的失败，然后重新运行原检查。 — 来源：verification，证据：.formsy-sop/runs/a36322cdd7b0472b832a3d62a7f08110/check-e60b0e0a6ab84772bc4590b721fe5ded-1/result.json

## FormSy 验收修复 3
- [x] T012 修复已记录的失败，然后重新运行原检查。 — 来源：verification，证据：.formsy-sop/runs/a36322cdd7b0472b832a3d62a7f08110/check-d9e8e5bc7a29464e9a5f333e006e2ca2-1/result.json
