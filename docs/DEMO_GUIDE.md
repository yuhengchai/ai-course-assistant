# 项目演示与面试说明

[演示视频](demo/AI_Course_Assistant_Demo_EN.mp4?raw=true) · [英文字幕](demo/AI_Course_Assistant_Demo_EN.srt)

## 当前可展示的项目

Techno-driven Entrepreneurship 课程学习助手：本地读取英文讲义，支持中文提问，先展示检索原文，再按用户选择调用云端模型生成中文解释，保留文件名、PDF 页序号和英文引文。

演示在本机运行，不是公开托管的网站。

## 英文录制稿

侧栏选 English → Study desk → Original demo notes → Vector (Chinese & English)，将 Passages to retrieve 设为 1。保留中文问题，展示跨语言检索。每题先点 Find evidence，再点 Generate from evidence。切换语言不会翻译已有回答。以下旁白需与实际结果一致。

**Opening**

“I built a study assistant that lets me ask questions in Chinese and check the answers against English notes. For this demo, I’m using three short passages I wrote myself.”

**Answered · 二手数据有什么优点和限制？**

“Here I’m asking about the benefits and limitations of secondary data. Search runs locally. I can read the passage before I send it to the model. Now I’ll generate an explanation and check each claim against its quote.”

**Partially answered · 一手调研有哪些方法，每种方法的准确成本是多少？**

“This question has two parts. The notes mention interviews and surveys, but give no prices. The assistant lists the methods and explains why it can’t give me an exact cost.”

**Insufficient evidence · 期末考试具体是哪一天？**

“Search still returns a passage when I ask for the exam date. The passage has no schedule, so the assistant leaves the date unanswered.”

**Project overview**

“I evaluated retrieval separately from answer quality using course material. I reviewed 20 search questions and six responses. All ten claims had traceable quotes, but only five were fully supported. In one case, the model confused a specific method with a broader concept. I revised the instructions and checked the same example again. These results come from a small sample with repeated questions.”

## 约两分钟公开演示脚本

1. 在侧栏选“原创样例（功能测试）”和“向量检索（支持中文）”。将“显示多少个原文片段”调到 1，方便看清三次检索的首条结果。先确认页面显示“原创测试样例”再开始录制。
2. 提问“二手数据有什么优点和限制？”，先查原文，再生成解释。展示示例段落出处和原文，说明用户能检查回答依据；此例是功能演示，不是模型质量评测。
3. 问“一手调研有哪些方法，每种方法的准确成本是多少？”，展示 partial 回答：讲义样例提到访谈和问卷，但没有列出具体成本。解释系统应说清楚资料边界，不补造数字。
4. 问“期末考试具体是哪一天？”，展示 insufficient 回答。指出检索仍会返回候选，相似度排序不代表资料足以回答。
5. 最后用一句话说明评估结果：20 道检索题已人工复核；6 条探索性回答记录正确性 9/10、引用支持度 5/10、覆盖度 2/6；4 条适用的部分回答/拒答中 3 条恰当。样本有重复，不能代表总体准确率。

录制时避免展示 API Key、账号授权信息和私人邮箱。公开视频只使用仓库中的原创样例，不展示课程讲义、课程原文、私人问答记录或真实账号信息。

## 能准确说明的架构

PDF → pypdf 逐页文本 → 保留文件和页序号的分段 → SQLite FTS5 关键词索引 / multilingual-e5-small 本地向量索引 → Top-k 原文 → 用户确认 → Codex 或 Gemini → 结构化答案 → 引用编号与原文检查 → Streamlit 对照展示 → 本地记录及人工核对。

本批 138 页产生 125 个片段；向量检索使用余弦排序。当前规模无需额外部署向量数据库。生成模型不负责建立本地向量索引；检索结果是候选证据，不是答案。

## 简历描述草案

**中文：** 开发课程知识库与 RAG 学习助手，处理 3 份英文 PDF、共 138 页，使用 SQLite FTS5 与 multilingual-e5-small 支持关键词及跨语言语义检索；通过 Streamlit 展示带页码和英文引文的中文解释，接入 Codex / Gemini，并实现引用溯源检查、资料不足提示与本地评估记录。

**English:** Built a course-focused RAG study assistant over 138 pages from three English PDFs, combining SQLite FTS5 and multilingual-e5-small for keyword and cross-lingual semantic retrieval. Developed a Streamlit interface with page-level citations, Codex/Gemini generation, quote provenance checks, insufficient-evidence responses, and local evaluation records.

