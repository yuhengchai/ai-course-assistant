# 项目演示与面试说明

## 当前可展示的项目

Techno-driven Entrepreneurship 课程学习助手：本地读取英文讲义，支持中文提问，先展示检索原文，再按用户选择调用云端模型生成中文解释，保留文件名、PDF 页序号和英文引文。

个人私人仓库：https://github.com/yuhengchai/ai-course-assistant 。演示在本机运行，不是公开托管网站。

## 约两分钟演示脚本

1. 展示资料来源为真实课程讲义、向量检索与生成入口。说明资料和索引在本机，生成需要显式确认发送片段。
2. 提问“二手数据有什么优点和限制？”，查找原文。展示相关文件、PDF 页序号与英文内容，再生成解释，对照结论与引文。确认每次查询的生成额度充足；也可用既有本地记录演示，须标明为历史运行结果。
3. 换成“什么是环境扫描，它有什么作用？”，展示原文换到了另一个章节，说明检索随问题变化。生成后对照定义和行业分析的具体应用。
4. 提问考试具体日期，展示模型明确说明当前片段不足。指出检索仍会返回候选：相似度排序不保证证据足够，最终回答不能据此编造日期。
5. 展示已有记录及评分表，说明引用溯源检查和人工正确性核对的区别，保留失败与限制。

录制时避免展示 API Key、账号授权信息、私人邮箱。课程讲义是否可出现在公开演示中需遵守资料权限；对外作品可使用仓库中的原创样例。

## 能准确说明的架构

PDF → pypdf 逐页文本 → 保留文件和页序号的分段 → SQLite FTS5 关键词索引 / multilingual-e5-small 本地向量索引 → Top-k 原文 → 用户确认 → Codex 或 Gemini → 结构化答案 → 引用编号与原文检查 → Streamlit 对照展示 → 本地记录及人工核对。

本批 138 页产生 125 个片段；向量检索使用余弦排序。当前规模无需额外部署向量数据库。生成模型不负责建立本地向量索引；检索结果是候选证据，不是答案。

## 简历描述草案

**中文：** 开发课程知识库与 RAG 学习助手，处理 3 份英文 PDF、共 138 页，使用 SQLite FTS5 与 multilingual-e5-small 支持关键词及跨语言语义检索；通过 Streamlit 展示带页码和英文引文的中文解释，接入 Codex / Gemini，并实现引用溯源检查、资料不足提示与本地评估记录。

**English:** Built a course-focused RAG study assistant over 138 pages from three English PDFs, combining SQLite FTS5 and multilingual-e5-small for keyword and cross-lingual semantic retrieval. Developed a Streamlit interface with page-level citations, Codex/Gemini generation, quote provenance checks, insufficient-evidence responses, and local evaluation records.

以上为功能描述，不宣称已完成大规模质量验证。AI 参与开发；作者应能解释代码、依赖和评估限制，不把代码生成本身冒充独立研究贡献。

## 目前可用的证据与限制

- 51 项自动测试通过，覆盖检索、供应商接口约束、界面交互与核对导出；功能测试数量不代表模型回答准确率。
- 开发集向量 Page Recall@5 为 0.9615，关键词为 0.7692；13 道可回答题的标注仍待人工复核，不作为已验证的简历提升数据。5 道预留 test 题现已运行：其中 3 道英文可回答题，关键词 Recall@5=1.0000、向量=0.8333；标注待复核，不能宣称向量普遍更优。详见 EVALUATION_REPORT.md。
- 已有真实课程 answered、partial、insufficient 三类运行记录。小量探索案例不能证明模型不会产生幻觉，也不是模型优劣比较。
- PDF 图片与部分表格未做 OCR。原文片段中有引文，不保证结论语义正确；这一项仍需人工核对。
- 个人电脑上的 Codex 登录入口用于个人演示，不能据此宣称可直接部署成多用户服务。

## 还需作者能回答的问题

为什么英文讲义能用中文检索？为什么相似度 0.8 不代表 80% 正确？检索不到和资料里没有答案有什么区别？如果原文不存在，程序如何处理引用？怎样通过同一组问题公平比较关键词与向量检索？
