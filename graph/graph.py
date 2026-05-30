from langgraph.graph import StateGraph, END

from graph.state import AgentState
from graph.nodes import profile_collector, intent_router, job_matcher, resume_analyzer, optimizer


def _route_after_collector(state: AgentState) -> str:
    """After profile_collector: if profile is complete, route to intent_router; otherwise loop."""
    if state.get("user_profile"):
        return "intent_router"
    return "profile_collector"


def _route_after_intent(state: AgentState) -> str:
    """After intent_router: branch on mode."""
    mode = state.get("mode", "collect")
    if mode == "match":
        return "job_matcher"
    if mode == "diagnose":
        return "resume_analyzer"
    return "profile_collector"


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    builder.add_node("profile_collector", profile_collector)
    builder.add_node("intent_router", intent_router)
    builder.add_node("job_matcher", job_matcher)
    builder.add_node("resume_analyzer", resume_analyzer)
    builder.add_node("optimizer", optimizer)

    builder.set_entry_point("profile_collector")

    builder.add_conditional_edges(
        "profile_collector",
        _route_after_collector,
        {
            "intent_router": "intent_router",
            "profile_collector": "profile_collector",
        },
    )

    builder.add_conditional_edges(
        "intent_router",
        _route_after_intent,
        {
            "job_matcher": "job_matcher",
            "resume_analyzer": "resume_analyzer",
            "profile_collector": "profile_collector",
        },
    )

    builder.add_edge("job_matcher", "optimizer")
    builder.add_edge("resume_analyzer", "optimizer")
    builder.add_edge("optimizer", END)

    return builder.compile()


# Module-level compiled graph — import this in app.py
graph = build_graph()
