from langgraph.graph import StateGraph, END

from graph.state import AgentState
from graph.nodes import profile_collector, intent_router, job_matcher, resume_analyzer, optimizer


def entry_router(state: AgentState) -> dict:
    """No-op entry node used to choose the next step without calling the LLM."""
    return {}


def _route_from_entry(state: AgentState) -> str:
    """Start with intent routing once the profile exists; otherwise collect it."""
    if state.get("user_profile"):
        return "intent_router"
    return "profile_collector"


def _route_after_collector(state: AgentState) -> str:
    """After profile_collector: route forward only when the profile is complete."""
    if state.get("user_profile"):
        return "intent_router"
    return "__end__"


def _route_after_intent(state: AgentState) -> str:
    """After intent_router: branch on mode."""
    mode = state.get("mode", "collect")
    if mode == "match":
        return "job_matcher"
    if mode == "diagnose":
        return "resume_analyzer"
    return "__end__"


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    builder.add_node("entry_router", entry_router)
    builder.add_node("profile_collector", profile_collector)
    builder.add_node("intent_router", intent_router)
    builder.add_node("job_matcher", job_matcher)
    builder.add_node("resume_analyzer", resume_analyzer)
    builder.add_node("optimizer", optimizer)

    builder.set_entry_point("entry_router")

    builder.add_conditional_edges(
        "entry_router",
        _route_from_entry,
        {
            "profile_collector": "profile_collector",
            "intent_router": "intent_router",
        },
    )

    builder.add_conditional_edges(
        "profile_collector",
        _route_after_collector,
        {
            "intent_router": "intent_router",
            "__end__": END,
        },
    )

    builder.add_conditional_edges(
        "intent_router",
        _route_after_intent,
        {
            "job_matcher": "job_matcher",
            "resume_analyzer": "resume_analyzer",
            "__end__": END,
        },
    )

    builder.add_edge("job_matcher", "optimizer")
    builder.add_edge("resume_analyzer", "optimizer")
    builder.add_edge("optimizer", END)

    return builder.compile()


# Module-level compiled graph — import this in app.py
graph = build_graph()
