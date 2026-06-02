from typing import TypedDict, Annotated
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]  # conversation history, auto-appended
    user_profile: dict        # collected student profile: education, skills, intent
    target_jd: str            # job description text for resume diagnosis
    resume_text: str          # parsed resume content
    match_result: dict        # structured output from job_matcher or resume_analyzer
    mode: str                 # "collect" | "match" | "diagnose"
    search_results: list      # raw Tavily results before scoring
