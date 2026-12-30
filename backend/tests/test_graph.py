"""Contract tests for the exact LangGraph workflow (mocked Groq + Tavily)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

from app.agent.graph import build_graph
from app.agent.schemas import (
    EvidenceItem,
    EvidencePack,
    Plan,
    RouterDecision,
    Task,
)


class _FakeRunnable:
    def __init__(self, result):
        self._result = result

    def invoke(self, _messages):
        return self._result


class _FakeLLM:
    def __init__(self, structured_map: dict, worker_texts: dict[str, str]):
        self._structured_map = structured_map
        self._worker_texts = worker_texts

    def with_structured_output(self, schema):
        return _FakeRunnable(self._structured_map[schema])

    def invoke(self, messages):
        human = messages[-1].content
        for marker, text in self._worker_texts.items():
            if f"Section title: {marker}" in human:
                return SimpleNamespace(content=text)
        return SimpleNamespace(content="## Fallback\n\nContent.")


def _sample_plan() -> Plan:
    return Plan(
        blog_title="Understanding Attention Mechanisms",
        audience="Backend & ML engineers",
        tone="technical",
        blog_kind="explainer",
        constraints=["Concise paragraphs"],
        tasks=[
            Task(
                id=2,
                title="Scaled Dot-Product Attention",
                goal="Explain the scaling factor.",
                bullets=["Define Q, K, V", "Show sqrt(d_k) scaling", "Include minimal snippet"],
                target_words=200,
                requires_code=True,
            ),
            Task(
                id=1,
                title="Why Attention Replaced RNNs",
                goal="Motivate parallel sequence modeling.",
                bullets=["Bottleneck of recurrence", "Path length O(1)", "Training throughput"],
                target_words=180,
            ),
        ],
    )


def test_graph_topology_nodes():
    g = build_graph()
    node_names = set(g.get_graph().nodes.keys())
    for expected in ("router", "research", "orchestrator", "worker", "reducer"):
        assert expected in node_names


def test_closed_book_skips_research_and_sorts_sections():
    emitted: list[tuple[str, str]] = []

    def emit(node, status, _message, _payload=None):
        emitted.append((node, status))

    fake_llm = _FakeLLM(
        structured_map={
            RouterDecision: RouterDecision(needs_research=False, mode="closed_book", queries=[]),
            Plan: _sample_plan(),
        },
        worker_texts={
            "Why Attention Replaced RNNs": "## Why Attention Replaced RNNs\n\nFirst section.",
            "Scaled Dot-Product Attention": "## Scaled Dot-Product Attention\n\nSecond section.",
        },
    )

    g = build_graph()
    with (
        patch("app.agent.nodes.get_llm", return_value=fake_llm),
        patch("app.agent.nodes._tavily_search") as mock_search,
    ):
        result = g.invoke(
            {
                "topic": "Self-attention fundamentals",
                "mode": "",
                "needs_research": False,
                "queries": [],
                "evidence": [],
                "plan": None,
                "sections": [],
                "merged_md": "",
                "final": "",
                "as_of": "2026-01-01",
                "recency_days": 7,
            },
            config={"configurable": {"thread_id": "t-closed", "emit": emit}},
        )

    mock_search.assert_not_called()
    assert result["mode"] == "closed_book"
    assert result["needs_research"] is False
    assert result["evidence"] == []
    # Reducer sorts by task.id (1 before 2) even though plan listed 2 before 1
    assert result["final"].startswith("# Understanding Attention Mechanisms\n\n")
    idx1 = result["final"].index("## Why Attention Replaced RNNs")
    idx2 = result["final"].index("## Scaled Dot-Product Attention")
    assert idx1 < idx2
    assert ("fanout", "done") in emitted
    assert all(node != "research" for node, _ in emitted)


def test_open_book_runs_research_and_deduplicates_urls():
    fake_llm = _FakeLLM(
        structured_map={
            RouterDecision: RouterDecision(
                needs_research=True,
                mode="open_book",
                queries=["latest ai chips 2026", "ai chip benchmarks 2026"],
            ),
            EvidencePack: EvidencePack(
                evidence=[
                    EvidenceItem(title="First", url="https://example.com/a", published_at="2026-01-02"),
                    EvidenceItem(title="Dup", url="https://example.com/a", published_at="2026-01-02"),
                    EvidenceItem(title="EmptyUrl", url=""),
                    EvidenceItem(title="Second", url="https://example.com/b", published_at=None),
                ]
            ),
            Plan: _sample_plan(),
        },
        worker_texts={
            "Why Attention Replaced RNNs": "## Why Attention Replaced RNNs\n\nOne.",
            "Scaled Dot-Product Attention": "## Scaled Dot-Product Attention\n\nTwo.",
        },
    )

    raw_rows = [
        {"title": "Raw", "url": "https://example.com/a", "snippet": "news", "published_at": "2026-01-02"}
    ]
    g = build_graph()
    with (
        patch("app.agent.nodes.get_llm", return_value=fake_llm),
        patch("app.agent.nodes._tavily_search", return_value=raw_rows) as mock_search,
    ):
        result = g.invoke(
            {
                "topic": "This week in AI chips",
                "mode": "",
                "needs_research": False,
                "queries": [],
                "evidence": [],
                "plan": None,
                "sections": [],
                "merged_md": "",
                "final": "",
                "as_of": "2026-01-03",
                "recency_days": 7,
            },
            config={"configurable": {"thread_id": "t-open"}},
        )

    assert mock_search.call_count == 2
    urls = [e.url for e in result["evidence"]]
    assert urls == ["https://example.com/a", "https://example.com/b"]
    assert result["mode"] == "open_book"
    assert result["final"] == result["merged_md"]


def test_compact_search_results_bounds_llm_payload():
    from app.agent.nodes import MAX_EXTRACTION_ITEMS, MAX_SNIPPET_CHARS, _compact_search_results

    raw = [
        {"title": f"A{i}", "url": f"https://example.com/a{i}", "snippet": "x" * 5000}
        for i in range(MAX_EXTRACTION_ITEMS + 10)
    ]
    raw.append({"title": "No URL", "url": "", "snippet": "ignored"})

    compact = _compact_search_results(raw)
    assert len(compact) == MAX_EXTRACTION_ITEMS
    assert all(len(item["snippet"]) <= MAX_SNIPPET_CHARS + 1 for item in compact)
