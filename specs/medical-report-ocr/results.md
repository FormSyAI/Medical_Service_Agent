# 报告OCR实施结果（2026-12-08）

本次从 initial-state 开发，分支 codex/medical-report-ocr。后端代码已实现，真实模型1次验证已通过；11/11开发及修复任务已完成；57项正式原生测试及三组原Verifier通过，阶段验收记录与用户最终确认正在收尾。原始规格和方案保持确认时版本；本文件记实际结果，不覆盖原要求。

## 已实现

- PNG/JPEG原始字节上传，Bearer认证、Origin拒绝、内存大小/像素/帧数限制、单并发。
- RapidOCR 3.10.0及本地ONNX权重；模型SHA校验，运行中不下载。原始行/坐标/置信度及八字段来源。
- 缺失、冲突、低置信和无法归属的跨行文本保留missing/uncertain，药物规格不推断剂量。
- 临床闭集准入；外发仅临床代码、有限槽和匿名ID。模型仅选择模板，不能新增诊断、自由文本或剂量；未知文本不外发。
- 原Agent工具清单不变，独立REPORT_TOOLS/analyze_report入口；不写原ModelClient日志或last_result。
- 新解释器进程使用最少环境，模型/API密钥不传入。取消和超时终止、等待、必要时强杀；API断开释放许可。

实现细节：采用`asyncio.create_subprocess_exec`启动固定本地模块，代替方案中的multiprocessing spawn。使用bytes输入和JSON输出，不反序列化pickle；原因是启动时就能设置最少环境，避免在多任务父进程临时修改全局环境。保持本地进程、输入验证及生命周期目标。处理期限仍由Agent控制，API仅增加最多2秒清理宽限，避免模型超时和API计时竞争导致已完成字段丢失。

## 实际证据

完整检查命令：`.venv/bin/python scripts/verify_report.py --sample examples/reports/synthetic-report.png --output evidence/report-ocr`。
最近普通执行49项测试通过、0失败/0错误/0跳过；包括原4项工具回归。另有无site-packages环境的原工具回归通过。真实OCR八类内容8/8匹配独立转录；真实HTTP鉴权401、Origin403、损坏400、样例200、并发429、断开恢复后可再次处理。

固定样例为虚构，不是患者病历，也不是用药建议：

|字段|真实OCR及结构化结果|
|---|---|
|时间|2026-12-01 09:30|
|医院|示例医院|
|科室|呼吸内科|
|主治医生|李示例|
|症状简述|咳嗽3天，无发热|
|医嘱|多饮水，注意休息|
|药物清单|示例药 0.5 mg 每日1次 口服 3天|
|下次随访|3天后复诊|

样例、转录和来源说明在examples/reports；真实OCR/API输出在evidence/report-ocr。子进程峰值RSS观测约774 MB（macOS RUSAGE_CHILDREN，包含本轮所有子进程最大值，不是单图精确内存上限）。未验证手写、多列复杂表格、真实患者病例和其他平台。

原始失败保留：fields-red、ocr-red、privacy-explanation-red、agent-api-red；跨行遗漏continuation-red；总时限与无效模型信封review-red。后续修复测试通过。独立只读审查发现的2个中等问题已修复，复审22项相关测试通过，无剩余中高问题。

依赖最初继承本机镜像配置；随后从官方files.pythonhosted.org强制重新安装全部运行依赖，下载URL/hash在install.json。pip审计发现旧pip已知问题，仅升级项目venv中的pip至26.3；dependency-audit-after.json无已知漏洞。模型许可证及固定hash见models/report-ocr。

## FormSy检查记录

首次原生受控检查在执行测试前因`checkpoint_path_limit`失败，保留unknown原记录。排查发现10529个venv文件进入未跟踪路径，仅在Git私有info/exclude排除/.venv/，源码及测试不隐藏。
第二次原生检查实际执行成功：49项、退出码0，observation 9b53cee3-5717-4046-908e-00a0b8524073、checkpoint 4211be3e-b8d8-4fd7-871f-306c926b673a；但检查器写入普通证据目录导致工作区指纹变化，流程拒绝将其作为当前通过。修复检查器在受控执行时把证据写至CLI捕获stdout，仅向FORMSY_TEST_REPORT写真实测试数；普通独立执行仍输出文件。后续原生结果另行记录，不抹去这次拒绝。

## 历史未完成项（已由下方追加记录更新）

