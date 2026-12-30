"""Main LangGraph compiled from the exact topology of 5_bwa_image.ipynb.

Image subgraph (decide_images -> generate_and_place_images) is intentionally omitted;
`reducer` now runs `merge_content` directly and sets `final`.
"""
from __future__ import annotations

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.agent import nodes
from app.agent.state import State


def build_graph(checkpointer=None):
    g = StateGraph(State)
    g.add_node("router", nodes.router_node)
    g.add_node("research", nodes.research_node)
    g.add_node("orchestrator", nodes.orchestrator_node)
    g.add_node("worker", nodes.worker_node)
    g.add_node("reducer", nodes.merge_content)

    g.add_edge(START, "router")
    g.add_conditional_edges(
        "router",
        nodes.route_next,
        {"research": "research", "orchestrator": "orchestrator"},
    )
    g.add_edge("research", "orchestrator")
    g.add_conditional_edges("orchestrator", nodes.fanout, ["worker"])
    g.add_edge("worker", "reducer")
    g.add_edge("reducer", END)

    return g.compile(checkpointer=checkpointer or InMemorySaver())


app = build_graph()
