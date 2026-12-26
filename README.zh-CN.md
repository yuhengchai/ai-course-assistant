# AI 课程学习助手

[English](README.md) · [观看英文演示（1 分 51 秒）](docs/demo/AI_Course_Assistant_Demo_EN.mp4?raw=true) · [新环境安装](#demo-setup) · [项目文档](docs/README.md)

本项目在本机运行，不提供公开托管服务。课程 PDF、提取文本、索引、模型和本地评估题库不会随代码仓库分发。

## 双语演示

在侧栏选择“原创样例（功能测试）”和“向量检索（支持中文）”，将片段数设为 1。输入“二手数据有什么优点和限制？”并点击“查找原文”，应看到 handbook.txt 第 1 段。切换界面语言后，新生成的解释会使用所选语言，已有回答保留原文。

在“项目进度”页查看两种检索方式的对比、人工复核结果与失败案例。详见[评估报告](docs/EVALUATION_REPORT.md)和[演示稿](docs/DEMO_GUIDE.md)。

## 启动已安装的工作台

在本项目目录的 PowerShell 运行：

```powershell
.\scripts\Start-StudyApp.ps1
```

保持终端运行，打开 http://127.0.0.1:8501 。正常显示“课程学习工作台”。先点击“查找原文”，不会调用模型；页面对照原文与解释，资料来源明确标记为课程或原创样例。

修改问题并离开输入框后，旧原文、旧解释和上云确认会清除；点击“查找原文”获取新片段，再生成解释。右侧同时标明片段对应的问题，同一主题可能检索到相同页码。

**本地记录**　生成后，工作台会将问题、原文片段和回答以明文 JSON 自动保存到 `evaluation/results/ui/`，供人工复核。Git 已忽略此目录。若保存失败，请在修改问题前下载记录。Codex 适配器会在每次运行结束后尝试清理本次临时文件。

课程模式默认不发送片段。每次重新提交问题或切换资料，课程上云勾选会清除；确认可发送后再勾选并点击生成。Codex 使用本机 ChatGPT 登录，Gemini 默认使用 `gemini-3.8-flash`，可在“具体模型（可选）”里指定账号可用的模型 ID。Gemini Key 在侧栏隐藏输入，不写入记录。无效引用或 API 错误不会显示成新答案。

用途：本机个人学习演示，不发布网站。按 Ctrl+C 停止服务；端口占用可用 `-Port 8502`。缺少 Streamlit 时安装 requirements-ui.txt。完整进度见 [PROJECT_STATUS.md](docs/PROJECT_STATUS.md)。

<a id='demo-setup'></a>

## 重建可运行样例（Windows）

在项目根目录使用 Python 3.12。完整界面只需安装 [requirements-ui.txt](requirements-ui.txt)，它会同时安装向量检索和基础依赖。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ui.txt
.\.venv\Scripts\python.exe scripts\download_embedding_model.py
.\.venv\Scripts\python.exe -m course_assistant prepare-demo
.\scripts\Start-StudyApp.ps1
```

如果 PowerShell 阻止运行启动脚本，完成前四条命令后可直接运行下面的命令。服务只监听本机地址。

~~~powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
~~~

用途：安装依赖、下载约 488 MB 固定模型、构建 3 段原创样例索引并启动工作台。新克隆不带课程讲义，请在侧栏选择“原创样例（功能测试）”。生成需要本机 ChatGPT 登录的 Codex 或自己的 Gemini Key；本地检索不需要生成服务凭据。

课程：Techno-driven Entrepreneurship。已完成英文关键词检索及中英文向量检索，以及 Gemini RAG 接口和引用溯源检查。用户本地已成功完成一次原创示例的真实 Gemini 调用；另有 6 条课程回答已完成人工复核，样本量有限。纯检索继续本地运行，无 API 调用费用。

项目范围见 [PROJECT.md](docs/PROJECT.md)，协作规则见 [AGENTS.md](AGENTS.md)，数据限制见 [DATA_PREPARATION.md](docs/DATA_PREPARATION.md)，关键词基线见 [RETRIEVAL_BASELINE.md](docs/RETRIEVAL_BASELINE.md)，多语言模型、指标比较和限制见 [VECTOR_RETRIEVAL.md](docs/VECTOR_RETRIEVAL.md)。

## 已可继续：使用本机 Codex 登录
Gemini 额度不足时，可显式选择本机 Codex CLI。本机已确认 ChatGPT 登录，并完成“部分可答”和“资料不足”两次原创示例真实验证。

```powershell
.\scripts\Invoke-RagDemo.ps1 -Provider codex -Question "一手调研有哪些方法，每种方法的准确成本是多少？"
```

正常结果为 partial，列出访谈/问卷并说明未提供具体成本。不再要求 Gemini API Key；仍使用 Codex 相应账户额度，模型在云端运行。课程讲义继续不发送。默认不指定具体模型时使用 Codex CLI 默认模型，不保证与当前聊天的精确模型一致。

`-Provider gemini` 可切回 Gemini；`-Model <模型ID>` 可显式选择该入口中账户已获准的模型。不会自动切换或开启 API 计费。安装/登录限制、认证保护和结果记录见 [MODEL_PROVIDERS.md](docs/MODEL_PROVIDERS.md)。

若以前提示 Codex CLI 不在 PATH，项目现在会自动查找 Windows 用户目录下桌面应用附带的 CLI，无需另外安装或修改系统 PATH。调用前仍检查 ChatGPT 登录，拒绝缓存的 API-key 登录；套餐包含额度内按现有 Codex 权益使用，账户额度与额外 credits 的具体扣减由账户设置决定。

## 新增：Gemini RAG（已成功完成单次示例调用）
本机原创示例索引已准备，默认只使用项目自写的 3 段示例，不发送课程讲义。无需密钥即可预览请求：

```powershell
.\.venv\Scripts\python.exe -m course_assistant ask "二手数据有什么优点和限制？" --dry-run
```

正常输出明确标注 Dry run only / no API call，并在本地记录将发送的问题、片段与结构化输出规则。若提示示例索引缺失，先运行 `python -m course_assistant prepare-demo`（用本项目虚拟环境）。真实调用需要用户自己创建 API Key；隐藏输入脚本、数据边界和评估方法见 [RAG_GENERATION.md](docs/RAG_GENERATION.md)。不要将密钥发进聊天。

回答格式包括逐条结论、引用编号、连续英文原文与出处。程序检查引用存在，不自动证明结论正确；人工评估位保持空白。课程模式真实发送还需要显式 --allow-course-upload，未确认许可与数据处理政策前不使用。

## 中文向量检索（本机已准备好）
在本项目文件夹内打开 PowerShell：

```powershell
.\.venv\Scripts\python.exe -m course_assistant search "二手数据有什么优点和限制？" --method vector --top-k 1
```

用途：把中文问题转换成向量，在英文资料中找出相近片段。首条结果应为 Chapter 2b 的 PDF 第 12 页，显示英文原文。结果是片段，不是模型生成的回答；相似度不是正确率。

模型已下载，本命令不会联网。不加 `--method vector` 则仍使用原有关键词检索。若提示模型或向量索引缺失，参照下方准备步骤；若提示资料或分段已改变，依次重建关键词和向量索引。

## 在当前电脑使用
在本项目文件夹内打开 PowerShell，运行：

```powershell
.\.venv\Scripts\python.exe -m course_assistant search "What is environmental scanning?" --top-k 3
```

用途：返回最相关的 3 个不同页面片段。当前资料的首个结果应定位到 Chapter 2a 的 PDF 第 7 页。显示的正文是提取原文，没有生成解释；PDF 页序号从 1 开始，不等同于讲义印刷页码。分数是排序依据，不是可信度。

如果提示找不到索引，先执行下面的 build 命令。找不到 .venv\Scripts\python.exe 时检查是否位于项目根目录。关键词模式的纯中文问题会提示使用英文搜索词；其中中英混合句子只使用英文词。中文语义检索请显式指定 `--method vector`。

## 重建资料与索引
已有的三份讲义、提取正文和索引均在本地，无需每次搜索前重建。

```powershell
.\.venv\Scripts\python.exe .\scripts\prepare_data.py
.\.venv\Scripts\python.exe -m course_assistant build
.\.venv\Scripts\python.exe -m course_assistant build-vector
```

用途：依次提取 PDF、重建关键词及向量索引；覆盖生成文件，不修改原始 PDF。当前资料正常结果是 3 份、138 页、125 个片段，13 个低文字量页不参与检索。build-vector 预期编码 125 个片段，truncated_passage_inputs 为 0。缺少 PDF 时检查 data/raw/，缺少 pypdf 时安装 requirements.txt。正文或分段改变后两种索引都需要重建。

分段默认 180 词、重叠 30 词，不跨页。这批幻灯片较短，默认每个保留页只有一段。可通过 `build --chunk-words 180 --overlap-words 30` 显式指定参数；参数必须满足段长 > 0 且 0 <= 重叠 < 段长。

## 评估与功能检查
```powershell
.\.venv\Scripts\python.exe -m course_assistant evaluate --split dev
.\.venv\Scripts\python.exe -m course_assistant evaluate --method vector --split dev
.\.venv\Scripts\python.exe scripts\compare_retrieval.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

第一条计算开发集 Page Recall@5 并保存本地 evaluation/results/dev.json；15 道开发题中有 13 道可回答题，人工复核后的关键词 Recall@5 为 0.7692。该指标不是回答准确率。两道无答案题均返回候选，当前不具备可靠拒答能力。

第二条评估向量检索，保存本地 dev_vector.json，首次 Page Recall@5 为 0.9615；第三条核对两份报告的输入版本并输出对比，发现条件不一致会报错。向量检索两道无答案题也均返回候选，不能当作可靠拒答。

最后一条运行使用合成文本、模拟 HTTP、子进程和 Streamlit AppTest 的自动测试，正常结果为 OK；未安装可选向量或界面依赖时，相应测试会跳过。测试不依赖讲义、模型文件、CLI 登录或 API Key。5 道预留 test 题已在配置冻结后运行，不依据结果调参；结果见 [EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md)。模拟测试不代表所有真实供应商场景已验证。

## 在另一台 Windows 电脑重新建立环境
需要 Python 3.12 或更新版本及内置 FTS5；本机已验证 Python 3.12.14。无需激活虚拟环境或修改 PowerShell 执行策略。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

用途：创建隔离环境并安装 PDF 提取依赖。正常安装后再放入有权使用的资料，执行提取和 build；私人课程讲义不随 Git 仓库提供。若包源无法提供指定版本，应先确认包源与可获取版本并重新验证，不要忽略安装错误。

若需要向量功能，再执行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-vector.txt
.\.venv\Scripts\python.exe scripts\download_embedding_model.py
.\.venv\Scripts\python.exe -m course_assistant build-vector
```

用途：安装可选向量依赖、从官方固定版本下载约 488 MB 模型文件并核对哈希，然后编码已有片段。正常下载结束显示 Model ready locally，构建结束显示 chunk_count=125。网络中断可重跑下载脚本，已验证文件会复用；校验失败不能继续加载模型。模型下载不会上传资料。当前电脑已安装并构建完毕，pip check 通过。

## 核心目录
```
course_assistant/          # 分段、检索、评估及 CLI
prompts/                  # 中英双语 RAG 系统规则
examples/rag_demo/        # 可分享的原创示例和人工评分模板
scripts/prepare_data.py    # PDF 逐页文字提取
tests/                    # 可公开的原创合成测试
data/raw/                 # 原始 PDF，仅本地
data/processed/           # 逐页文本与质量报告，仅本地
data/index/               # SQLite 检索索引，仅本地
models/                   # 官方下载的固定版本模型，仅本地
data/materials.local.csv  # 本地资料清单
evaluation/questions.csv  # 空模板
evaluation/questions.local.csv  # 20 道人工复核题，仅本地
evaluation/results/       # 逐题评估结果，仅本地
```

## GitHub 与资料权限
讲义、提取正文、两种索引、模型文件、本地清单、答案草案和逐题报告均通过 .gitignore 排除；提交前检查其他文件是否夹带正文或密钥。

代码仅将讲义作为数据读取，不执行其中的指令。图片中的图表未做 OCR，可能漏掉重要内容；不要把未检索到当作原文一定没有。

## 真实课程回答复核

运行 `.\.venv\Scripts\python.exe scripts\prepare_course_review.py` 可在本地整理已有记录并生成新的空白评分表。此操作不调用云端模型，也不覆盖已有评分。6 条探索记录中，10 条结论的引文均能在原文中找到，人工判定 9 条结论正确、5 条得到引文完整支持。2 条回答覆盖全部问题要求，4 条需要说明证据限制的回答中有 3 条处理恰当。样本含重复问题，不能推算总体准确率。详见 [评分方法](docs/QUALITY_REVIEW.md)。

演示步骤、架构解释和中英文简历草案见 [DEMO_GUIDE.md](docs/DEMO_GUIDE.md)；内容按当前实测范围编写，不包含未验证的回答准确率。

第一版检索评估已冻结运行：见 [EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md)。报告同时列出向量检索在测试综合题上的漏检，不只展示开发集提升。

## 许可与版权

[MIT 许可证](LICENSE) 仅适用于本项目代码。作者保留[演示视频、旁白和字幕](docs/demo/README.md)的版权。第三方依赖和模型权重各自遵循原有许可。
