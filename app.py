"""Personal local Streamlit study workspace. Run with scripts/Start-StudyApp.ps1."""
import json
from pathlib import Path
import sqlite3
import threading

import streamlit as st

from course_assistant.app_service import StudyService

PROJECT = Path(__file__).resolve().parent
st.set_page_config(page_title='课程学习工作台', layout='wide', initial_sidebar_state='expanded')
st.markdown('''<style>
.stApp {background:#F5F8FC;color:#18334B;font-family:Aptos,"Microsoft YaHei",sans-serif}
h1,h2,h3 {color:#18334B;letter-spacing:-.025em}
[data-testid="stSidebar"] {background:#EAF0F6;border-right:1px solid #DCE5EC}
[data-testid="stMainBlockContainer"] {max-width:1360px;padding-top:2rem}
.stButton>button {border-radius:7px}
.stTextArea textarea {background:white;line-height:1.7}
.study-step {border-top:3px solid #097C84;padding:.6rem 0;color:#1D3C5A;font-size:.9rem}
.source-label {display:inline-block;background:#E1F0F1;color:#07646B;border-radius:4px;padding:.3rem .7rem}
@media(max-width:700px) {[data-testid="stMainBlockContainer"] {padding:1rem}}
</style>''', unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def local_encoder(model_directory, signature):
    from course_assistant.vector import E5Encoder
    return E5Encoder(Path(model_directory)), threading.Lock()


def encoder_factory():
    root = PROJECT / 'models/multilingual-e5-small'
    files = [root / 'onnx/model.onnx', root / 'tokenizer.json']
    signature = tuple((path.stat().st_size, path.stat().st_mtime_ns) for path in files)
    return local_encoder(str(root), signature)


service = StudyService(PROJECT, encoder_factory)


def reset_cloud_consent():
    st.session_state['course_cloud_consent'] = False


def reset_question_results():
    reset_cloud_consent()
    st.session_state.pop('retrieval', None)
    st.session_state.pop('generated', None)


with st.sidebar:
    st.title('课程学习工作台')
    section = st.radio('打开页面', ['学习工作台', '项目进度'], key='page')
    st.divider()
    source_label = st.radio('资料来源', ['课程讲义（真实资料）', '原创样例（功能测试）'], key='source', on_change=reset_cloud_consent)
    source = 'course' if source_label.startswith('课程') else 'demo'
    pdf_count = len(list((PROJECT / 'data/raw').glob('*.pdf')))
    st.caption(f'课程：{pdf_count} 份本地 PDF。样例：3 段项目自写笔记。两者独立检索。')
    method_label = st.selectbox('查找方式', ['向量检索（支持中文）', '关键词检索（英文）'], key='retrieval_method')
    method = 'vector' if method_label.startswith('向量') else 'keyword'
    top_k = st.slider('显示多少个原文片段', 1, 5, 3, key='top_k')
    st.divider()
    provider_label = st.selectbox('生成解释使用', ['Codex（ChatGPT 登录）', 'Gemini API'], key='provider')
    provider = 'codex' if provider_label.startswith('Codex') else 'gemini'
    st.caption('Codex 使用账户相应额度；Gemini 使用 API 额度。两者都在云端生成。')
    with st.expander('具体模型（可选）'):
        model = st.text_input('模型 ID', value='', key='model_id', placeholder='留空使用该入口默认模型')
        st.caption('只能选择当前账户有权限的模型，不会自动切换。')
    api_key = None
    if provider == 'gemini':
        api_key = st.text_input('Gemini API Key', type='password', key='gemini_key')
        st.caption('仅在当前会话使用，不写入项目文件。')
    allow_upload = False
    if source == 'course':
        allow_upload = st.checkbox('我确认可将本次检索的课程片段发送给所选云端模型', key='course_cloud_consent')
        st.caption('不勾选时仍可在本地检索、查看原文。')

if section == '项目进度':
    st.title('这个知识库是怎样做出来的？')
    st.write('知识库保存资料；检索负责找依据；生成模型负责整理解释。模型回答需要回到原文核对。')
    st.table([
        {'阶段': '资料准备', '状态': '已完成首批', '成果': '3 份课程 PDF、逐页文本、位置记录'},
        {'阶段': '检索', '状态': '已完成', '成果': '关键词与中英文向量检索，返回出处'},
        {'阶段': '生成与引用', '状态': '样例与真实课程已跑通', '成果': '支持 Gemini / Codex；可答、部分可答和资料不足样例'},
        {'阶段': '真实课程生成', '状态': '本机已有用户生成记录，待评分', '成果': '课程片段发送前保留明确开关；用本地报告逐条核对'},
        {'阶段': '质量评估', '状态': '开发集有结果，标注待复核', '成果': '页级 Recall 不等于回答准确率'},
        {'阶段': '展示界面', '状态': '当前版本', '成果': '提问、原文、回答与来源对照'},
        {'阶段': '简历交付', '状态': '待完成', '成果': '评估整理、演示视频与私人 GitHub 仓库'},
    ])
    st.subheader('当前可以相信哪些结果？')
    st.write('课程原文检索与真实课程三类回答已实际运行。完整、人工复核过的课程回答评估报告仍待完成。')
    st.info('幻觉指模型生成了没有资料支持或不真实的内容。接口报错、配额不足属于运行问题。引用存在也不能保证结论正确。')
    st.stop()

context = (source, method, top_k)
if st.session_state.get('result_context') != context:
    st.session_state.pop('retrieval', None)
    st.session_state.pop('generated', None)
    st.session_state['result_context'] = context

st.caption('Techno-driven Entrepreneurship')
st.title('读懂课程，先看依据。')
st.markdown('<span class="source-label">' + ('当前：真实课程讲义' if source == 'course' else '当前：原创测试样例') + '</span>', unsafe_allow_html=True)
st.write('先查找原文，再决定是否生成解释。每一步都能看到使用了什么资料。')
steps = st.columns(4)
for column, text in zip(steps, ['选定资料', '查找原文', '生成解释', '核对引用']):
    column.markdown(f'<div class="study-step">{text}</div>', unsafe_allow_html=True)

with st.container(border=True):
    question = st.text_area('你想弄懂什么？', value='二手数据有什么优点和限制？', max_chars=2000,
        key='question', height=95, on_change=reset_question_results)
    st.caption('修改问题后，请点击“查找原文”重新检索，再生成解释。同一主题可能重复引用同一页。')
    search_clicked = st.button('查找原文', key='search_evidence', type='primary', on_click=reset_cloud_consent)

if search_clicked:
    st.session_state.pop('generated', None)
    try:
        with st.spinner('正在本地查找相关片段…'):
            hits = service.retrieve(question, source, method, top_k)
        st.session_state['retrieval'] = {'question': question, 'source': source, 'hits': hits}
    except (ValueError, OSError, KeyError, sqlite3.Error) as exc:
        st.session_state.pop('retrieval', None)
        st.error('检索没有完成：' + str(exc))

retrieval = st.session_state.get('retrieval')
left, right = st.columns([1, 1.05], gap='large')
with left:
    st.subheader('基于原文解释')
    if not retrieval:
        st.info('先点击“查找原文”。这一步不会调用生成模型。')
    else:
        st.caption('本次问题：' + retrieval['question'])
        can_generate = bool(retrieval['hits']) and (source == 'demo' or allow_upload)
        generate_clicked = st.button('根据这些原文生成解释', key='generate_answer', type='primary', disabled=not can_generate)
        if source == 'course' and not allow_upload:
            st.caption('课程模式默认只检索。需要解释时，在侧栏确认本次片段可发送到云端。')
        if generate_clicked:
            st.session_state.pop('generated', None)
            try:
                if provider == 'gemini' and not api_key:
                    raise ValueError('请在侧栏输入本地使用的 Gemini API Key，或选择 Codex。')
                with st.spinner('正在根据原文生成解释，请等待完成…'):
                    result = service.generate(retrieval['question'], retrieval['hits'], source, provider,
                        model=model.strip() or None, allow_course_upload=allow_upload, api_key=api_key)
                st.session_state['generated'] = result
            except (ValueError, OSError, KeyError, sqlite3.Error) as exc:
                st.error('生成没有完成：' + str(exc))
                st.caption('本次未得到可核对的新答案。不会自动重试或切换模型。')
        result = st.session_state.get('generated')
        if result:
            answer = result['answer']
            labels = {'answered': '片段足够回答', 'partial': '只能回答一部分', 'insufficient': '当前片段不足'}
            st.info(labels[answer['status']])
            st.caption('本次生成入口：' + result['selected_provider'] + '；模型：' + result['selected_model'])
            for statement in answer['statements']:
                st.write(statement['text'])
                for ref in statement['citations']:
                    loc = ref['location']
                    label = 'PDF 页序号' if loc['kind'] == 'pdf_page' else '示例段落'
                    st.caption(f"[{ref['source_id']}] {ref['source_file']} / {label} {loc['number']}")
                    st.text(ref['quote'])
                st.divider()
            if answer['limitations']:
                st.warning(answer['limitations'])
            st.caption('程序已检查引用编号与原文存在；请继续核对结论是否受到引文支持。')
            st.download_button('保存本次核对记录', data=json.dumps(result, ensure_ascii=False, indent=2),
                file_name='study_answer.json', mime='application/json', key='download_answer')
with right:
    st.subheader('检索到的原文')
    if not retrieval:
        st.write('这里会显示实际检索结果，包括文件名和位置。不会预填看似真实的答案。')
    elif not retrieval['hits']:
        st.warning('没有找到匹配片段。可以换一种说法；这不能证明整份资料没有答案。')
    else:
        st.caption('资料来源：' + ('真实课程讲义' if retrieval['source'] == 'course' else '原创测试样例'))
        st.caption('这些片段对应的问题：' + retrieval['question'])
        for index, hit in enumerate(retrieval['hits'], 1):
            label = 'PDF 页序号' if retrieval['source'] == 'course' else '示例段落'
            with st.expander(f"S{index} / {hit['source_file']} / {label} {hit['pdf_page']}", expanded=index == 1):
                st.text(hit['text'])
                st.caption(f"排序分数：{hit['score']:.4f}。仅比较当前方法下的相关程度，不是正确概率。")
                if retrieval['source'] == 'course' and Path(hit['source_file']).name == hit['source_file']:
                    original = PROJECT / 'data/raw' / hit['source_file']
                    if original.is_file() and original.suffix.lower() == '.pdf':
                        st.download_button('下载原始 PDF 核对', data=original.read_bytes(),
                            file_name=original.name, mime='application/pdf', key=f'pdf_{index}')
st.divider()
st.caption('本机个人学习版本。图片中的文字可能未被读取；核对回答时应同时查看原始资料。')
