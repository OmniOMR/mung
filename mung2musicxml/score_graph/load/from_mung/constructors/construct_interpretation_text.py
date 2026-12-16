from collections.abc import Iterable

from mung import Node, NotationGraph
from mung2musicxml.score_graph.graph import InterpretationText, Subevent

from ..collector import needs_graph
from .construct_score_text import _construct_score_text


@needs_graph
def construct_interpretation_text(
    mung_dynamics_text: Node,
    subevents: Iterable[Subevent],
    graph: NotationGraph,
) -> InterpretationText | None:
    return _construct_score_text(
        mung_dynamics_text, subevents, graph, InterpretationText
    )
