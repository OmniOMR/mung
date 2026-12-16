from mung import Node, NotationGraph
from mung.constants import ClassNameConstants as C
from mung.constants import InferenceEngineConstants as I
from mung2musicxml.logger import logger
from mung2musicxml.score_graph.graph import *

from ..utils import (
    get_duration_beats,
    get_duration_beats_w_m,
    get_note_stem_orientation,
    get_onset_beats,
    get_pitch,
)
from .construct_accidental import construct_accidental_for_notehead
from .construct_dots import construct_dots_for_durable_like


def _note_type_from_node(node: Node) -> NoteTypeValue:
    match node.class_name:
        case C.Noteheads.NOTEHEAD_WHOLE:
            return NoteTypeValue.WHOLE
        case _:
            return NoteTypeValue.from_fraction(get_duration_beats_w_m(node))


def construct_note(durable: Node, graph: NotationGraph) -> Note:
    stem_orientation = get_note_stem_orientation(durable, graph)
    note_type = _note_type_from_node(durable)
    if stem_orientation is StemValueToken.NONE and note_type.has_stem():
        beams_and_flags = graph.children(durable, I.FLAGS_AND_BEAMS)
        direction = sum(
            durable.vertical_center - bf.vertical_center for bf in beams_and_flags
        )
        if direction >= 0:
            stem_orientation = StemValueToken.UP
        else:
            stem_orientation = StemValueToken.DOWN
        logger.warning(
            f"Stem for {durable} was not found, "
            f"inferred stem orientation {stem_orientation} from beams and flags."
        )

    n = Note(
        id=durable.id,
        fractional_duration_=get_duration_beats(durable),
        type_=note_type,
        fractional_onset_=get_onset_beats(durable),
        pitch=get_pitch(durable),
        stem_orientation=stem_orientation,
    )

    construct_dots_for_durable_like(durable, n, graph)
    construct_accidental_for_notehead(durable, n, graph)
    return n
