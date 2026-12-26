"""Published course snapshot from EVALUATION_REPORT.md and QUALITY_REVIEW.md."""
import streamlit as st


def render_overview(t):
    st.title(t('从讲义到回答', 'From lecture notes to answers'))
    st.write(t('用中文或英文提问，沿着引文回到讲义原页。以下结果来自课程评估，与工作台的原创样例分开。',
               'Ask in Chinese or English and trace each quote to its page. These results come from a separate course evaluation.'))
    stages = [
        ('pypdf', t('3 份 PDF，138 页', '3 PDFs, 138 pages')),
        ('SQLite FTS5 · E5', t('本地检索 125 个片段', 'Search 125 local passages')),
        ('Codex / Gemini', t('经确认后生成解释', 'Generate with consent')),
        ('Streamlit', t('逐条对照结论和原文', 'Compare claims and quotes')),
    ]
    st.markdown('<div class="pipeline">' + ''.join(
        f'<div><strong>{tool}</strong><br>{detail}</div>' for tool, detail in stages
    ) + '</div>', unsafe_allow_html=True)

    st.subheader(t('检索找到了多少参考页？', 'How many reference pages did retrieval find?'))
    st.caption(t('20 道题已人工复核。每题取前 5 个不同页面，计算命中的参考页比例，再对可回答题取平均。4 道无答案题单独记录。',
                 '20 questions reviewed. Macro Page Recall@5 averages the fraction of reference pages found in the top five distinct pages per answerable question. Four unanswerable questions are excluded.'))
    groups = [
        (t('开发集 · 13 道可回答题', 'Development · 13 answerable'), 76.92, 96.15),
        (t('预留测试集 · 3 道可回答题', 'Held-out test · 3 answerable'), 100, 83.33),
    ]
    plots = []
    for title, keyword, vector in groups:
        rows = ''
        for label, score, color in [(t('关键词', 'Keyword'), keyword, '#41629a'),
                                     (t('向量', 'Vector'), vector, '#087871')]:
            rows += (f'<div class="recall-row">{label}<div class="rail">'
                     f'<div style="background:{color};width:{score}%"></div></div>'
                     f'<b>{score:.2f}%</b></div>')
        plots.append(f'<div><strong>{title}</strong>{rows}</div>')
    st.markdown('<div class="recall">' + ''.join(plots) + '</div>', unsafe_allow_html=True)
    st.write(t('向量检索在开发集领先。预留测试的 3 道可回答题均为英文，其中一道综合题的两个参考页，向量只找到一页，关键词找全了两页。',
               'Vector search led on the development set. All three answerable test questions were in English. On one multi-page question, vector search found one of two required pages. Keyword search found both.'))

    st.subheader(t('引文能否支持结论？', 'Do the quotes support the claims?'))
    st.caption(t('人工检查了 6 条课程回答，共 10 条结论。样本包含重复问题，无法推算总体准确率。',
                 'Manual review of 10 claims across 6 course responses. Repeated questions limit what these results tell us about overall accuracy.'))
    scores = [
        ('9/10', t('结论正确', 'Correct claims')),
        ('5/10', t('引文完整支持结论', 'Fully supported claims')),
        ('2/6', t('回答覆盖全部要求', 'Complete answers')),
        ('3/4', t('恰当说明证据不足', 'Appropriate handling of gaps')),
    ]
    st.markdown('<div class="review-scores">' + ''.join(
        f'<div><strong>{value}</strong>{label}</div>' for value, label in scores
    ) + '</div>', unsafe_allow_html=True)
    st.caption(t('后两项按回答计。4 条需要说明限制的回答包括两次部分回答、一次拒答和一次过度肯定的回答。拒答可以恰当，同时没有给出所问的日期。',
                 'The last two measures count responses. Four needed a caveat, including two partial answers, one refusal and one overconfident answer. A justified refusal can still leave a date unanswered.'))
    st.info(t('10 条结论的引文都能在原文找到，但只有 5 条得到完整支持。逐字匹配无法排除模型幻觉。',
              'All 10 claims had traceable quotes. Only 5 were fully supported. A matching quote can still accompany a hallucination.'))
    with st.expander(t('失败案例与修订 · 环境扫描', 'Failure analysis · Environmental scanning')):
        st.write(t('原回答用竞争分析的局部作用解释整个环境扫描，误判为已完整回答。修订生成规则后，用同一问题和相同片段复测，模型只说明有依据的定义和直接用途，并标出未覆盖的范围。单次复测无法证明普遍改善。',
                   'The original answer generalized the benefits of competitive analysis to environmental scanning. After a prompt revision, the same question and evidence produced a partial answer that explained the definition and identified missing evidence. One rerun cannot establish a general improvement.'))
        st.write(t('当前提取流程未使用 OCR，图表中的文字可能遗漏。', 'The extraction pipeline lacks OCR and may miss text in figures.'))
