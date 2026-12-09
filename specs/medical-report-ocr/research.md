# 调研与决策记录0.1

查询日期2026-12-07；以下动态官方页面支持候选设计，不等于已安装版本。实施T01必须保存最终包版本、下载来源、模型/字典SHA与许可证，当前安装/性能/离线试验均未执行。

R01 决策：RapidOCR+ONNX Runtime CPU作为本地OCR候选实现。理由：官方支持Det/Cls/Rec.model_path和行级boxes/txts/scores，能支撑字段来源；备选PaddleOCR需较多推理依赖，Tesseract中文版式效果待测，首版不双栈。官方包约束Python>=3.8,<4不代表所有依赖支持本机3.14.8，T01先验证wheel。
来源：https://github.com/RapidAI/RapidOCRDocs/blob/main/docs/quickstart.en.md ，https://raw.githubusercontent.com/RapidAI/RapidOCR/main/python/pyproject.toml 。
R02 决策：显式模型路径和缺文件拒绝；默认model_path为空会进入下载路径，不能声称缓存命中就是离线保证。不要调用result.vis()，首次可能下载字体；当前文档说明3.10.0起懒加载，实例创建成功不是推理可用证据。
来源：https://github.com/RapidAI/RapidOCRDocs/blob/main/docs/install_usage/rapidocr/how_to_use_offline_model.en.md ，https://raw.githubusercontent.com/RapidAI/RapidOCR/main/python/rapidocr/inference_engine/onnxruntime/main.py ，https://github.com/RapidAI/RapidOCRDocs/blob/main/docs/install_usage/rapidocr/usage.en.md 。
R03 许可：代码Apache-2.0，当前MODEL_LICENSES声明覆盖default_models.yaml登记的Paddle转换权重；字典/字体不自动继承此声明。优先选字典嵌入模型元数据的版本，保存模型许可；合成图使用本机字体仅生成测试图片，不再分发字体文件。未检查最终安装版本与所有传递依赖许可，SEC09仍待验证。
来源：https://github.com/RapidAI/RapidOCR/blob/main/python/MODEL_LICENSES.md ，https://raw.githubusercontent.com/RapidAI/RapidOCR/main/python/rapidocr/ch_ppocr_rec/main.py 。
R04 样例：MedDocBench是临床表单图片候选，但数据卡有人工授权和禁止再分发限制；CBLUE代码许可不授权病历图片。因此不复制这些原件到仓库。选择原创合成中文门诊记录，含虚构医院/医生/患者、日期、症状、医嘱、药物、相对随访；显著标注非真实病历、非用药建议。独立transcript是预期，OCR输出必须真实运行产生。未找到满足全部字段及仓库再分发许可的真实病例，效果不泛化。
来源：https://huggingface.co/datasets/Owenhku/meddocbench-full ，https://github.com/CBLUEbenchmark/CBLUE 。
R05 上传：Starlette Request.stream提供分块请求体；选原始PNG/JPEG而非UploadFile，避免自动spool路径。必须自己计字节、限制时间、验证真实格式，文档不是不落盘实测。
来源：https://starlette.dev/requests/ ，https://fastapi.tiangolo.com/reference/request/ 。
R06 模型传输：HTTPX AsyncClient支持verify、follow_redirects、trust_env；设计显式verify=True、follow_redirects=False、trust_env=False，并用asyncio总deadline及流式响应大小限制。单HTTPX read timeout不等同全程截止时间。安装版本API在T01固定后再次核对。
来源：https://www.python-httpx.org/api/ ，https://www.python-httpx.org/environment_variables/ 。
R07 解释取舍：自由生成+正则无法保证没有新增诊断/剂量。选择模型选择受约束模板、本地渲染原文槽，未知语句拒绝。该设计仍需真实模型与合成反例验证；不做临床安全、通用脱敏或患者理解度主张。科学/医学词表需要逐条语义核对，不从任意网页抄临床治疗建议。
R08 既有项目知识：完整模型请求检查经验job c7258e23-b142-4f6c-a87a-2092c616fdb0仅用于测试方向，原自述通过不继承。Birdview授权取数、稳定映射、唯一键、离线模型用于旧功能兼容边界；原始Verifier关联及固定摘要见knowledge-adoption.json。unique-key当前generation_state=no_checks，不制造验收；其他Verifier实际运行留到验收，定义不改写。本报告不查询院内数据，但旧入口仍需要原授权回归。
R09 可行性试验顺序：T01先验证依赖/权重/本地冷启动；T04再用闭集临床语料+PII变体+错误模板验证准入/输出；T05验证真实HTTP取消与子进程回收；T06在配置许可和额度满足后才做1次真实端点。任一关键假设失败保留原条件与失败证据，不以新文档关闭。
