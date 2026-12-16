from collections.abc import Callable
from typing import TypeAlias, TypeVar

from mung import Node, NotationGraph
from mung2musicxml.score_graph.graph import SceneObject

T = TypeVar("T")

SGConstructor: TypeAlias = (
    Callable[[Node, list[T], NotationGraph], list[SceneObject] | SceneObject | None]
    | Callable[[Node, list[T]], list[SceneObject] | SceneObject | None]
    | Callable[[Node, T, NotationGraph], list[SceneObject] | SceneObject | None]
    | Callable[[Node, T], list[SceneObject] | SceneObject | None]
)
