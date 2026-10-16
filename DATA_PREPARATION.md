# 本地资料准备记录

日期：2026-10-16。课程：Techno-driven Entrepreneurship。

## 接收结果
| 章节 | PDF 页数 |
|---|---:|
| Chapter 1 Entrepreneurial Revolution | 42 |
| Chapter 2a Environmental Assessment | 46 |
| Chapter 2b Marketing Research | 50 |
| 合计 | 138 |

原始文件保存在 data/raw/；复制后与来源文件进行 SHA-256 校验。源文件未改动。

scripts/prepare_data.py 使用 pypdf 逐页读取，生成本地 data/processed/pages.jsonl 和 extraction_report.json。每条记录保存文件名、原件 SHA-256、从 1 开始的 PDF 页序号和提取正文。未做 OCR，未调用外部模型。

## 质量限制
- 以归一化后少于 65 个字符为启发式标记，13 页被标为低文字量，其中包含正常封面和结束页，不能将其全部视为失败。
- 抽查 Chapter 2a 第 10 页：图中有环境类别，文字提取仅得到标题，证明存在遗漏。
- 抽查 Chapter 2b 第 36 页：消费者分类表格位于图片中，提取结果主要是标题和来源，且不触发低文字量规则。文字数量不能证明图表被完整读取。
- 部分幻灯片的多栏文本可能按不理想顺序提取；原文保留供复核，不静默补全图表。
- 第一版聚焦可提取正文。涉及图片表格的问题暂不纳入可回答题；日后可单独评估 OCR。
- 讲义中可能存在简化、旧数据或不严谨表述。项目应说明“根据提供资料”，不能把课程材料当作实时事实核查来源。

## 初步评估材料
evaluation/questions.local.csv：20 道 AI 辅助标注草案，15 道 dev、5 道 test；12 道单段题、4 道多段题、4 道无答案题。包含中文和英文问题，用于后续观察跨语言检索效果。

问题与答案依据可提取正文编写，状态统一为 ai_draft_pending_review。页码对应关系已作程序检查，答案语义仍需人工复核；当前没有检索或生成指标。20 题是起步样本，不支持广泛性能结论。

## GitHub
用户要求首次仓库为 private，检查后再决定公开；当前尚未建库或推送。本地原始资料、提取正文、索引及答案草案均排除在 Git 之外。资料清单包含课程文件名，保存为 materials.local.csv；可提交的 materials.csv 只保留空模板。

## 下一开发单元
在独立虚拟环境中完成分段和关键词检索，输入英文问题后返回原文与 PDF 页序号。之后再实现并评估跨语言向量检索及 RAG 回答。
