# 报告图片 OCR 后端技术方案

版本0.1，2026-12-07；状态：技术草案，未实施。规格0.1已由当前聊天用户“确认”，官方操作 ocr2-confirm-spec-v01 接受；本方案没有继承旧实验结果。
分支 codex/medical-report-ocr；基线 initial-state 833444db813c49a868af01143bab9ae2ef3b9d88；执行目录 /Users/wayneliu/.codex/worktrees/medical-report-ocr/Medical_Service_Agent。setup-plan脚本的BRANCH字段来自feature标识，不替代Git分支。
目标：仅后端完成图片上传、本地中文OCR、八类字段与中文解释；沿用脱敏外发许可、不采集历史聊天。单机演示，不承诺公网部署或医疗决策。
阅读入口：本方案及 research.md、data-model.md、contracts/report-api.md、quickstart.md、security.md；规则基线 FormSy native-stage-review-1 与 sop-rules-addendum-20261016-0.1。具体实现任务在下一阶段形成 tasks.md。

## 技术上下文与决策
Python：当前主机3.14.8；OCR wheel兼容性待实验，优先使用本机已有Python3.12/3.13建立独立.venv，若不可用再评估3.14 wheel，不修改全局Python。
ADR-01：RapidOCR+ONNX Runtime CPU，Pillow解码。官方支持本地模型路径；部署阶段预置模型/字典，记录实际包版本、模型SHA及许可。运行前检查所有路径与哈希，不在报告请求中下载。缺依赖返回ocr_unavailable。PaddleOCR作为质量不足时的重新评估候选，首版不安装两套；Tesseract不选作默认，中文效果须另试。
ADR-02：FastAPI/uvicorn提供本机API，采用原始image/png或image/jpeg请求体。逐块累计到10MiB，避免multipart临时文件落盘。无数据库、队列、历史报告和前端。应用只监听127.0.0.1、单worker，禁用CORS，拒绝Origin请求，使用启动配置的REPORT_API_TOKEN作为Bearer凭据，不打印token；外部部署需另设计认证/TLS。
ADR-03：service.py新增独立analyze_report入口和REPORT_TOOLS注册表；不加入旧TOOLS的模型可选列表，不修改answer的协议。调用REPORT_TOOLS['report_ocr']只接受上传bytes；不把报告交给原ModelClient，不修改last_result，不调用院内工具。工具实现延迟导入OCR依赖，旧功能可无OCR运行。
ADR-04：保守模型协议：先在本地将临床片段规范化为闭集结构，再给模型选择/组织已审核的解释条目；禁止直接展示模型自由文字。通过来源和枚举校验后由本地渲染中文。这保留模型参与解释组织，但对未覆盖自由文本明确partial，不宣称通用医学语义验证。
ADR-05：内存内单请求；每次OCR在spawn子进程中运行，通过受限消息传bytes和行结果，超时terminate并join，仍未退出则kill并join。进程隔离用于生命周期管理，不声称macOS安全沙箱。模型HTTP在父进程异步执行，禁止重定向/代理继承、无重试，证书验证开启。

