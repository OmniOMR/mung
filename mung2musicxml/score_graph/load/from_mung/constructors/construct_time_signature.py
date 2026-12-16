from fractions import Fraction

from mung import Node, NotationGraph
from mung.interpret import (
    BasicTimeSignatureInterpreter,
    TimeSignatureInterpreter,
    TimeSigStruct,
)
from mung2musicxml.score_graph.graph import (
    TimeSeparatorToken,
    TimeSignature,
    TimeSymbolToken,
)


def construct_time_signature(
    mung_time_sig: Node,
    onset: Fraction,
    graph: NotationGraph,
    time_sig_interpreter: TimeSignatureInterpreter | None = None,
) -> TimeSignature | None:
    if time_sig_interpreter is None:
        time_sig_interpreter = BasicTimeSignatureInterpreter()
    tss = time_sig_interpreter.interpret_time_signature(mung_time_sig, graph)

    if tss is None:
        return None

    return TimeSignature(
        id=mung_time_sig.id,
        fractional_onset_=onset,
        numerator=tss.numerator,
        denominator=tss.denominator,
        symbol_type=_get_time_sig_symbol_token(tss),
        separator_type=_get_separator_token(tss),
    )


def _get_time_sig_symbol_token(time_sig: TimeSigStruct) -> TimeSymbolToken:
    if time_sig.is_common:
        return TimeSymbolToken.COMMON
    elif time_sig.is_common_cut:
        return TimeSymbolToken.CUT
    elif time_sig.is_single_number:
        return TimeSymbolToken.SINGLE_NUMBER
    return TimeSymbolToken.NORMAL


def _get_separator_token(time_sig: TimeSigStruct) -> TimeSeparatorToken:
    if time_sig.has_slash:
        return TimeSeparatorToken.HORIZONTAL
    else:
        return TimeSeparatorToken.NONE
