# RAG 生成模块与验证状态

补充：现在另支持本机 Codex CLI，并已真实完成 partial、insufficient 原创示例验证。当时的 40 项自动测试通过。以下保留 Gemini 实现和排错记录；供应商选择及最新验证见 [MODEL_PROVIDERS.md](MODEL_PROVIDERS.md)。

日期：2026-10-16。已实现 Gemini REST 接口、结构化答案、引用来源检查、自写示例语料及人工评估流程。初次 HTTP 400 后，用户已在本地成功完成一次真实 Gemini 调用，本地 latest_answer.json 与截图确认结果为 answered，问题为“二手数据有什么优点和限制？”，引用出自原创 handbook.txt 示例段落 1。本助手未接收密钥。单次成功不能作为系统性生成准确率或拒答表现结论。

## 复用的官方接口
- 模型默认 `gemini-3.8-flash`，调用 Gemini `generateContent` REST endpoint。
- 初版使用官方结构化输出示例中的 responseFormat；收到用户 HTTP 400 后，按[官方 GenerationConfig 接口定义](https://ai.google.dev/api/generate-content#v1beta.GenerationConfig)改用 responseMimeType=application/json 与 responseJsonSchema，作为兼容性修复尝试。因初版没有显示服务端分类，不能断言未知字段就是此次 400 的原因。
- API Key 仅由 GEMINI_API_KEY 环境变量读取，放在 x-goog-api-key 请求头，不放在 URL、正文或结果文件。接口使用 Python 标准库，无新增生成框架依赖。
- [API Key 官方说明](https://ai.google.dev/gemini-api/docs/api-key)、[生成接口定义](https://ai.google.dev/api/generate-content)。

网络请求仅在明确运行非 dry-run 的 ask 或评估脚本 --live 时发生。一个问题最多一次请求，不自动重试、不自动切换模型；每次最多 5 个片段、总片段最多 20000 字符、最大输出 2048 tokens。超时、额度限制、缺少模型、格式不符和输出截断均报错，不冒充成功回答。最大输出可能包含 thinking 开销，真实验证后再依据表现调整。

## 数据边界
默认 source=demo，仅检索 examples/rag_demo/handbook.txt 的原创虚构笔记，三段均不是课程讲义。示例使用独立索引，不混入原来 125 段课程内容，显示位置为示例段落，而不是虚构 PDF 页码。

现有课程资料继续默认只在本地使用。课程模式若未指定 --allow-course-upload 则阻止真实发送；dry-run 允许本地预览但不联网。仅在确认材料允许发给第三方并了解所选 API 层的数据政策和费用后，用户才能自行使用该显式选项。私人 GitHub 仓库不改变第三方 API 的处理规则。

实际发送的内容为双语系统规则、问题、片段编号与片段正文，不包含原始完整 PDF、文件路径、文件名、页码、评估答案或 API Key 正文。程序根据本地检索记录补全引用的文件名和位置。

## 答案约定
- answered：片段足够覆盖全部问题，逐条结论均带引用。
- partial：只能回答一部分，必须说明缺少什么依据。
- insufficient：当前检索片段不足，没有事实性结论，说明限制。

模型需要给出“结论 + source_id + 连续原文 quote”。程序验证字段结构、编号存在、引文实际来自该片段（允许空白差异），并从本地来源表补全出处。缺失引用、编造 ID、改写引文或模型自行填造页码均拒绝。

这只是引用结构和原文溯源检查，不能证明某条结论被引文支持。相同正确引文仍可能搭配错误结论；自动测试明确覆盖这一局限。语义支持、回答正确性、覆盖完整性和拒答是否恰当均保留人工评分位，默认空白。

## 已执行验证
- 33 项自动测试通过（原检索 16 项 + RAG 17 项）。覆盖 HTTP 400 错误分类和 429 的配额窗口、资源类别、限额与 RetryInfo 等待时间，确认不泄露密钥、课程片段或项目元数据。
- 原创示例已构建独立的 3 段向量索引，真实本地检索已跑通。
- 缺少 API Key 时 ask 立即报错，不调用网络。
- dry-run 生成确切请求预览，不调用网络。
- 3 个手写回答样本的格式与引用检查通过，清楚标记 offline_authored_fixtures_not_gemini_outputs；不是模型生成或拒答表现。
- HTTP 层使用模拟响应测试，覆盖请求头、JSON schema、完成状态、截断及额度错误。没有把 mock 测试当成线上验证。
- 此后已完成预留 5 道真实课程题的本地检索评估；不是生成评估，见 [EVALUATION_REPORT.md](EVALUATION_REPORT.md)。

## 本机预览与离线检查
在项目根目录的 PowerShell 运行：

```powershell
.\.venv\Scripts\python.exe -m course_assistant ask "二手数据有什么优点和限制？" --dry-run
.\.venv\Scripts\python.exe scripts\check_rag_contract.py
.\.venv\Scripts\python.exe scripts\evaluate_rag_demo.py
```

用途分别为预览单个请求、验证 3 个手写样本、预览 3 个评估请求；全部应明确显示无 API 调用。记录仅保存在 Git 忽略的 evaluation/results/rag/。缺少示例索引时先运行 `python -m course_assistant prepare-demo`。所有命令中的 python 应使用本项目 .venv\Scripts\python.exe。

## API Key 由用户在本地配置
先通过 [Google AI Studio](https://aistudio.google.com/apikey) 创建自己的 Key；不要发送到聊天，不提交 Git，不把真实值写进共享代码。

已准备隐藏输入脚本：

```powershell
.\scripts\Invoke-RagDemo.ps1
```

用途：若当前进程尚无 GEMINI_API_KEY，交互式隐藏输入后，仅发送原创 demo 内容进行一次真实请求。执行后恢复此前环境变量，不写入文件或命令历史。正常结果为中文结论、示例段落编号和英文引文；最后仍提示人工核对语义支持。缺少权限、额度、模型或出现 API 格式变化时会报错，不能当作模型已生成结果。脚本尚未通过真实 API 验证，也不自动创建账户或开启付费。

如果本机 PowerShell 阻止运行脚本，不要直接修改全局执行策略；先报告错误，再确定合适的本地运行方式。

## 小样本生成评估
examples/rag_demo/review_template.csv 提供可回答、部分可答和资料不足三类原创问题。拿到 Key 后，可先检查单次请求，再明确运行：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_rag_demo.py --live
```

用途：最多 3 次真实 API 请求，只使用原创示例，不发送课程资料。结果保存 demo_live_evaluation.json，记录有效结构数和预期状态匹配数；这些不是回答准确率。人工检查每个结论、引文是否支持、问题覆盖与拒答理由，将复核记录保留本地。免费额度是否适用及账户权限要在 AI Studio 确认；本项目不会自动开启付费。

下一阶段：单次原创示例调用已成功；继续检查“部分可答”和“资料不足”场景，并人工评估。课程讲义上云另行确认，之后才进入展示界面。

## HTTP 400 重试记录
用户截图只包含通用 400 提示，不能区分 schema、密钥或账户问题。现在只提取已知服务端状态、允许的错误原因（如 API_KEY_INVALID）及已知未知字段名，继续隐藏原始错误正文。脚本失败时不再追加 PowerShell throw 堆栈；仍会在 finally 中恢复环境变量。

用户可重新执行同一隐藏输入脚本。如再次失败，只需分享 Error 行；不需要提供密钥。若显示 API_KEY_INVALID，应检查本地复制的密钥；若显示 unknown_field，则按字段进一步修正；其他情形保持待诊断，不擅自切换模型或启用付费。

兼容性修改后已取得成功结果；初次错误未保留具体服务端分类，因此只能确认修改后的请求可用，不能追溯断言原始 400 的确切原因。脚本和答案现在都会显示本次问题与资料来源，便于用户核对。

## HTTP 429 待诊断
部分可答测试遭遇 RESOURCE_EXHAUSTED，未生成答案，不能记作模型答错。用户随后截图的 1 天窗口显示 RPD 约 1、上限 20；此前 28 天窗口的峰值 21 不能当成当前每日使用量。统计窗口和显示延迟使截图不足以定位本次限流。

错误解析现在从服务端 QuotaFailure 中提取 daily/minute、requests/tokens 和数值限额，从 RetryInfo 提取建议等待秒数（仅服务端提供时显示），不打印项目元数据或原始错误文本，也不自动重试或开启付费。下一次由用户单次重试；若仍失败，依据 Error 行确定处理，不假定等待一定能解决。
