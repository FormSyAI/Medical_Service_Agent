# 计划中的安装与验证路径

这是方案0.1的预定命令，当前新功能文件尚未实现；不把下面命令视为已执行证据。目标macOS，执行目录为本功能worktree。
1. 用可用且wheel验证通过的Python建立.venv；实施T01固定requirements-report.txt的版本与哈希后执行 `.venv/bin/python -m pip install -r requirements-report.txt`。保留实际Python/平台/依赖版本；依赖失败不改全局环境。
2. `.venv/bin/python scripts/prepare_ocr.py` 显式准备模型及合成图片，输出非敏感模型manifest和许可清单。输入中没有患者图片；请求运行期不得下载。缺文件及离线冷启动分别验证。
3. `.venv/bin/python -m unittest discover -v` 运行旧4项和新增用例，记录退出码及实际数量；用独立无OCR环境执行旧工具import/4测试。
4. 本地环境设置REPORT_API_TOKEN（不要写进仓库或聊天）。可选模型配置REPORT_MODEL_URL、REPORT_MODEL_NAME、REPORT_MODEL_API_KEY和REPORT_ALLOW_EXTERNAL=1；调用需明确允许用途与额度。清除并重启撤销未来调用。没有模型也能验证OCR，解释为unavailable。
5. `.venv/bin/python -m uvicorn report_api:app --host 127.0.0.1 --port 8765 --workers 1 --no-access-log`。
6. `curl --fail-with-body -H "Authorization: Bearer $REPORT_API_TOKEN" -H 'Content-Type: image/png' --data-binary @examples/reports/synthetic-report.png http://127.0.0.1:8765/v1/reports/analyze`。仅合成样例可将响应显式保存证据；真实患者响应由调用者自行决定保存位置。
7. `.venv/bin/python scripts/verify_report.py --sample examples/reports/synthetic-report.png --output evidence/report-ocr`，独立人工转录对照真实OCR，记录八字段、来源、解释状态和全部失败；脚本只接受声明合成/许可样例，不能默认采集真实患者。
预期：真实OCR返回八字段；缺模型时200 partial且0外发，不能算SC006完整通过。模型有授权配置且模板校验通过后得到中文解释，另存实际端点验证证据。空白图422，超限413，并发429，超时清理后下一请求可运行；对照contracts/report-api.md。
停止：Ctrl-C关闭服务并等待子进程回收。升级无自动承诺；新venv验证后手动切换，失败保留旧基线。无患者数据库可迁移；删除本次虚拟环境和非敏感模型前核验路径，已导出的结果由操作者管理。
