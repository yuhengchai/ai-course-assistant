# AI 课程学习助手

## 目标
从一门课程的资料中查找知识，提供带出处的解释。通过开发理解检索与 RAG，并形成可复现、可演示的简历项目。

## 当前状态
- 课程：Techno-driven Entrepreneurship；英文资料，目标支持中文提问和解释、英文原文引用。跨语言效果尚待评估。
- 首批资料：Chapter 1 Entrepreneurial Revolution（42 页）、Chapter 2a Environmental Assessment（46 页）、Chapter 2b Marketing Research（50 页），共 138 页。
- 已完成：项目准备文档；本地资料接收、逐页文字提取与初步质量检查；20 道检索评估题及相关页人工复核，Q007/Q011/Q015/Q016 采用修订要点。
- 环境：基于可用的 Python 3.12.14 建立项目独立 .venv，已离线安装 pypdf 6.10.0，依赖检查通过。
- 已完成逐页分段、FTS5/BM25 英文关键词检索、文件名与 PDF 页序号展示、开发集评估 CLI 和 8 项功能测试。
- 首次开发集 Page Recall@5 为 0.7692（13 道可回答题）；人工复核后用相同相关页标签重算，结果不变。5 道预留测试题已运行，详见 [EVALUATION_REPORT.md](EVALUATION_REPORT.md) 和 [RETRIEVAL_BASELINE.md](RETRIEVAL_BASELINE.md)。
- 已加入本地 multilingual-e5-small ONNX 多语言向量检索，复用同一批 125 个片段；16 项功能测试通过。
- 相同开发题上的向量 Page Recall@5 为 0.9615，12/13 道可回答题找全标注页；预留测试集向量 Recall 为 0.8333，低于关键词的 1.0000。题量小且指标不代表回答准确率，详见 [EVALUATION_REPORT.md](EVALUATION_REPORT.md) 和 [VECTOR_RETRIEVAL.md](VECTOR_RETRIEVAL.md)。
- 已实现 Gemini 生成接口、双语系统规则、结构化答案、引用编号与原文溯源检查，并准备独立原创示例及人工评估流程。
- 当前 51 项自动测试通过，包含界面交互测试。支持 Gemini / Codex 生成入口；Codex 已真实完成原创示例 partial 与 insufficient 场景。见 [MODEL_PROVIDERS.md](MODEL_PROVIDERS.md)。
- 本地 Streamlit 工作台及进度页已完成；真实课程 UI 检索核对到 Chapter 2b PDF 第 12 页，零云端调用。页面和健康接口 HTTP 200，用户截图已确认主要流程显示。剩余事项见 [PROJECT_STATUS.md](PROJECT_STATUS.md)。
- Gemini 仍保留；此前遇到每日 20 次限额。模型/供应商不自动切换，未完成系统性生成质量或模型优劣对比。
- 当前引用检查不验证结论是否被引文语义支持；资料无答案时检索仍可能返回不相关候选。

## GitHub 交付约定
- 仓库只包含应用代码、合成测试和项目说明。
- 课程讲义、提取正文、索引、本地答案标注、个人记录、模型文件与密钥不上传。
- 发布前核对 Git 跟踪文件及历史；公开仓库不代表课程资料可分发。

## 第一版范围
- 单用户、本地运行，只覆盖一门课程。
- 先支持 UTF-8 TXT 和可提取文字的 PDF。
- 第一阶段只检索并显示原文；通过评估后再加入大模型回答。
- PDF 引用保留文件名和 PDF 页序号（从 1 开始），与印刷页码区分；TXT 使用段落位置。
- RAG 阶段：回答展示引用，证据不足时说明限制。

## 暂不实现
登录、付费、多用户、扫描件 OCR、复杂公式识别、Agent 自动执行任务、模型微调。

## 资料与评估
- 首批 5～10 份有权使用的资料，优先选择本人熟悉的课程。
- 先编写 20 道问题，记录答案要点与对应出处。
- 覆盖单段可答、多段综合、资料无答案三种情况。
- 调参用开发集，最终比较使用预留测试集；不根据测试结果反复调参。
- 后续比较关键词检索与向量检索。可回答问题记录 Recall@5，另外记录响应延迟；无答案问题单独评估。
- Recall@5 定义及标注粒度在实现评估前固定；不为无答案问题计算该指标。
- 失败案例必须保留，不虚构提升或项目成果。

## 实施顺序
1. 确定课程、整理资料、标注首批问题。
2. 检查 Python 环境，建立独立虚拟环境，编写读取与分段功能。
3. 实现关键词检索，显示原文和出处。
4. 加入向量检索，完成固定问题集对比及误差分析。
5. 接入大模型，评估回答正确性、引用支持度和资料不足时的表现。
6. 制作界面、运行说明、演示视频和依据实测结果编写的简历描述。

## 成本与依赖
- 起步采用本地检索，不需要 LLM API。
- 接入收费服务前确定预算；不预先安装框架、数据库或插件。
- 使用第三方代码、模型与数据前核对对应许可证；Python 包许可证不代表模型权重或数据许可证。
- 原始课程资料默认不提交 Git；发布时仅提供允许分发的样例及获取说明。

## 完成标准
- 新环境按 README 可启动。
- 有可重复运行的评估脚本、实测指标和失败案例。
- 引用可定位到原文。
- 有演示与架构说明，作者能解释及修改主要模块。

## 已核查的复用资源
- Sentence Transformers 语义搜索官方示例：https://www.sbert.net/examples/sentence_transformer/applications/semantic-search/README.html
- 官方检索与重排序示例：https://sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html
- BEIR 检索评估工具：https://github.com/beir-cellar/beir

以上为初始规划参考。实际已使用 multilingual-e5-small 官方 ONNX 权重、SQLite FTS5、Streamlit 与官方生成入口，未将 BEIR 引入项目依赖。采用本课程标注问题评估，不引入额外基础设施。
