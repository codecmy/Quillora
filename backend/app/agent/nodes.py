"""Nodes copied from 5_bwa_image.ipynb, with an optional progress-event hook.

Prompts, schemas, routing conditions and grounding policies are unchanged.
Only differences from the notebook:
  * get_llm() returns ChatGroq instead of ChatOpenAI (user-supplied Groq keys).
  * _emit() pushes node progress to the API layer through config['configurable']['emit'].
  * merge_content() also sets `final` (the notebook set `final` in
    generate_and_place_images, which is deferred).
"""
from __future__ import annotations

from typing import Any, Callable, List

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Send

from app.agent.llm import get_llm
from app.agent.prompts import ORCH_SYSTEM, RESEARCH_SYSTEM, ROUTER_SYSTEM, WORKER_SYSTEM
from app.agent.schemas import (
    EvidenceItem,
    EvidencePack,
    Plan,
    RouterDecision,
    Task,
)
from app.agent.state import State


def _emit(
    config: RunnableConfig | None,
    node: str,
    status: str,
    message: str,
    payload: dict[str, Any] | None = None,
) -> None:
    emitter: Callable[..., None] | None = (config or {}).get("configurable", {}).get("emit")
    if callable(emitter):
        try:
            emitter(node, status, message, payload)
        except Exception:
            # Progress reporting must never break the agent workflow.
            pass


# -----------------------------
# 1) Router (decide upfront)
# -----------------------------
def router_node(state: State, config: RunnableConfig | None = None) -> dict:
    _emit(config, "router", "running", "Deciding research mode...")
    decider = get_llm().with_structured_output(RouterDecision)
    decision = decider.invoke(
        [
            SystemMessage(content=ROUTER_SYSTEM),
            HumanMessage(content=f"Topic: {state['topic']}"),
        ]
    )
    _emit(
        config,
        "router",
        "done",
        f"Mode: {decision.mode} (research={decision.needs_research}, queries={len(decision.queries)})",
        {"mode": decision.mode, "needs_research": decision.needs_research, "queries": decision.queries},
    )
    return {
        "needs_research": decision.needs_research,
        "mode": decision.mode,
        "queries": decision.queries,
    }


def route_next(state: State) -> str:
    return "research" if state["needs_research"] else "orchestrator"


# -----------------------------
# 2) Research (Tavily)
# -----------------------------
def _tavily_search(query: str, max_results: int = 5) -> List[dict]:
    from langchain_community.tools.tavily_search import TavilySearchResults
    from langchain_community.utilities.tavily_search import TavilySearchAPIWrapper

    from app.config import get_settings

    api_key = get_settings().tavily_api_key.strip()
    if not api_key or "your_tavily_key" in api_key:
        raise RuntimeError(
            "TAVILY_API_KEY is not configured. Copy .env.example to .env and set your Tavily key."
        )

    wrapper = TavilySearchAPIWrapper(tavily_api_key=api_key)
    tool = TavilySearchResults(max_results=max_results, api_wrapper=wrapper)
    results = tool.invoke({"query": query})

    if isinstance(results, str):
        raise RuntimeError(f"Tavily search failed: {results}")
    if not isinstance(results, list):
        return []

    normalized: List[dict] = []
    for r in results:
        if not isinstance(r, dict):
            continue
        normalized.append(
            {
                "title": r.get("title") or "",
                "url": r.get("url") or "",
                "snippet": r.get("content") or r.get("snippet") or "",
                "published_at": r.get("published_date") or r.get("published_at"),
                "source": r.get("source"),
            }
        )
    return normalized


MAX_EXTRACTION_ITEMS = 30
MAX_SNIPPET_CHARS = 320


def _compact_search_results(raw_results: List[dict]) -> List[dict]:
    """Deduplicate and trim Tavily results before sending them to the LLM.

    Full search snippets can be thousands of characters each; with 8-10 queries
    they easily exceed Groq's on-demand per-request token limit (HTTP 413).
    """
    dedup: dict[str, dict] = {}
    for r in raw_results:
        url = (r.get("url") or "").strip()
        if not url:
            continue
        snippet = (r.get("snippet") or "").strip()
        if len(snippet) > MAX_SNIPPET_CHARS:
            snippet = snippet[:MAX_SNIPPET_CHARS].rstrip() + "…"
        item: dict = {
            "title": (r.get("title") or "").strip()[:200],
            "url": url,
            "snippet": snippet,
        }
        if r.get("published_at"):
            item["published_at"] = r["published_at"]
        if r.get("source"):
            item["source"] = r["source"]
        dedup.setdefault(url, item)
    return list(dedup.values())[:MAX_EXTRACTION_ITEMS]


