# 生成入口选择与当前验证

日期：2026-10-16。当前支持 Gemini API 和本机 Codex CLI。选择 provider 仅改变生成阶段，本地 E5 检索、示例/课程来源边界及引用校验保持统一。

## 已完成的真实调用
本机检测到 Codex CLI 0.162.0-alpha.17.2，`codex login status` 确认 Logged in using ChatGPT。使用已登录 CLI 完成两次原创示例生成，未接收或拷贝账户令牌，未调用 Gemini，未发送课程讲义。

| 原创示例问题 | 实际状态 | 检查到的表现 |
|---|---|---|
| 一手调研方法与各自准确成本 | partial | 列出访谈和问卷，引用方法原文；指出缺少具体成本依据，未编造金额 |
| 期末考试日期 | insufficient | statements 为空，明确当前片段未提供考试日期，没有给出虚构日期 |

两次结构与引文检查均通过，并已检查上述输出。它们是小样例验证，不代表系统总体准确率，也没有替代正式人工标注和评估。此前 Gemini 对二手数据优点/限制的一次生成成功仍作为独立记录事实；各供应商未完成同一完整问题集的对比，不能据此宣称某个模型更好。

本地结果：evaluation/results/rag/codex_partial_answer.json 与 demo_live_evaluation_codex.json，已排除 Git。此后已完成 5 道课程预留题的本地检索评估，未为此调用生成模型；见 [EVALUATION_REPORT.md](EVALUATION_REPORT.md)。

## 使用方法
在项目根目录 PowerShell：

```powershell
.\scripts\Invoke-RagDemo.ps1 -Provider codex -Question "一手调研有哪些方法，每种方法的准确成本是多少？"
```

用途：复用本机 ChatGPT 登录，通过 Codex 生成原创示例回答，不要求输入 Gemini API Key。正常结果显示本次问题、provider=codex、状态 partial、中文结论及英文原文。此模式仍会将示例问题和片段交给云端 Codex；“本机 CLI”不等于离线运行大模型。若提示找不到 CLI、未登录或不可用模型，先核对本机登录，不自动使用其他凭据或改为付费 API。

切回 Gemini：同一命令把 `-Provider codex` 改为 `-Provider gemini`，会使用原有隐藏 Key 输入和对应 API 限额。

也可使用 Python CLI：

```powershell
.\.venv\Scripts\python.exe -m course_assistant ask "期末考试具体是哪一天？" --provider codex
```

用途：验证示例资料不足场景。正常应返回 insufficient，且不编造日期。可加 --dry-run 仅在本地预览，不调用任何生成 provider。

## 具体模型选择
不指定 `-Model` 时，Gemini 使用 gemini-3.8-flash；Codex 使用 CLI 当前默认模型。结果将其记录为 codex_default，不能等同于本聊天的精确后端版本。若已确认账户可访问某个模型，可用 `-Model <模型ID>` 或 Python CLI 的 `--model <模型ID>` 显式选择。不能选择账户无权限或 provider 不支持的模型；项目没有宣称获得所有模型访问权。

选择 provider/model 由用户显式执行，限额错误不自动切换供应商，便于控制资料发送和费用、保持实验可追溯。

## 普通 PowerShell 的 CLI 路径
Codex 桌面应用附带的 codex.exe 不一定在普通 PowerShell 的 PATH 中。项目现在先查 PATH，再查当前 Windows 用户 AppData/Local/OpenAI/Codex/bin 及其一个版本目录，自动使用已安装的 CLI；没有修改系统 PATH，也没有安装额外软件。已用移除 PATH 命中的测试验证能发现本机 CLI，并新增两项路径测试，9 项 Codex 专项测试通过。找不到时会明确报错，不擅自下载或选择其他目录里的程序。

## 认证、费用与运行边界
- 每次调用前用官方 CLI 的 login status 检查 ChatGPT 登录；拒绝缓存的 API-key 登录。
- 子进程移除 OPENAI_API_KEY、CODEX_API_KEY、GEMINI_API_KEY、GOOGLE_API_KEY，防止意外选择 API 计费。
- 不读取或拷贝 auth.json，不将登录状态文件加入项目或仓库。
- Codex 使用当前账户的相应额度，仍可能限流；不保证永久免费或无限使用。
- 运行在只放 schema/输出的独立本地目录，stdin 提供规则与片段，使用 read-only sandbox、ephemeral 和 ignore-user-config。请求要求不使用工具或读取文件；这些约束不是对任意 Agent 行为的形式化证明。
- schema 和输出仅保存在 Git 忽略目录，不持久化 Codex 会话。CLI 自己的凭据刷新仍由官方 CLI 管理。
- 这是个人电脑开发/实验入口，不作为公开网站的共享账户后端。将来部署独立应用再使用独立 API 凭据；不把自己的登录态交给其他人。

官方依据：[非交互调用与结构化输出](https://developers.openai.com/codex/noninteractive)、[ChatGPT 与 API Key 认证区别](https://developers.openai.com/codex/auth)。

## 自动验证
40 项自动测试通过。其中新增 7 项覆盖严格 JSON schema、stdin 传入、只读模式、API Key 环境隔离、非 ChatGPT 登录拦截、失败/超时/未完成回合处理。测试模拟子进程，不冒充真实调用；上方两次真实验证另有本地记录。

## 分场景评估
脚本支持显式选供应商和单个样例：

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_rag_demo.py --live --provider codex --case-id D003
```

这会进行一次实际生成；不加 --live 为预览。D001 为可回答，D002 为部分可答，D003 为资料不足。--case-id 可重复指定，避免重复运行已检查场景。报告记录状态匹配和引用结构，回答正确性和语义支持仍需复核。
