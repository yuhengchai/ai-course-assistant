# 测试问题标注

questions.csv 是空模板。拿到真实课程资料后填写，不预填看似真实的答案和出处。

已根据三份讲义整理 questions.local.csv，共 20 道题（15 道开发题、5 道预留测试题）。用户已逐题复核参考答案要点与页码；Q007、Q011、Q015、Q016 采用修订文字。该文件仅保留本地，不上传 GitHub。

- question_id：稳定编号，例如 Q001。
- question：自然语言问题。
- question_type：single_passage（单段可答）、multi_passage（多段综合）、unanswerable（资料无答案）。
- expected_answer_points：依据资料标注的答案要点；无答案时写“应说明资料不足”。
- source_file：原始文件名，多份文件可用分号分隔。
- pdf_page_or_txt_paragraph：对应 PDF 页序号或 TXT 段落编号，多处位置须与文件对应；无答案问题留空。
- split：dev 或 test。建议首批 20 题分成 15 题开发、5 题预留测试，尽量让两组均覆盖三类问题。
- 本地题库额外包含 relevant_pages（JSON 数组，每项明确文件名与页序号）和 annotation_status（当前均为 reviewed）。人工核对针对这 20 道题；程序验证页码存在不能证明模型回答正确。

当前以页级标注评估。Page Recall@5 定义与审核后结果见 [EVALUATION_REPORT.md](../docs/EVALUATION_REPORT.md)：每题前 5 个不同结果页命中的标注页数除以全部标注页数，再对可回答题取平均。纯中文不支持题记零，无答案题单列不计 Recall。页命中不等于答案正确；20 题小样本不能支撑广泛质量结论。

运行 `python -m course_assistant evaluate --split dev` 生成本地 results/dev.json，其中保留失败案例、哈希、检索参数和逐题耗时。results/ 已排除 Git。默认只运行 dev；现已冻结方案并完成首次 test 比较，本地记录在 results/frozen_test_v1/，完整说明见 [EVALUATION_REPORT.md](../docs/EVALUATION_REPORT.md)；后续不能将这些题再称为未见过的新测试。

如果答案包含不适合公开的课程原文，可复制模板为 questions.local.csv 并在本地标注，不提交该文件。公开数据集需要另行核对分发权限。