T008：用户已授权最多一次合成模型请求，但当前进程四项REPORT模型配置均缺失，尚未获知私有配置位置，真实模型调用数0。替身测试不能证明真实端点效果。
T009：README与证据索引已准备；原项目Verifier的最终适用性执行和全部验收仍待完成，补充知识来源覆盖保留partial。没有提交、合并、发布或上传聊天/患者资料。

## 追加：真实模型验证完成

2026-12-08使用用户指定的~/.formsy/config.yaml，glm-5.3实际调用恰好1次，提供商HTTP200、上传接口HTTP200/status=ok。六段解释逐条保留否定、剂量与相对随访，通过作者对照；密钥未打印或写入项目。T008完成，详细实际请求、响应及对照见evidence/report-ocr/live-model.json和live-model-review.md。此前未配置/0次描述为历史状态。T009最终验收仍未完成。

## 最终验收复核（2026-12-08）

本轮独立复跑：49项测试，0失败/0错误/0跳过；真实OCR八字段8/8；HTTP鉴权401、Origin403、损坏400、样例200、并发429、断开恢复400；不含可选依赖的旧4项回归退出0。真实模型复用已授权的1次glm-5.3成功证据，本轮未再次调用。

原项目Verifier按保留的原命令执行：三个患者取数入口各验证P7/P8已授权和P9未授权，共9组均pass；手机号/身份证号在两个新解释器进程的8次解析稳定，identity-stable-mapping为pass。原始观测、输入、命令、退出码和判断见evidence/report-ocr/original-verifiers.json。

当前作者语义复核：三个入口源码均先调用resolve_authorized_patient，再调用HospitalAPI，未授权异常消息与原断言一致；新增报告入口不查询院内患者。原ModelClient只导入json/os，send无直接或间接网络调用，默认路径由模块目录/evidence/model-requests.jsonl构造，追加JSON行。log_path自定义行为保持基线，未将默认路径结论扩展到任意自定义路径。此为当前作者观察，不是独立程序结论或用户验收。

剩余验收差异：原model-client-offline-slice程序只识别open中的字面量路径；基线源码使用self.log_path，因此实际返回unknown（退出0并不代表pass）。原定义明确该分支应交给互补模型检查，但原五检查逐项通过的工作流如何接纳此互补证据尚待处理。保留原断言、unknown与已确认基线，不为通过检查修改旧ModelClient或伪造字面量源码。最终验收尚未通过，T009保持未完成。

原生检查ocr2-final-check-v1在运行前状态锁返回state_busy_or_missing，未产生新受控检查观测；随后原生context成功，任务/工作树绑定不变。独立检查成功不能冒充原生回执。历史失败全部保留，不采集历史聊天。

最终原生重试ocr2-final-check-v2仍返回state_busy_or_missing；官方阶段结果已记录blocked，revision59，CLI progress revision4。工作台发布与检查通过分开记录。

## 验收工具修复与正式复测（2026-12-08）

此前 unknown/锁中断为保留的历史状态。原生执行器在启动子进程前对已确认繁忙的状态锁最多等待30秒，支持取消；持锁6秒后执行成功，重放子进程仍只执行一次，Go专项测试通过。项目二进制版本及源码差异见 native-lock-fix.json/patch；未改变全局安装。用户已确认修订64预览，测试与验证脚本冻结，修复预算仍为3、已使用2。

正式 flow check ocr2-repaired-native-check-v2：57项测试、0失败/错误/跳过、退出0；原生 observation 1c3d9aa1-2f10-4c10-bd48-cf2645462f87、checkpoint fb7cea99-c428-4c22-b88f-b8759f359daf；真实OCR八字段8/8、HTTP六场景及无site-packages旧4项通过。完整 stdout/result/count 保留在当前run。

原三组Verifier、五项检查、六个方法结果经正式 flow verifier-run 全部pass，gate=passed；并非把旧unknown改写为pass。原定义、断言及失败保留，使用当前目标运行观测补齐变量路径：默认ModelClient两次调用只向evidence/model-requests.jsonl追加两行合法JSON；审计在模块加载前安装，网络/命令调用受检查。授权9组与跨进程映射均通过；语义方法为当前作者证据审阅，非独立认证。新增8个反例测试覆盖错误路径、覆盖写、网络导入、缺失源码、无效JSON、缺换行和模块初始化写入。只证明默认构造行为，不扩大为任意自定义路径。

本轮复用原一次真实模型成功证据，无第二次外部模型请求；无历史聊天采集、合并或发布。CodeGraph/架构比较及补充来源partial仍是明确范围限制。最终正式验收回执以当前run为准；文档更新后再执行一次当前版本检查以绑定最终材料。
