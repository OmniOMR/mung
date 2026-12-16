from mung import Node, NotationGraph
from mung.graph import infer_vertical_object_placement_relative_to_notes
from mung2musicxml.score_graph.graph import AboveBelowToken, Segno, Subevent

from ..collector import needs_graph, single_subevent


@needs_graph
@single_subevent
def construct_segno(
    mung_segno: Node, subevent: Subevent, graph: NotationGraph
) -> Segno:
    placement = AboveBelowToken.from_int(
        infer_vertical_object_placement_relative_to_notes(mung_segno, graph)
    )

    return Segno(mung_segno.id, subevent, placement)
