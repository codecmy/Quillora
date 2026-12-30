"""State definition from 5_bwa_image.ipynb (image fields omitted)."""
from __future__ import annotations

import operator
from typing import Annotated, List, Optional, TypedDict

from app.agent.schemas import EvidenceItem, Plan


class State(TypedDict):
    topic: str

    # routing / research
    mode: str
    needs_research: bool
    queries: List[str]
    evidence: List[EvidenceItem]
    plan: Optional[Plan]

    # workers (reducer: operator.add merges parallel fanout results)
    sections: Annotated[List[tuple[int, str]], operator.add]

    # reducer output
    merged_md: str
    final: str

    # runner metadata (passed into app.invoke alongside topic)
    as_of: Optional[str]
    recency_days: Optional[int]
