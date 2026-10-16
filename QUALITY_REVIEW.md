# 回答质量核对

检索找到原文、引用确实存在、结论受到支持，是三个不同的检查。质量评估分别记录，不将引用通过率写成回答准确率。

参考 Ragas 的 Faithfulness 方法逐条检查结论能否从检索上下文推得：https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/ 。当前采用本地人工评分表，不引入 Ragas 或额外评判模型，避免为少量案例增加依赖、费用和自动评分的不确定性。

## 生成核对材料

```powershell
.\.venv\Scripts\python.exe scripts\prepare_course_review.py
```

用途：整理界面已经生成并保存的真实课程回答，与当前提取文本交叉检查。不会联网或生成新答案，也不读取预留 test 题。正常输出记录数、逐条引用检查数以及报告路径；没有课程记录时会报错，需先在界面完成一次用户许可的课程回答。

每次创建独立目录 evaluation/results/course_review/时间戳_编号，包含 report.md、review.csv 与 summary.json，不覆盖已有人工评分。报告与课程内容仅留在本机，通过 .gitignore 排除。

CSV 中 1=通过、0=未通过、空白=未核对、不适用填 NA；填写 reviewer 与 review_notes。四项人工检查分别是：

- answer_correctness：结论是否正确，是否引入原文没有的信息。
- citation_entailment：引文是否支持整条结论，而不只是包含几个相关词。
- coverage：问题中的主要要求是否被回答；记录级判断可填同一记录第一行，其余填 NA。
- abstention_appropriate：拒答或部分回答是否合理；先检查当前片段，再检查资料是否有遗漏，记录级判断同上。

## 当前证据及限制

本机已有 6 条用户操作产生的课程记录：模型自报 3 条 answered、2 条 partial、1 条 insufficient，共 10 条结论。导出时 10 条结论的引用均通过本地文本溯源检查。用户已确认首条记录两项结论正确，其余评分待完成，不能据此宣称总体回答准确率。

这批问题覆盖数据调研、环境扫描与资料外的考试日期，仍存在重复，属于探索性记录，不是独立评估集。真实课程考试日期 insufficient 场景已观察到合理拒答；跨章节综合问题、图表遗漏和完整人工标注仍需检查。原文提取没有 OCR，文本检查不能验证图像内容。

一个需关注的边界：从资料中的“有效性存疑”进一步推到“准确性需要审慎判断”，是模型的解释推论；人工核对时应检查概念是否被混用，不能只因原文含有 validity 就自动判通过。
