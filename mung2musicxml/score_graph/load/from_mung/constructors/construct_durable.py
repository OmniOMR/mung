from mung import Node, NotationGraph
from mung.constants import ClassNameConstants as C
from mung.constants import InferenceEngineConstants as I
from mung2musicxml.logger import logger
from mung2musicxml.score_graph.graph import *

from .construct_note import construct_note
from .construct_repeat import construct_repeat
from .construct_rest import construct_rest


def construct_durable(durable: Node, graph: NotationGraph) -> Note | Rest | RepeatBar:

    if durable.class_name in I.NONGRACE_NOTEHEAD_CLASS_NAMES:
        return construct_note(durable, graph)

    elif durable.class_name in I.REST_CLASS_NAMES:
        return construct_rest(durable, graph)

    elif durable.class_name == C.Repeat.REPEAT_1_BAR:
        logger.info(f"Constructing {RepeatBar.__name__} based on {durable}")
        return construct_repeat(durable, graph)

    raise ValueError(f"Unknown durable type: {durable}")
