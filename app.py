"""Personal local Streamlit study workspace. Run with scripts/Start-StudyApp.ps1."""
import json
from pathlib import Path
import sqlite3
import threading

import streamlit as st

from course_assistant.overview import render_overview
from course_assistant.rag import DEFAULT_MODEL
from course_assistant.app_service import StudyService

PROJECT = Path(__file__).resolve().parent
st.set_page_config(page_title='Study desk | 课程学习工作台', layout='wide', initial_sidebar_state='expanded')
st.markdown('''<style>
.stApp {background:#F5F8FC;color:#18334B;font-family:Aptos,"Microsoft YaHei",sans-serif}
h1,h2,h3 {color:#18334B;letter-spacing:-.025em}
[data-testid="stSidebar"] {background:#EAF0F6;border-right:1px solid #DCE5EC}
[data-testid="stMainBlockContainer"] {max-width:1200px;padding:4.5rem clamp(1rem,4vw,4rem) 3rem;container-type:inline-size}
.stButton>button {border-radius:7px}
.stTextArea textarea {background:white;line-height:1.7}
.source-label {display:inline-block;background:#e1f0f1;color:#075e65;border-radius:4px;padding:.3rem .7rem}
.pipeline,.review-scores,.recall {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));font-size:.94rem;line-height:1.45}
.pipeline {background:#18334b;color:#e0f2f6;border-radius:10px;overflow:hidden}
.pipeline>div {padding:1rem;border-left:1px solid #456077}
.pipeline strong {color:white}
.recall {grid-template-columns:1fr 1fr;gap:2rem;padding:1.1rem;background:white;border:1px solid #d4e1eb;border-radius:10px}
.recall-row {display:grid;grid-template-columns:4.3rem 1fr 4.7rem;align-items:center;gap:.5rem;margin-top:.65rem}
.recall-row b {text-align:right;font-variant-numeric:tabular-nums}
.rail,.rail div {height:.72rem;border-radius:3px;background:#eaf0f6}
.review-scores {gap:.65rem}
.review-scores>div {background:#e2f1f1;padding:.8rem 1rem;border-radius:8px;color:#124b52}
.review-scores strong {display:block;font-size:1.85rem;line-height:1.2;font-variant-numeric:tabular-nums}
@container (max-width:760px){
.pipeline,.review-scores {grid-template-columns:1fr 1fr}
.recall {grid-template-columns:1fr;gap:1.3rem}
[data-testid="stHorizontalBlock"] {flex-direction:column;gap:1rem}
[data-testid="stColumn"] {width:100%!important;flex:auto!important}
h1 {font-size:1.95rem}
}
@container (max-width:380px){
.pipeline,.review-scores {grid-template-columns:1fr}
.recall-row {font-size:.8rem;gap:.2rem;grid-template-columns:3.5rem 1fr 3.9rem}
}
</style>''', unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def local_encoder(model_directory, signature):
    from course_assistant.vector import E5Encoder
    return E5Encoder(Path(model_directory)), threading.Lock()


def encoder_factory():
    root = PROJECT / 'models/multilingual-e5-small'
    files = [root / 'onnx/model.onnx', root / 'tokenizer.json']
    try:
        stats = [path.stat() for path in files]
    except FileNotFoundError:
        raise ValueError(t('缺少本地向量模型，请先运行 python scripts/download_embedding_model.py。',
                           'Local embedding model missing. Run python scripts/download_embedding_model.py.')) from None
    signature = tuple((item.st_size, item.st_mtime_ns) for item in stats)
    return local_encoder(str(root), signature)


service = StudyService(PROJECT, encoder_factory)


def reset_cloud_consent():
    st.session_state['course_cloud_consent'] = False


def reset_question_results():
    reset_cloud_consent()
    st.session_state.pop('retrieval', None)
    st.session_state.pop('generated', None)
    st.session_state['question_edited'] = True


with st.sidebar:
    english = st.radio('界面语言 / Language', ['中文', 'English'], horizontal=True, key='language',
                       on_change=reset_cloud_consent) == 'English'


def t(zh, en):
    return en if english else zh


def options(*pairs):
    labels = dict(pairs)
    return lambda value: t(value, labels[value])


with st.sidebar:
    st.title(t('课程学习工作台', 'Study workspace'))
    section = st.radio(t('打开页面', 'Page'), ['学习工作台', '项目进度'], key='page',
                       format_func=options(('学习工作台', 'Study desk'), ('项目进度', 'Project overview')))
    st.divider()
    sources = [('课程讲义（真实资料）', 'Course PDFs'), ('原创样例（功能测试）', 'Original demo notes')]
    source_label = st.radio(t('资料来源', 'Source'), list(dict(sources)), key='source',
                            format_func=options(*sources), on_change=reset_cloud_consent)
    source = 'course' if source_label == sources[0][0] else 'demo'
    pdf_count = len(list((PROJECT / 'data/raw').glob('*.pdf')))
    st.caption(t(f'本机有 {pdf_count} 份 PDF。原创样例含 3 段笔记，独立检索。',
                 f'{pdf_count} local PDFs. The three demo passages have a separate index.'))
    methods = [('向量检索（支持中文）', 'Vector (Chinese & English)'), ('关键词检索（英文）', 'Keyword (English)')]
    method_label = st.selectbox(t('查找方式', 'Search method'), list(dict(methods)), key='retrieval_method',
                                format_func=options(*methods), on_change=reset_cloud_consent)
    method = 'vector' if method_label == methods[0][0] else 'keyword'
    top_k = st.slider(t('显示多少个原文片段', 'Passages to retrieve'), 1, 5, 3, key='top_k',
                      on_change=reset_cloud_consent)
    st.divider()
    providers = [('Codex（ChatGPT 登录）', 'Codex (ChatGPT login)'), ('Gemini API', 'Gemini API')]
    provider_label = st.selectbox(t('生成解释使用', 'Answer provider'), list(dict(providers)), key='provider',
                                  format_func=options(*providers), on_change=reset_cloud_consent)
    provider = 'codex' if provider_label == providers[0][0] else 'gemini'
    st.caption(t('生成解释时会把问题和检索片段发送到云端，使用对应账户额度。',
                 'Generating an answer sends the question and excerpts to the provider and uses your account quota.'))
    with st.expander(t('具体模型（可选）', 'Model (optional)')):
        model = st.text_input(t('模型 ID', 'Model ID'), key='model_id', on_change=reset_cloud_consent,
                              placeholder=DEFAULT_MODEL if provider == 'gemini' else t('留空使用默认模型', 'Leave blank for default'))
    api_key = None
    if provider == 'gemini':
        api_key = st.text_input('Gemini API Key', type='password', key='gemini_key', on_change=reset_cloud_consent)
        st.caption(t('仅在当前会话使用，不写入项目文件。', 'Used only in this session.'))
    allow_upload = False
    if source == 'course':
        allow_upload = st.checkbox(t('我确认可将本次检索的课程片段发送给所选云端模型',
                                     'I approve sending these course excerpts to the selected provider.'),
                                   key='course_cloud_consent')
        st.caption(t('不勾选时仍可在本地检索、查看原文。', 'Local search works without consent.'))

if section == '项目进度':
    render_overview(t)
    st.stop()

context = (source, method, top_k)
if st.session_state.get('result_context') != context:
    st.session_state.pop('retrieval', None)
    st.session_state.pop('generated', None)
    st.session_state['result_context'] = context

source_name = t('真实课程讲义', 'Course PDFs') if source == 'course' else t('原创测试样例', 'Original demo notes')
st.markdown(f'<span class="source-label">{source_name}</span>', unsafe_allow_html=True)
st.title(t('读懂课程，先看依据。', 'Start with the evidence'))
st.write(t('先在本机查找原文，再选择是否生成解释。', 'Search locally, then decide whether to generate an explanation.'))
default_question = t('二手数据有什么优点和限制？', 'What are the benefits and limitations of secondary data?')
# Localize only the untouched example. Keep the wording tied to existing evidence.
if 'question' not in st.session_state:
    st.session_state['question_edited'] = False
    st.session_state['question'] = st.session_state.get('retrieval', {}).get('question', default_question)
elif (not st.session_state.get('question_edited') and not st.session_state.get('retrieval') and
      st.session_state['question'] == st.session_state.get('previous_default') != default_question):
    st.session_state['question'] = default_question
st.session_state['previous_default'] = default_question

with st.container(border=True):
    question = st.text_area(t('你想弄懂什么？', 'What would you like to understand?'), max_chars=2000,
        key='question', height=95, on_change=reset_question_results)
    st.caption(t('修改问题后，请点击“查找原文”重新检索，再生成解释。同一主题可能重复引用同一页。', 'Search again after editing your question. Related questions may share sources.'))
    search_clicked = st.button(t('查找原文', 'Find evidence'), key='search_evidence', type='primary', on_click=reset_cloud_consent)

if search_clicked:
    st.session_state.pop('generated', None)
    try:
        with st.spinner(t('正在本地查找相关片段…', 'Searching locally…')):
            hits = service.retrieve(question, source, method, top_k)
        st.session_state['retrieval'] = {'question': question, 'source': source, 'method': method, 'top_k': top_k, 'hits': hits}
    except (ValueError, OSError, KeyError, sqlite3.Error) as exc:
        st.session_state.pop('retrieval', None)
        st.error(t('检索没有完成：', 'Search failed. ') + str(exc))

retrieval = st.session_state.get('retrieval')
left, right = st.columns([1, 1.05], gap='large')
with left:
    st.subheader(t('基于原文解释', 'Explanation'))
    if not retrieval:
        st.info(t('先点击“查找原文”。这一步不会调用生成模型。', 'Select Find evidence to search locally.'))
    else:
        st.caption(t('本次问题：', 'Question · ') + retrieval['question'])
        can_generate = bool(retrieval['hits']) and (source == 'demo' or allow_upload)
        st.caption(t('生成后会在本机 evaluation/results/ui/ 自动保存问题、回答和原文片段。',
                     'The app automatically saves questions, answers and excerpts locally in evaluation/results/ui/.'))
        generate_clicked = st.button(t('根据这些原文生成解释', 'Generate from evidence'), key='generate_answer', type='primary', disabled=not can_generate)
        if source == 'course' and not allow_upload:
            st.caption(t('课程模式默认只检索。需要解释时，在侧栏确认本次片段可发送到云端。', 'Approve sharing these excerpts in the sidebar to enable generation.'))
        if generate_clicked:
            st.session_state.pop('generated', None)
            try:
                if provider == 'gemini' and not api_key:
                    raise ValueError(t('请在侧栏输入本地使用的 Gemini API Key，或选择 Codex。', 'Enter your Gemini API key in the sidebar or select Codex.'))
                with st.spinner(t('正在根据原文生成解释，请等待完成…', 'Generating from the retrieved passages…')):
                    result = service.generate(retrieval['question'], retrieval['hits'], source, provider,
                        model=model.strip() or None, allow_course_upload=allow_upload, api_key=api_key, english=english)
                st.session_state['generated'] = result
                st.session_state['answer_english'] = english
            except (ValueError, OSError, KeyError, sqlite3.Error) as exc:
                st.error(t('生成没有完成：', 'Generation failed. ') + str(exc))
                st.caption(t('本次未得到可核对的新答案。不会自动重试或切换模型。', 'No new answer. Check your settings before retrying.'))
        result = st.session_state.get('generated')
        if result:
            if result.get('local_save_failed'):
                st.warning(t('回答已生成，但自动保存失败。请在离开前下载本次核对记录，无需重新生成。',
                             'Answer ready, but local autosave failed. Download the record before leaving. No need to regenerate.'))
            if english != st.session_state.get('answer_english', english):
                st.caption(t('下方保留上次回答。重新生成可使用中文。', 'Previous answer shown. Generate again for English.'))
            answer = result['answer']
            labels = {'answered': t('片段足够回答', 'Answered'), 'partial': t('只能回答一部分', 'Partially answered'), 'insufficient': t('当前片段不足', 'Insufficient evidence')}
            st.info(labels[answer['status']])
            st.caption(t('本次生成入口：', 'Provider · ') + result['selected_provider'] + t('；模型：', ' / Model · ') + result['selected_model'])
            for statement in answer['statements']:
                st.write(statement['text'])
                for ref in statement['citations']:
                    loc = ref['location']
                    label = t('PDF 页序号', 'PDF page') if loc['kind'] == 'pdf_page' else t('示例段落', 'Demo paragraph')
                    st.caption(f"[{ref['source_id']}] {ref['source_file']} / {label} {loc['number']}")
                    st.text(ref['quote'])
                st.divider()
            if answer['limitations']:
                st.warning(answer['limitations'])
            if answer['statements']:
                st.caption(t('引文已匹配原文，请核对是否支持整条结论。', 'Quotes matched the source. Check whether each supports the full claim.'))
            st.download_button(t('保存本次核对记录', 'Download answer record'), data=json.dumps(result, ensure_ascii=False, indent=2),
                file_name='study_answer.json', mime='application/json', key='download_answer')
with right:
    st.subheader(t('检索到的原文', 'Source passages'))
    if not retrieval:
        st.write(t('这里会显示实际检索结果，包括文件名和位置。不会预填看似真实的答案。', 'Each result will show the source file and the page or paragraph.'))
    elif not retrieval['hits']:
        st.warning(t('没有找到匹配片段。可以换一种说法；这不能证明整份资料没有答案。', 'No passages matched. Try rephrasing your question.'))
    else:
        st.caption(source_name)
        st.caption(t('这些片段对应的问题：', 'Retrieved for · ') + retrieval['question'])
        for index, hit in enumerate(retrieval['hits'], 1):
            label = t('PDF 页序号', 'PDF page') if retrieval['source'] == 'course' else t('示例段落', 'Demo paragraph')
            with st.expander(f"S{index} / {hit['source_file']} / {label} {hit['pdf_page']}", expanded=index == 1):
                st.text(hit['text'])
                st.caption(t(f"排序分数 {hit['score']:.4f}，仅用于比较相关程度。",
                             f"Ranking score {hit['score']:.4f} measures relative relevance only."))
                if retrieval['source'] == 'course' and Path(hit['source_file']).name == hit['source_file']:
                    original = PROJECT / 'data/raw' / hit['source_file']
                    if original.is_file() and original.suffix.lower() == '.pdf':
                        st.download_button(t('下载原始 PDF 核对', 'Download original PDF'), data=original.read_bytes, on_click='ignore',
                            file_name=original.name, mime='application/pdf', key=f'pdf_{index}')
st.divider()
st.caption(t('本机个人学习版本。图片中的文字可能未被读取；核对回答时应同时查看原始资料。', 'Text inside images may be missing. Check the original document.'))
