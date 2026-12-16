from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Generic, TypeVar

from mung import Node
from mung2musicxml.score_graph.graph import SceneObject

from .types import SGConstructor

T = TypeVar("T")


@dataclass
class CollectorRecord(Generic[T]):
    type_: type[SceneObject]
    class_names: Iterable[str | StrEnum] | str | StrEnum
    constructor: SGConstructor[T] | None
    is_critical: bool = False


@dataclass
class _InternalCollectorRecord(CollectorRecord, Generic[T]):
    found_nodes: list[Node] = field(default_factory=list)
    subevents_by: defaultdict[Node, set[T]] = field(
        default_factory=lambda: defaultdict(set)
    )

    @classmethod
    def from_record(cls, record: CollectorRecord) -> _InternalCollectorRecord:
        return cls(
            type_=record.type_,
            class_names=record.class_names,
            constructor=record.constructor,
            is_critical=record.is_critical,
        )

    def _reset_found(self) -> None:
        self.found_nodes.clear()
