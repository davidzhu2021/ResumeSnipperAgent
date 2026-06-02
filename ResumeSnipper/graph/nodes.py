import json
import os
import traceback
from openai import OpenAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from graph.state import AgentState
from prompts.templates import (
    PROFILE_COLLECTOR_SYSTEM,
    PROFILE_COLLECTOR_EXTRACT,
    INTENT_ROUTER_PROMPT,
    JOB_MATCHER_SYSTEM,
    JOB_MATCHER_PROMPT,
    RESUME_ANALYZER_SYSTEM,
    RESUME_ANALYZER_PROMPT,
    OPTIMIZER_SYSTEM,
    OPTIMIZER_PROMPT,
)
from tools.job_search import search_jobs

_client: OpenAI | None = None
_MODEL = os.getenv("DASHSCOPE_MODEL", "qwen-plus")
_BASE_URL = os.getenv(
    "DASHSCOPE_BASE_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1",
)
_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "0"))

_ROLE_MAP = {
    HumanMessage: "user",
    AIMessage: "assistant",
    SystemMessage: "system",
}


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("DASHSCOPE_API_KEY")
        if not api_key:
            raise RuntimeError("Missing DASHSCOPE_API_KEY in .env")
        _client = OpenAI(
            api_key=api_key,
            base_url=_BASE_URL,
            timeout=_TIMEOUT_SECONDS,
            max_retries=_MAX_RETRIES,
        )
    return _client


def _to_chat_messages(messages: list) -> list[dict]:
    return [
        {"role": _ROLE_MAP.get(type(m), "user"), "content": m.content}
        for m in messages
    ]


def _parse_json_response(text: str) -> dict:
    """Strip markdown fences if present, then parse JSON."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        text = text.rsplit("```", 1)[0]
    return json.loads(text.strip())


def _llm_invoke(messages: list, label: str) -> str:
    """Call DashScope's OpenAI-compatible chat completions and return text."""
    import time
    print(f"\n[DEBUG] Calling LLM: {label}")
    start = time.time()
    try:
        response = _get_client().chat.completions.create(
            model=_MODEL,
            messages=_to_chat_messages(messages),
        )
        elapsed = time.time() - start
        print(f"[DEBUG] LLM responded in {elapsed:.1f}s")
        return response.choices[0].message.content
    except Exception:
        print(f"\n[ERROR] LLM call failed in: {label}")
        traceback.print_exc()
        raise


def profile_collector(state: AgentState) -> dict:
    """Multi-turn node: collects student profile via conversation.

    Keeps chatting until the LLM appends [PROFILE_COMPLETE], then extracts
    the structured profile from the full conversation history.
    """
    messages = [SystemMessage(content=PROFILE_COLLECTOR_SYSTEM)] + state["messages"]
    reply_text = _llm_invoke(messages, "profile_collector")

    updates: dict = {"messages": [AIMessage(content=reply_text)]}

    if "[PROFILE_COMPLETE]" in reply_text:
        conversation_text = "\n".join(
            f"{'用户' if isinstance(m, HumanMessage) else 'AI'}: {m.content}"
            for m in state["messages"]
        )
        extract_prompt = PROFILE_COLLECTOR_EXTRACT.format(conversation=conversation_text)
        extract_text = _llm_invoke([HumanMessage(content=extract_prompt)], "profile_collector/extract")
        try:
            profile = _parse_json_response(extract_text)
        except (json.JSONDecodeError, ValueError):
            profile = {}
        updates["user_profile"] = profile

    return updates


def intent_router(state: AgentState) -> dict:
    """Classifies the latest user message into: match | diagnose | collect."""
    last_human = next(
        (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
        None,
    )
    if not last_human:
        return {"mode": "collect"}

    prompt = INTENT_ROUTER_PROMPT.format(message=last_human.content)
    mode = _llm_invoke([HumanMessage(content=prompt)], "intent_router").strip().lower()

    if mode not in ("match", "diagnose"):
        mode = "collect"

    return {"mode": mode}


def job_matcher(state: AgentState) -> dict:
    """Searches for jobs via Tavily and scores them against the student profile."""
    profile = state.get("user_profile", {})
    intent = profile.get("intent", {})
    target_role = intent.get("target_role", "软件工程师")
    target_city = intent.get("target_city", "")

    query = f"{target_role} {target_city} 招聘 岗位要求".strip()
    raw_results = search_jobs(query)

    prompt = JOB_MATCHER_PROMPT.format(
        user_profile=json.dumps(profile, ensure_ascii=False, indent=2),
        search_results=json.dumps(raw_results, ensure_ascii=False, indent=2),
    )
    raw_text = _llm_invoke(
        [SystemMessage(content=JOB_MATCHER_SYSTEM), HumanMessage(content=prompt)],
        "job_matcher",
    )

    try:
        match_result = _parse_json_response(raw_text)
    except (json.JSONDecodeError, ValueError):
        match_result = {"raw": raw_text}

    return {
        "search_results": raw_results,
        "match_result": match_result,
    }


def resume_analyzer(state: AgentState) -> dict:
    """Analyzes resume-to-JD fit and produces a structured gap analysis."""
    prompt = RESUME_ANALYZER_PROMPT.format(
        target_jd=state.get("target_jd", ""),
        resume_text=state.get("resume_text", ""),
        user_profile=json.dumps(state.get("user_profile", {}), ensure_ascii=False, indent=2),
    )
    raw_text = _llm_invoke(
        [SystemMessage(content=RESUME_ANALYZER_SYSTEM), HumanMessage(content=prompt)],
        "resume_analyzer",
    )

    try:
        match_result = _parse_json_response(raw_text)
    except (json.JSONDecodeError, ValueError):
        match_result = {"raw": raw_text}

    return {"match_result": match_result}


def optimizer(state: AgentState) -> dict:
    """Synthesizes match results into a concrete, prioritized action plan."""
    prompt = OPTIMIZER_PROMPT.format(
        user_profile=json.dumps(state.get("user_profile", {}), ensure_ascii=False, indent=2),
        match_result=json.dumps(state.get("match_result", {}), ensure_ascii=False, indent=2),
        mode=state.get("mode", ""),
    )
    content = _llm_invoke(
        [SystemMessage(content=OPTIMIZER_SYSTEM), HumanMessage(content=prompt)],
        "optimizer",
    )
    return {"messages": [AIMessage(content=content)]}
