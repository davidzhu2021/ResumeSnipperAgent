# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

**ResumeSnipper** (Offer捕手 · 求职匹配智能体) — an AI-powered job-matching agent that helps students filter job listings and diagnose resume-to-JD fit. Built with LangGraph + Streamlit, backed by Groq (Llama 3.3) and Tavily.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run the app
streamlit run app.py
```

Required env vars in `.env` (use `.env.example` as template):
```
GROQ_API_KEY=
TAVILY_API_KEY=
```

## Architecture

The app is a LangGraph state machine with a Streamlit frontend.

**Entry point:** `app.py` — Streamlit UI, initializes and invokes the compiled graph.

**Graph flow:**
```
profile_collector → intent_router → job_matcher   → optimizer → output
                                  → resume_analyzer ↗
```

**Module layout:**
- `graph/state.py` — `AgentState` TypedDict; do not add/remove fields without checking all nodes that read/write them
- `graph/nodes.py` — one function per node; nodes call prompts, never define them
- `graph/graph.py` — assembles nodes, defines conditional edges, compiles the graph
- `tools/job_search.py` — Tavily search wrapper
- `tools/resume_parser.py` — plain text + PDF parsing via pdfplumber
- `prompts/templates.py` — all prompt strings live here; nodes import from here

**AgentState core fields:**
```python
class AgentState(TypedDict):
    messages: list       # conversation history
    user_profile: dict   # student profile (education/skills/intent)
    target_jd: str       # target job description text
    resume_text: str     # resume content
    match_result: dict   # match analysis results
    mode: str            # "collect" | "match" | "diagnose"
```

**Model:** `llama-3.3-70b-versatile` via Groq SDK.

## Conventions

- All prompts live in `prompts/templates.py` — nodes only call, never define prompts
- Node functions have single responsibility
- Update `PROGRESS.md` after completing each node

## Open decisions

- Tavily results may need a score threshold filter before passing to the LLM
- PDF upload support via pdfplumber is planned but not yet confirmed