## 模块、数据流与责任
MOD-API report_api.py：入口唯一持有并发许可，校验token/Origin/类型和10MiB字节上限，读取超时；创建请求级Agent，收到断开即取消任务，finally释放许可。输出稳定错误码、中文下一动作和Cache-Control:no-store，不记录正文/路径/密钥。
MOD-AGENT service.py：编排API→注册OCR工具→字段→外发门禁→解释适配器→输出；唯一写ProcessingResult。每步检查取消和单调时钟总预算；OCR失败error，OCR成功而解释失败partial。旧answer路径及三个工具仅回归，不改授权语义。
MOD-OCR tools/report_ocr.py与reports/ocr_worker.py：父进程监管，子进程Pillow验证格式、20MP、单帧、解码再转RGB；RapidOCR回传行坐标/文字/置信度。禁止传入路径/URL/命令，禁止vis/font下载，输出上限2000行/100000字符，超出拒绝不静默截断。
MOD-FIELDS reports/fields.py：唯一写ReportField。依标签及同一行/相邻缩进块提取；边界到下个已知标签，含多列/无法归属则uncertain。日期原样，药物值保存完整原文和可确证子字段；每个非空子字段必须有行引用。未识别标签为missing；低于0.85的行标uncertain（工程保守初值，非准确率，实测后调整需记录）；重复不同值保留候选、不随意择一。
MOD-PRIVACY reports/privacy.py：仅消费症状/医嘱/药物/随访found字段，完整词法匹配允许语法，不匹配即阻断整个模型请求。只允许版本化医学词表+否定/时间长度/频次/剂量/单位语法；不向模型发送剩余未知词。移除明确标识项不是充分条件，未知字符和未知语义组合必须拒绝。输出匿名槽ID、允许概念ID、原文数值字符串/相对时长及局部来源ID；医院、医生、绝对日期、用户身份不进入序列化payload。长度上限4000字符，超过拒绝，不截断临床上下文。数值位置只允许剂量/时长语法并设长度限制，电话/证件形态拒绝。全请求最终扫描可识别敏感token和来源允许集，不把正则黑名单当唯一脱敏。
MOD-EXPLAIN reports/explanation.py：只接收ApprovedPayload，不接收原始ReportInput/全部OCR。无配置或无有效外发许可则0调用。一次OpenAI兼容chat/completions请求，模型只返回source_ids、template_id和排序，不能指定新词/新数值；JSON精确schema、额外字段、重复/漏项、未知ID和跨字段归属校验。reports/clinical_templates.json提供有限的术语解释和固定句式，剂量与随访从已验证原文槽取值，模型没有修改权。未覆盖术语或无法保真输出unavailable，保留OCR。模板须逐条人工语义核对、注明非新诊断；不能把固定模板或假模型冒充真实模型生成。
MOD-CONFIG reports/config.py：读取环境中的模型端点、模型名、外发开关和凭据；重启才生效。端点仅显式配置HTTPS完整chat/completions URL；本地替身仅测试依赖注入，不由报告改变URL。只适配必要JSON/Authorization头。key限适配器使用，不落配置文件；清除环境并重启停止未来调用，远端撤销由操作者完成。环境凭据只适合本地开发，不能防同账户进程读取，不宣称Keychain保护。
依赖方向 API→Agent→OCR/FIELDS/PRIVACY/EXPLAIN，EXPLAIN→CONFIG；数据实体在reports/types.py，不反向依赖API。OCR子进程不继承API或模型密钥，启动前构建最少环境，进程内输出仅受限管道，不将异常正文回父进程日志。

## 场景、状态和资源预算
SCENE-01 正常：Bearer检查→获得唯一许可→流式接收→验证→OCR→字段→准入→一次模型→校验→200。原件与结果只在请求内存中存在，响应返回是交付边界，不表示已保存。
SCENE-02 无模型/不安全片段/拒答/输出不合规：保留OCR和字段，200 partial、explanation.unavailable及原因；不重试、不用旧日志客户端、不将partial计入完整解释通过。
SCENE-03 损坏/空白/超限/缺权重：对应4xx/503 error，模型0次；结束清理后下一请求可以进入。
SCENE-04 并发：单worker进程内许可无等待获取，第二请求429 busy。多worker部署违反首版前提，启动文档明确禁止。重复上传视新请求，无跨请求去重/缓存，用户可能再次付费；本服务不收费、不建订单。
SCENE-05 取消/超时：监测disconnect，停止未开始步骤，终止OCR子进程，取消本地HTTP等待；已发往模型的请求可能完成和计费，状态不能声称远端撤回。没有持久检查点，重试从新请求开始，重新校验token、配置和预算。
初始保护预算（工程提案，非性能保证）：上传15秒，OCR45秒（包含冷启动），模型30秒，总90秒（包含上传）；全程time.monotonic计时，各步骤取剩余预算最小值。并发1、模型调用最多1、响应最多256KiB、模型输出最多1024 tokens、无自动重试。图片10MiB/20MP并不等于内存硬上限；测试记录冷启动耗时和峰值内存，若本机失败则保持未验证并调整有据阈值。原文/字段超过结果限额拒绝而不静默丢内容。
重启仅恢复服务配置与非敏感模型文件，无患者任务恢复。日志默认禁用access/debug/body；允许内存计数和固定错误码，不保存请求ID与患者关联。不承诺OS swap/崩溃转储安全擦除。非敏感合成证据由独立脚本显式写入evidence/report-ocr，实际患者入口绝不调用证据保存。

