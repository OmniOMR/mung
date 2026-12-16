from mung import Node, NotationGraph
from mung2musicxml.score_graph.graph import Subevent, Tempo

from ..collector import needs_graph
from .construct_score_text import _construct_score_text


@needs_graph
def construct_tempo(
    mung_tempo: Node,
    subevents: list[Subevent],
    graph: NotationGraph,
) -> Tempo | None:
    return _construct_score_text(
        mung_tempo,
        subevents,
        graph,
        Tempo,
    )
