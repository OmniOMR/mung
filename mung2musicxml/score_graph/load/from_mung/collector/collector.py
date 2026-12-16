from __future__ import annotations

from typing import Generic, TypeVar

from mung import Node, NotationGraph
from mung2musicxml.logger import logger
from mung2musicxml.score_graph.graph.scene_object import SceneObject

from .function_tags import _constructor_is_single_sub, _constructor_needs_graph
from .guard import _construction_guard
from .record import CollectorRecord, _InternalCollectorRecord

T = TypeVar("T")


class SGObjectCollector(Generic[T]):
    """
    Temporarily links large objects in a MuNG score
    (slurs, beams, ...) to Score Graph Subevents.
    """

    def __init__(
        self,
        records: list[CollectorRecord[T]] | None = None,
        critical_class_type: set[type[SceneObject]] | None = None,
    ) -> None:
        if records is None:
            records = []
        if critical_class_type is None:
            critical_class_type = set()

        self._records: list[_InternalCollectorRecord[T]] = [
            _InternalCollectorRecord.from_record(r) for r in records
        ]
        for rec in self._records:
            if rec.type_ in critical_class_type:
                rec.is_critical = True

        self._index: dict[type[SceneObject], _InternalCollectorRecord[T]] = {
            r.type_: r for r in self._records
        }

    def collect_nodes(self, node: Node, graph: NotationGraph):
        """
        Collects all objects specified in records that are children
        of `node`.
        """
        for rec in self._records:
            found = graph.children(node, class_filter=rec.class_names)
            rec.found_nodes.extend(found)

    def add_score_object(self, subevent: T) -> None:
        """
        Registers `subevent` to all found objects.
        """
        for rec in self._records:
            for node in rec.found_nodes:
                rec.subevents_by[node].add(subevent)
            rec._reset_found()

    def score_objects_by(self, type_: type[SceneObject]) -> dict[Node, set[T]]:
        """
        Retrieve all objects linked to a subevent by the objects type.
        """
        return self._index[type_].subevents_by

    def _run_constructor_impl(
        self, rec: _InternalCollectorRecord, graph: NotationGraph
    ) -> None:
        if rec.constructor is None:
            logger.warning(f"Constructor for '{rec.type_.__name__}' not specified")
            return

        _single_sub = _constructor_is_single_sub(rec.constructor)
        _needs_graph = _constructor_needs_graph(rec.constructor)

        for mung_node, subevents in rec.subevents_by.items():
            if _single_sub:
                for sub in subevents:
                    if _needs_graph:
                        args = (mung_node, sub, graph)
                    else:
                        args = (mung_node, sub)

                    with _construction_guard(mung_node, rec.type_, rec.is_critical):
                        rec.constructor(*args)  # type: ignore

            else:
                if _needs_graph:
                    args = (mung_node, list(subevents), graph)
                else:
                    args = (mung_node, list(subevents))

                with _construction_guard(mung_node, rec.type_, rec.is_critical):
                    rec.constructor(*args)  # type: ignore

    def run_constructor(
        self, type_: type[SceneObject], graph: NotationGraph, is_critical: bool = False
    ) -> None:
        rec = self._index[type_]
        self._run_constructor_impl(rec, graph)

    def run_constructors(self, graph: NotationGraph) -> None:
        for rec in self._records:
            self._run_constructor_impl(rec, graph)
