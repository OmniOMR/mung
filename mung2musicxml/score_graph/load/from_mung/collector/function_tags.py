from collections.abc import Callable
from typing import TypeVar

from .types import SGConstructor

F = TypeVar("F", bound=Callable)

_CONSTRUCTOR_NEED_GRAPH: set[Callable] = set()
_CONSTRUCTOR_IS_SINGLE_SUBEVENT: set[Callable] = set()


def needs_graph(fn: F) -> F:
    _CONSTRUCTOR_NEED_GRAPH.add(fn)
    return fn


def _constructor_needs_graph(fn: Callable) -> bool:
    return fn in _CONSTRUCTOR_NEED_GRAPH


def single_subevent(fn: F) -> F:
    _CONSTRUCTOR_IS_SINGLE_SUBEVENT.add(fn)
    return fn


def _constructor_is_single_sub(fn: SGConstructor):
    return fn in _CONSTRUCTOR_IS_SINGLE_SUBEVENT
