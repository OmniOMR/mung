from collections.abc import Iterable

from mung import Node, NotationGraph
from mung2musicxml.score_graph.graph import RestText, Subevent

from ..collector import needs_graph
from .construct_score_text import _construct_score_text


@needs_graph
def construct_rest_text(
    mung_rest_text: Node,
    subevents: Iterable[Subevent],
    graph: NotationGraph,
) -> RestText | None:
    return _construct_score_text(
        mung_rest_text,
        subevents,
        graph,
        RestText,
    )