以上为功能描述，不宣称已完成大规模质量验证。AI 参与开发；作者应能解释代码、依赖和评估限制，不把代码生成本身冒充独立研究贡献。

## 目前可用的证据与限制

- 双语界面改版前重跑的 51 项自动测试全部通过。测试覆盖检索、接口约束、界面交互与核对导出。真实云端生成结果需在演示时另行核对。
- 20 道检索题及相关页已人工复核。开发集向量 Page Recall@5 为 0.9615，关键词为 0.7692；5 道预留 test 题中 3 道可回答，关键词 Recall@5=1.0000、向量=0.8333。样本很小且 test 结果相反，不能宣称向量普遍更优或把检索指标说成回答准确率。详见 [EVALUATION_REPORT.md](EVALUATION_REPORT.md)。
- 已有真实课程 answered、partial、insufficient 三类运行记录。6 条探索记录的正确性为 9/10、引用支持度 5/10、覆盖度 2/6；题目有重复，不能证明模型不会产生幻觉，也不是模型优劣比较。
- PDF 图片与部分表格未做 OCR，可能漏掉图片文字。引用存在不保证结论语义正确；现有 6 条回答做过人工评分，但不能保证后续回答都正确。
- 个人电脑上的 Codex 登录入口用于个人演示，不能据此宣称可直接部署成多用户服务。

## 还需作者能回答的问题

为什么英文讲义能用中文检索？为什么相似度 0.8 不代表 80% 正确？检索不到和资料里没有答案有什么区别？如果原文不存在，程序如何处理引用？怎样通过同一组问题公平比较关键词与向量检索？

## 可直接朗读的演示稿（中文，约两分钟，不含模型等待）

画面：工作台首页与资料来源。

“这是一个课程资料 RAG 助手。今天我用三段自写的英文笔记演示。先用中文提问，在本机查找原文。点击生成后，系统会把问题和检索到的片段发给所选的云端模型。”

画面：提问“二手数据有什么优点和限制？”，点“查找原文”。停留在 handbook.txt 示例段落 1，再点“根据这些原文生成解释”。原创样例无需勾选课程授权。

“右边是实际检索到的英文样例原文和段落出处。左边的中文解释逐条引用这些内容。相似度分数用于排序，不代表正确概率；引用存在也不自动证明结论正确。”

画面：提问“一手调研有哪些方法，每种方法的准确成本是多少？”，重新查找原文，展示示例段落 2，再生成解释。预期显示“只能回答一部分”。

“再问一手调研有哪些方法和具体成本。样例提到访谈、问卷，但没给成本，所以系统标为 partial 并说明限制，不编造具体数字。”

画面：提问“期末考试具体是哪一天？”，展示示例段落 3，再生成解释。预期显示“当前片段不足”。三题均以实际输出为准。

“再问样例资料里没有的考试日期，系统说明资料不足。检索仍会返回候选，所以有检索结果不等于能够回答。”

画面：切到“项目进度”，说明以下数字来自单独的课程评估。

“我分开评估检索和回答，并保留漏检及范围错误案例。20 道检索题已人工复核；6 条探索记录的正确性为 9/10，引用支持度为 5/10，覆盖度为 2/6；4 条适用的部分回答或拒答中有 3 条恰当。题目有重复，不能当作总体准确率。项目使用 Python、SQLite、multilingual-e5-small 和 Streamlit，支持 Codex 和 Gemini 生成入口。”

录制中如需等待模型，可正常停顿；剪掉等待时应标明等待片段已剪辑，不将视频时长当作真实响应时间。使用历史记录则标注为历史运行，不能模拟实时生成。

## Windows 11 录制

建议使用系统自带的截图工具，不需要另购录屏软件。打开工作台后按 Win+Shift+R，框选浏览器里的项目区域，点击开始；完成后停止并保存视频。快捷键无效时，在开始菜单打开“截图工具”，选择录制、新建。按需打开麦克风；不录声音也可先完成画面录制。

官方操作参考：https://support.microsoft.com/en-au/windows/apps/use-snipping-tool-to-capture-screenshots 。先保存为本地草稿，不自动上传视频或公开课程资料。检查文字清晰、选区完整、录制成功后再决定是否剪辑和对外展示。