def research_node(state: State, config: RunnableConfig | None = None) -> dict:
    queries = (state.get("queries", []) or [])[:10]
    max_results = 6
    _emit(config, "research", "running", f"Searching Tavily across {len(queries)} queries...")

    raw_results: List[dict] = []
    for q in queries:
        raw_results.extend(_tavily_search(q, max_results=max_results))

    if not raw_results:
        _emit(config, "research", "done", "No results returned from Tavily.", {"evidence_count": 0})
        return {"evidence": []}

    compact_results = _compact_search_results(raw_results)
    extractor = get_llm().with_structured_output(EvidencePack)
    pack = extractor.invoke(
        [
            SystemMessage(content=RESEARCH_SYSTEM),
            HumanMessage(content=f"Raw results:\n{compact_results}"),
        ]
    )

    dedup = {}
    for e in pack.evidence:
        if e.url:
            dedup[e.url] = e

    evidence = list(dedup.values())
    _emit(
        config,
        "research",
        "done",
        f"Collected {len(evidence)} deduplicated evidence items.",
        {
            "evidence_count": len(evidence),
            "evidence": [e.model_dump() for e in evidence],
        },
    )
    return {"evidence": evidence}


# -----------------------------
# 3) Orchestrator (Plan)
# -----------------------------
def orchestrator_node(state: State, config: RunnableConfig | None = None) -> dict:
    _emit(config, "orchestrator", "running", "Building section plan...")
    planner = get_llm().with_structured_output(Plan)

    evidence = state.get("evidence", [])
    mode = state.get("mode", "closed_book")

    plan = planner.invoke(
        [
            SystemMessage(content=ORCH_SYSTEM),
            HumanMessage(
                content=(
                    f"Topic: {state['topic']}\n"
                    f"Mode: {mode}\n\n"
                    f"Evidence (ONLY use for fresh claims; may be empty):\n"
                    f"{[e.model_dump() for e in evidence][:16]}"
                )
            ),
        ]
    )
    _emit(
        config,
        "orchestrator",
        "done",
        f"Planned {len(plan.tasks)} sections for '{plan.blog_title}'.",
        {"plan": plan.model_dump()},
    )
    _emit(
        config,
        "fanout",
        "done",
        f"Fanning out {len(plan.tasks)} section workers.",
        {"task_count": len(plan.tasks)},
    )
    return {"plan": plan}


# -----------------------------
# 4) Fanout
# -----------------------------
def fanout(state: State) -> list[Send]:
    return [
        Send(
            "worker",
            {
                "task": task.model_dump(),
                "topic": state["topic"],
                "mode": state["mode"],
                "plan": state["plan"].model_dump(),
                "evidence": [e.model_dump() for e in state.get("evidence", [])],
            },
        )
        for task in state["plan"].tasks
    ]


# -----------------------------
# 5) Worker (write one section)
# -----------------------------
def worker_node(payload: dict, config: RunnableConfig | None = None) -> dict:
    task = Task(**payload["task"])
    plan = Plan(**payload["plan"])
    evidence = [EvidenceItem(**e) for e in payload.get("evidence", [])]
    topic = payload["topic"]
    mode = payload.get("mode", "closed_book")

    _emit(config, "worker", "running", f"Writing section {task.id}: {task.title}", {"task_id": task.id, "title": task.title})

    bullets_text = "\n- " + "\n- ".join(task.bullets)

    evidence_text = ""
    if evidence:
        evidence_text = "\n".join(
            f"- {e.title} | {e.url} | {e.published_at or 'date:unknown'}".strip()
            for e in evidence[:20]
        )

    section_md = get_llm().invoke(
        [
            SystemMessage(content=WORKER_SYSTEM),
            HumanMessage(
                content=(
                    f"Blog title: {plan.blog_title}\n"
                    f"Audience: {plan.audience}\n"
                    f"Tone: {plan.tone}\n"
                    f"Blog kind: {plan.blog_kind}\n"
                    f"Constraints: {plan.constraints}\n"
                    f"Topic: {topic}\n"
                    f"Mode: {mode}\n\n"
                    f"Section title: {task.title}\n"
                    f"Goal: {task.goal}\n"
                    f"Target words: {task.target_words}\n"
                    f"Tags: {task.tags}\n"
                    f"requires_research: {task.requires_research}\n"
                    f"requires_citations: {task.requires_citations}\n"
                    f"requires_code: {task.requires_code}\n"
                    f"Bullets:{bullets_text}\n\n"
                    f"Evidence (ONLY use these URLs when citing):\n{evidence_text}\n"
                )
            ),
        ]
    ).content.strip()

    _emit(config, "worker", "done", f"Finished section {task.id}: {task.title}", {"task_id": task.id})
    return {"sections": [(task.id, section_md)]}


# -----------------------------
# 6) Reducer (merge_content)
#    Image decision/generation stages are deferred.
# -----------------------------
def merge_content(state: State, config: RunnableConfig | None = None) -> dict:
    _emit(config, "reducer", "running", "Merging ordered sections...")
    plan = state["plan"]
    ordered_sections = [md for _, md in sorted(state["sections"], key=lambda x: x[0])]
    body = "\n\n".join(ordered_sections).strip()
    merged_md = f"# {plan.blog_title}\n\n{body}\n"
    _emit(config, "reducer", "done", f"Merged {len(ordered_sections)} sections.", {"word_count": len(merged_md.split())})
    return {"merged_md": merged_md, "final": merged_md}
