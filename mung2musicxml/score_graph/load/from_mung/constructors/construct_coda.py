from mung import Node, NotationGraph
from mung.graph import infer_vertical_object_placement_relative_to_notes
from mung2musicxml.score_graph.graph import AboveBelowToken, Coda, Subevent

from ..collector import needs_graph


@needs_graph
def construct_coda(mung_coda: Node, subevent: Subevent, graph: NotationGraph) -> Coda:
    placement = AboveBelowToken.from_int(
        infer_vertical_object_placement_relative_to_notes(mung_coda, graph)
    )

    return Coda(mung_coda.id, subevent, placement)