## 追踪与实现顺序
|任务|范围/新增文件|需求→验收|依赖与完成定义|
|---|---|---|---|
|T01 可行性|requirements-report.txt、scripts/prepare_ocr.py、examples/reports/synthetic-report.png、transcript.txt、sources.md|FR002/011→SC001/006|先锁可用wheel和模型，实际断网OCR、八字段人工对照；不通过则不宣称依赖可行|
|T02 数据与字段|reports/__init__.py、types.py、fields.py、tests/test_report_fields.py|FR003/004→SC001/003|先用人工行fixture写缺失、冲突、剂量单位、否定、相对时间断言，再实现；不依赖模型|
|T03 本地OCR工具|tools/report_ocr.py、reports/ocr_worker.py、tests/test_report_ocr.py|FR001/002/009/010→SC001/004|T01；超时/异常强杀清理，下一请求恢复，缺依赖旧import不坏|
|T04 准入与解释|reports/privacy.py、clinical_templates.json、explanation.py、config.py、tests/test_report_privacy.py、test_report_explanation.py|FR005/006/007/009/010→SC002/003/006|T02；先建允许/拒绝语料、假HTTP完整payload断言、有害模型返回拒绝；真实模型需配置且明确预算|
|T05 集成入口|service.py、report_api.py、tests/test_report_api.py、tests/test_report_agent.py|FR001/008/010/012→SC004/005|T02–04；新增独立注册工具，不进旧日志；HTTP真实图、并发、断开、恢复|
|T06 交付与证据|README.md、scripts/verify_report.py、evidence/report-ocr/*、.gitignore|全部FR→全部SC|T01–05；实际命令/退出码/版本/字段对照/解释状态；原4测试及新增测试，未配置模型保留SC006未验证|
设计反向映射均见表；无数据库、迁移、通知、收费、跨项目检索或自动临床行为，因此没有对应模块。细化任务时先写失败断言、实现最小行为、运行相关测试，最后集成；不因文档存在将任务标完成。

## 源码影响核对
service.py:10–14旧TOOLS保持，17–20增加可选报告依赖，30–50原answer只做回归。model_client.py:14–18有正文写盘，因此原文件不改，新路径禁止调用。tests/test_tools.py:10–28四个原断言保留并运行；patient_store.py及hospital_api.py和原三tools仅回归/只读引用。
CodeGraph实际查询返回source_scope_unavailable（原生执行范围尚未就绪），不是无影响；继续以本次源码逐行阅读为依据。正式purpose=plan影响通过CLI尝试，若同一原生范围缺口阻断，保留错误与本地计划，不手改state制造绑定。

## 验收设计及当前证据
在当前macOS执行SC001–006。自动测试负责字段/错误/隐私/次数/进程/HTTP，作者人工对照负责原图语义和模型最终解释，真实患者理解度未经研究。既有4项基线通过；新功能runtime_results=[]；旧实验33项结果不复用。
TEST-01：原创图+独立transcript，真实OCR后逐个比较时间、医院、科室、医生、症状、医嘱、药物、随访与来源，报告分母8，保留每项错漏。不能用转录注入OCR结果。复杂表格/手写/其他平台未验证。
TEST-02：虚构PII嵌入所有字段、分隔空白/换行/Unicode数字、注入命令，抓完整HTTP请求，断言无原图/base64/原文/身份/医院医生/绝对日期；未知短语0调用；扫描临时目录和日志新增内容。允许临床句必须保留否定及单位，外发不完整则拒绝。
TEST-03：模型返回新增诊断、剂量、自由文本、未知模板、缺来源、错字段、漏否定、重复/缺项全部partial；合法模板逐句对照原图。有限词表覆盖率单独报告，不宣称通用脱敏和医学判定已解决。
TEST-04：超过10MiB流、20MP头、损坏图、多帧、空白图、缺权重/依赖、OCR hang、HTTP慢响应/大响应、并发、客户端断开；模型计次0或1，清理无工作子进程，下一合法请求通过。测试单调时钟避免系统时钟回拨无限延长。
TEST-05：4项旧工具、无OCR依赖import、报告不触发ModelClient日志或改last_result/患者映射；真实uvicorn+curl上传合成图，与单元替身结果分别记录。
TEST-06：有授权配置时用合成数据一次真实端点调用，保存脱敏payload摘要、响应、模板解析和人工核对；没有端点/额度则保持未验证，不猜默认收费服务。端点认证失败/超时无重试，记录调用结果未知，不宣称零费用。
验收报告按SC×macOS固定6条原条件逐条记录passed/failed/unverified，自动子用例数量另列。每条证据包含命令argv、UTC及Asia/Shanghai时间、退出码、环境、代码哈希、输入/输出哈希、断言与责任；失败原件不覆盖，新修复关联原失败。其他平台未纳入承诺也不宣称通过。

## 未决、停止和恢复
U01 依赖/模型许可与兼容：资料支持候选；T01实际安装和冷启动未执行，影响T03真实OCR。遇版本不兼容先查可用wheel，禁止全局替换；记录选版及许可后复核。
U02 脱敏/语义保真：闭集准入将拒绝未知句，普通复杂报告可能partial。T04必须用反例证明拒绝边界与样例通路；若覆盖不足不得静默放宽规则或声明FR005/006完成，应保留限制并修订方案。
U03 真实模型：操作者本地提供REPORT_MODEL_URL、REPORT_MODEL_NAME、REPORT_MODEL_API_KEY、REPORT_ALLOW_EXTERNAL=1及本次可用额度。当前未读取秘密、未进行付费调用，SC006受阻；本地OCR和替身验证独立继续。
U04 原生任务/CodeGraph范围：capture_private_config_required，未启用历史采集。工作台本地阶段有效；执行预览前使用官方入口解决必要身份，不能伪造native Task或将旧run当新run。
U05 性能、终止、凭据隔离和医学模板：方案有可执行试验，但目标环境未验证；停止受失败影响任务，保留源码和失败，再复测原条件。不把暂停/取消/高通过比例当关闭。
U06 发布/运行：交付源码+独立venv说明，不做公网、安装器、公证、自动升级或部署；回退停止服务并切换已备份基线，删除本次venv仅在确认路径后进行。模型文件非患者数据，按清单清理；无数据库迁移。
若依赖/配置/阈值/词表/模型/规则/输入版本改变，重开相关U和SC，保留原确认与来源，重新核对安全与兼容；无关4旧工具结果只有代码和环境未变才可复用。新方案不能取消已确认验收项。

## 原则检查与文档自审边界
原则I由来源字段、缺失/不确定和闭集解释承接；II由最少外发与不落盘承接；III由独立报告工具和旧注册表不变承接；IV由真实OCR/端点分证据承接；V由官方CLI实际阶段承接。设计上无已知原则冲突，L3关键试验全部待执行，不能称实施就绪。
这是本聊天作者的文档自审，不是独立人工安全认证；适用原文条件在工作台review receipt保留。需求及本方案的正向/反向追踪、状态与错误契约已走读；依赖兼容、通用语义覆盖和真实端点不作通过声明。
