# 本地学习工作台设计

目标：帮助首次接触 RAG 的学生看清“资料 → 检索原文 → 模型解释 → 引用核对”，避免把示例资料、课程讲义和生成答案混为一谈。

选择 Streamlit：复用官方表单、会话状态、布局和 AppTest，不额外开发前后端协议；已有 Python 检索模块可直接调用。Apache-2.0；界面依赖只加入项目虚拟环境。[官方布局](https://docs.streamlit.io/develop/concepts/design/layouts-and-containers)、[表单](https://docs.streamlit.io/develop/concepts/architecture/forms)、[测试](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)。本项目只在本机运行，不注册或发布 Sites。

配色：浅冷灰 #F5F8FC 背景、白色 #FFFFFF 内容区、深蓝 #18334B 正文、海蓝 #1D3C5A 主控、青色 #097C84 引文标记、#DCE5EC 分隔线。字体使用 Windows 本地 Aptos 与 Microsoft YaHei，无外部字体请求。

布局：左侧窄配置栏，主体为提问区，下方左右对照。左栏回答、右栏原文；窄窗口自然换行。标题左对齐，原文保留换行，长段放在可展开区域。

```
资料 / 检索 / 模型   | 课程名称、当前资料来源
                    | 提问框 + 检索原文
                    | 模型解释            | 检索原文与出处
                    | 来源/状态/依据限制   | S1 / 文件 / 位置
```

设计复核：不采用普通聊天气泡，因为本阶段的任务是学习如何核对回答；原文与解释并列更符合需求。不把 Recall 数字做成“回答准确率”宣传。真实讲义默认只检索；生成需要明确允许发送所选片段。模型切换不自动触发调用，启动页面也不自动调用。

结果必须保留本次提交的问题、来源、模式与模型记录。改变资料来源或检索配置时清除上次结果，避免把旧答案归到新资料。引用存在不等于语义正确，界面同时展示原文及这一限制。
