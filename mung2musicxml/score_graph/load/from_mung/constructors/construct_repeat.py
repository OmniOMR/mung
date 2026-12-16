from mung import Node, NotationGraph
from mung2musicxml.score_graph.graph import *

from ..utils import get_duration_beats, get_onset_beats


def construct_repeat(durable: Node, graph: NotationGraph) -> RepeatBar:
    return RepeatBar(
        id=durable.id,
        type_=NoteTypeValue.NONE,
        fractional_duration_=get_duration_beats(durable),
        fractional_onset_=get_onset_beats(durable),
    )
