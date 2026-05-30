import json
import os
from langchain_anthropic import ChatAnthropic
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

llm = ChatAnthropic(
    model="claude-sonnet-4-20250514",
    api_key=os.environ["ANTHROPIC_API_KEY"],
)


def _parse_json_response(text: str) -> dict:
    """Strip markdown fences if present, then parse JSON."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        text = text.rsplit("```", 1)[0]
    return json.loads(text.strip())


def profile_collector(state: AgentState) -> dict:
    """Multi-turn node: collects student profile via conversation.

    Keeps chatting until the LLM appends [PROFILE_COMPLETE], then extracts
    the structured profile from the full conversation history.
    """
    messages = [SystemMessage(content=PROFILE_COLLECTOR_SYSTEM)] + state["messages"]
    response = llm.invoke(messages)
    reply_text = response.content

    updates: dict = {"messages": [AIMessage(content=reply_text)]}

    if "[PROFILE_COMPLETE]" in reply_text:
        # Extract structured profile from the full conversation
        conversation_text = "\n".join(
            f"{'用户' if isinstance(m, HumanMessage) else 'AI'}: {m.content}"
            for m in state["messages"]
        )
        extract_prompt = PROFILE_COLLECTOR_EXTRACT.format(conversation=conversation_text)
        extract_response = llm.invoke([HumanMessage(content=extract_prompt)])
        try:
            profile = _parse_json_response(extract_response.content)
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
    response = llm.invoke([HumanMessage(content=prompt)])
    mode = response.content.strip().lower()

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
    response = llm.invoke(
        [SystemMessage(content=JOB_MATCHER_SYSTEM), HumanMessage(content=prompt)]
    )

    try:
        match_result = _parse_json_response(response.content)
    except (json.JSONDecodeError, ValueError):
        match_result = {"raw": response.content}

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
    response = llm.invoke(
        [SystemMessage(content=RESUME_ANALYZER_SYSTEM), HumanMessage(content=prompt)]
    )

    try:
        match_result = _parse_json_response(response.content)
    except (json.JSONDecodeError, ValueError):
        match_result = {"raw": response.content}

    return {"match_result": match_result}


def optimizer(state: AgentState) -> dict:
    """Synthesizes match results into a concrete, prioritized action plan."""
    prompt = OPTIMIZER_PROMPT.format(
        user_profile=json.dumps(state.get("user_profile", {}), ensure_ascii=False, indent=2),
        match_result=json.dumps(state.get("match_result", {}), ensure_ascii=False, indent=2),
        mode=state.get("mode", ""),
    )
    response = llm.invoke(
        [SystemMessage(content=OPTIMIZER_SYSTEM), HumanMessage(content=prompt)]
    )
    return {"messages": [AIMessage(content=response.content)]}
