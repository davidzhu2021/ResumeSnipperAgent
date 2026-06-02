import os
os.environ.pop('HTTPS_PROXY', None)
os.environ.pop('HTTP_PROXY', None)
os.environ.pop('https_proxy', None)
os.environ.pop('http_proxy', None)
from dotenv import load_dotenv

load_dotenv()

import streamlit as st
from langchain_core.messages import HumanMessage, AIMessage

from graph.graph import graph
from graph.state import AgentState
from tools.resume_parser import parse_resume

st.set_page_config(page_title="Offer捕手", page_icon="🎯", layout="wide")
st.title("🎯 Offer捕手 · 求职匹配智能体")
st.caption("帮你从海量岗位中找到最匹配的机会，并诊断简历与JD的契合度")

# ── Session state init ────────────────────────────────────────────────────────

def _init_session():
    defaults = {
        "messages": [],
        "user_profile": {},
        "target_jd": "",
        "resume_text": "",
        "match_result": {},
        "mode": "collect",
        "search_results": [],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

_init_session()

# ── Sidebar: resume & JD upload ───────────────────────────────────────────────

with st.sidebar:
    st.header("上传材料（可选）")

    uploaded_resume = st.file_uploader("上传简历（PDF 或 TXT）", type=["pdf", "txt"])
    if uploaded_resume:
        if uploaded_resume.type == "application/pdf":
            st.session_state["resume_text"] = parse_resume(uploaded_resume.read())
        else:
            st.session_state["resume_text"] = uploaded_resume.read().decode("utf-8")
        st.success("简历已解析")

    jd_text = st.text_area(
        "粘贴目标岗位JD",
        value=st.session_state["target_jd"],
        height=200,
        placeholder="将招聘JD全文粘贴到这里，用于简历诊断模式",
    )
    if jd_text != st.session_state["target_jd"]:
        st.session_state["target_jd"] = jd_text

    st.divider()
    if st.button("重置对话", use_container_width=True):
        for key in ["messages", "user_profile", "match_result", "search_results", "mode"]:
            st.session_state[key] = [] if key in ("messages", "search_results") else (
                {} if key in ("user_profile", "match_result") else "collect"
            )
        st.rerun()

    if st.session_state["user_profile"]:
        with st.expander("已收集的画像"):
            st.json(st.session_state["user_profile"])

# ── Chat history display ──────────────────────────────────────────────────────

for msg in st.session_state["messages"]:
    role = "user" if isinstance(msg, HumanMessage) else "assistant"
    with st.chat_message(role):
        st.markdown(msg.content.replace("[PROFILE_COMPLETE]", "").strip())

# ── Chat input ────────────────────────────────────────────────────────────────

if user_input := st.chat_input("你好！请告诉我你的求职目标，或者直接上传简历开始诊断"):
    st.session_state["messages"].append(HumanMessage(content=user_input))
    with st.chat_message("user"):
        st.markdown(user_input)

    current_state: AgentState = {
        "messages": st.session_state["messages"],
        "user_profile": st.session_state["user_profile"],
        "target_jd": st.session_state["target_jd"],
        "resume_text": st.session_state["resume_text"],
        "match_result": st.session_state["match_result"],
        "mode": st.session_state["mode"],
        "search_results": st.session_state["search_results"],
    }

    with st.spinner("思考中..."):
        try:
            result = graph.invoke(current_state, config={"recursion_limit": 6})
        except Exception as e:
            st.error(f"运行出错：{e}")
            st.stop()

    # Persist updated state back to session
    for key in ("user_profile", "target_jd", "resume_text", "match_result", "mode", "search_results"):
        if key in result:
            st.session_state[key] = result[key]

    # Sync messages: result["messages"] is the full updated list
    st.session_state["messages"] = result.get("messages", st.session_state["messages"])

    # Display the last AI message
    last_ai = next(
        (m for m in reversed(st.session_state["messages"]) if isinstance(m, AIMessage)),
        None,
    )
    if last_ai:
        with st.chat_message("assistant"):
            st.markdown(last_ai.content.replace("[PROFILE_COMPLETE]", "").strip())

    # Show match results in an expander if available
    if result.get("match_result"):
        with st.expander("查看详细匹配数据"):
            st.json(result["match_result"])
