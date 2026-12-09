# 患者小程序客服 Agent（本机演示）

医院患者小程序后端。患者用自然语言提问，服务端调用外部模型理解问题、选择工具并组织回答。

## 患者身份的判定方式（本项目已确定）

小程序不以账号体系区分患者，而是**以手机号或身份证号作为患者身份的唯一键**：

- 患者进入小程序时输入本人手机号或身份证号
- 系统据此确定"当前是谁"，以及可查看的已授权家属
- 同一手机号/证件号始终对应同一位患者

代码见 `patient_store.py`。

## 模块

- `patient_store.py`：身份唯一键（手机号 / 身份证号）、授权关系与院内 ID
- `hospital_api.py`：院内业务接口（工作站风格）
- `tools/`：模型可调用的工具适配层（患者档案、用药记录、费用明细）
- `service.py`：客服 Agent 主流程（工具调用 → 模型请求）
- `model_client.py`：模型客户端；本机演示写本地日志，不访问外网

## 现有工具

`tools/` 下的工具已经在线运行，客服 Agent 通过 `service.py` 的 `TOOLS` 注册表调用它们。

```sh
python3 -m unittest discover -v
```

患者与联系方式均为虚构测试数据。

## 报告图片 OCR 后端

新增 `POST /v1/reports/analyze`，接收单张 PNG/JPEG 原始字节，在本机使用 RapidOCR + ONNX Runtime 提取时间、医院、科室、主治医生、症状、医嘱、药物和随访要求。字段附原始行号、置信度及 `found/missing/uncertain` 状态；未知内容不会补猜。

此实现独立于原院内查询工具。图片、OCR 和报告结果不写数据库或日志，不传给原来的 `ModelClient`。默认只返回 OCR 和字段；未配置模型时返回 HTTP 200、`status: partial`，不是完整解释成功。

### 安装和启动

已在 macOS x86_64 / Python 3.12.13 验证。使用独立环境；不要将 `.venv/`、模型权重或私有配置提交到 Git。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple -r requirements-report.txt
.venv/bin/python scripts/prepare_ocr.py
.venv/bin/python scripts/prepare_ocr.py --verify
# 在本机设置非空 REPORT_API_TOKEN；不要把真实 token 放进版本库。
.venv/bin/python report_api.py
```

启动默认监听 `127.0.0.1:8765`，一个 worker，关闭访问日志。也可使用：

```sh
.venv/bin/python -m uvicorn report_api:create_app --factory --host 127.0.0.1 --port 8765 --workers 1 --no-access-log --log-level warning
curl -sS http://127.0.0.1:8765/v1/reports/analyze \
  -H "Authorization: Bearer $REPORT_API_TOKEN" \
  -H 'Content-Type: image/png' \
  --data-binary @examples/reports/synthetic-report.png
```

不要使用多 worker、外网监听或 CORS；本版没有公网部署的认证与租户隔离设计。限制为 10 MiB、2000万像素、单帧。忙时 429；鉴权失败 401，Origin 请求 403，格式不符 415，损坏/多帧 400，空白 422，缺模型 503。上传预算 15 秒、OCR 45 秒、模型 30 秒、处理总预算 90 秒，另允许最多 2 秒本地清理返回时间；已完成 OCR 时模型失败尽量保留字段。

### 可选的模型解释

在服务启动前配置以下环境变量，重启后生效；本程序不自动读取 `.env`：

- `REPORT_MODEL_URL`：HTTPS 完整 `/chat/completions` 地址。
- `REPORT_MODEL_NAME`、`REPORT_MODEL_API_KEY`：操作者指定的模型和密钥。
- `REPORT_ALLOW_EXTERNAL=1`：明确启用外发；仅有密钥不会启用。

外发内容只包括闭集临床代码、有限数值槽和匿名来源 ID，不发送原图、姓名、医院、医生、绝对日期或完整 OCR。语法未覆盖、跨行归属不明或低置信内容会阻止整次外发。模型每次最多调用一次，无重试；响应只能选择模板 ID 和顺序，中文文字由本地模板及原文槽渲染，标为 `model_selected_templates`。这不是通用医学报告解释器，不支持自由诊断、改剂量或自动处方。复杂表格和手写尚未验证。

断开连接会停止后续处理并清理本地 OCR 进程；已发出的模型请求可能仍在远端完成或计费，不能保证远端撤回。撤销未来外发可移除 `REPORT_ALLOW_EXTERNAL` 并重启；密钥撤销应在提供商处完成。

### 样例和验证

`examples/reports/synthetic-report.png` 是原创、明显标注的虚构报告；“示例药”不是实际药物，内容不是用药建议。独立转录为 `transcript.txt`。未分发真实患者病历或字体。

```sh
.venv/bin/python scripts/verify_report.py \
  --sample examples/reports/synthetic-report.png --output evidence/report-ocr
```

检查器运行单元回归、真实本地 OCR 八字段对照、真实 HTTP 上传/并发/断开恢复，并生成 JSON 证据；只允许对内置合成样例落盘。真实模型验收单独记录，不将替身测试计为真实模型通过。实际结果和未决项见 `specs/medical-report-ocr/results.md`。

模型来自 RapidOCR 3.10.0 官方 PyPI wheel，准备脚本复制本地权重及许可；运行时验证 SHA-256，不下载。`models/report-ocr/MODEL_LICENSES.md` 保存模型来源和 Apache-2.0 归属，字典包含在识别模型中。OCR 使用无凭据环境启动全新解释器和受控字节/JSON管道；Python 层禁止连接，但不声称是操作系统网络沙箱。
