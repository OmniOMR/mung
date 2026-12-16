from mung import Node
from mung2musicxml.score_graph.graph import Fermata, FermataOrientationToken, Subevent

from ..collector import single_subevent


def _match_name_to_orientation(name: str) -> FermataOrientationToken:
    lw = name.lower()
    if lw.endswith("above"):
        return FermataOrientationToken.UPRIGHT
    elif lw.endswith("below"):
        return FermataOrientationToken.INVERTED
    else:
        raise ValueError(f"Unable to match {Fermata.__name__} {name}")


@single_subevent
def construct_fermata(mung_fermata: Node, sub: Subevent) -> Fermata:
    return Fermata(
        id=mung_fermata.id,
        parent=sub,
        type_=_match_name_to_orientation(mung_fermata.class_name),
    )
