# API-01 报告分析 v1

本机单worker FastAPI；POST /v1/reports/analyze。Authorization: Bearer REPORT_API_TOKEN；Content-Type:image/png或image/jpeg；body为原始图片字节，不支持multipart/路径/URL。无query配置参数。token缺失或不匹配401；带Origin请求403；路由不支持的方法405。
客户端先配置本机token并持有有权处理的图片。服务只监听127.0.0.1，禁止CORS，不将报告信息当患者身份；该接口不是院内档案查询。token在配置时必需，缺失时服务启动失败，不退化成无认证。
API读取request.stream，每块累加限制10MiB；Content-Length仅提前拒绝参考，不信任其正确性。未知或不匹配实际PNG/JPEG415；空/损坏/多帧400；像素/字节超限413。单许可忙429，不排队。每请求预算及取消按plan.md。
200 JSON遵循data-model.md DATA-06；status ok或partial。OCR空白422 no_text；缺依赖/模型503 ocr_unavailable；OCR超时504 ocr_timeout；上传超时408 upload_timeout；内部异常500 internal_error。全部error保持ocr/fields=null且不调用模型。若已有OCR，模型未配置、超时、不可用、外发拒绝、输出不合法返回200 partial而不抹掉字段。全程超时在已得到字段时partial，否则504。
中文错误来自固定映射，包含下一动作，例如“未识别到文字，请重新拍摄清晰图片”；不插入异常字符串、路径、密钥或报告正文。所有响应Cache-Control:no-store，返回大小≤256KiB，超限返回result_too_large而非静默裁剪。结构v1增字段需向后兼容评审；枚举/含义变更升版本。
API-02 Agent.analyze_report(image_bytes, media_type, cancel, deadline)：异步返回DATA-06，调用REPORT_TOOLS['report_ocr']；本地接口共用输入上限和不落盘约束。程序调用者不得绕过前置验证触发模型；每次新的请求级对象，不共用患者状态。
API-03 OCR worker：父端传不可执行bytes和固定已验证模型manifest，子端回结构化DATA-02或固定error code。使用multiprocessing spawn的受控本地pipe，只收本应用子进程，不能连接外部任意pickle来源。结束要join；取消、超时和协议错误均清理进程。
API-04 解释适配器：配置的HTTPS POST chat/completions，model、固定system说明、user中DATA-04、temperature=0、max_tokens=1024。不提供tools、URLs、图片和日志；预发送核验整个请求字典。只接受content JSON ModelSelection，不执行tool_calls；HTTP响应最大256KiB，不跟重定向，不环境代理，验证证书，30秒预算，无重试。传入API key不授予额外外发权限。
外发配置缺少任一项或REPORT_ALLOW_EXTERNAL不是1：0网络请求、partial model_not_configured/external_disabled。真实服务认证失败无重试，partial model_unavailable；重复上传最多又一次调用，未知结果不自动补发。
