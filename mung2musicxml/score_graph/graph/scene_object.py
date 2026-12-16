"""
This module implements a basic Scene Object.

Inspired by Jiri Mayer's work.
URL: https://github.com/OMR-Research/Smashcima/blob/main/smashcima/scene/semantic/Pitch.py
"""

from typing import Any, TypeVar, Optional
from collections.abc import Callable
from dataclasses import dataclass, field
from abc import ABCMeta

U = TypeVar("U")


class _Dummy:
    """
    Dummy class: When you get any attribute, it returns that attributes name
    """

    def __getattribute__(self, name: str) -> Any:
        return name


def nameof_via_dummy(examined_type: type[U], probe: Callable[[U], Any]) -> str:
    """Get the name of an object property via a lambda function by substituting
    a dummy instance instead of the real examined type.

    Can be used like this:
    nameof_via_dummy(MyType, lambda my_type: my_type.my_property)
    """
    return str(probe(_Dummy()))  # type: ignore


T = TypeVar("T", bound="SceneObject")


class SceneRelationshipResolutionException(Exception):
    """Thrown by the `.of`, `.many_of`, and `.of_or_none` query methods"""

    pass


@dataclass
class Link:
    """Describes a named, oriented link between two scene objects"""

    source: "SceneObject"
    target: "SceneObject"
    name: str

    def __init__(self, source: "SceneObject", target: "SceneObject", name: str):
        self.source = source
        self.target = target
        self.name = name

    def __eq__(self, other) -> bool:
        if not isinstance(other, Link):
            return False
        if self.source is not other.source:
            return False
        if self.target is not other.target:
            return False
        if self.name != other.name:
            return False
        return True

    def __repr__(self) -> str:
        return (
            f"{self.source.__class__.__name__}-->" + f"{self.target.__class__.__name__}"
        )

    def attach(self):
        """Add the link into the graph"""
        self.source.outlinks.append(self)
        self.target.inlinks.append(self)

    def detach(self):
        """Remove the link from the graph"""
        self.source.outlinks.remove(self)
        self.target.inlinks.remove(self)


class _SceneObjectMeta(ABCMeta):
    """Rolls back graph links if constructing a scene object fails."""

    def __call__(cls, *args, **kwargs):
        obj = cls.__new__(cls)
        try:
            obj.__init__(*args, **kwargs)  # also runs __post_init__
        except BaseException:
            obj._detach_all_links()
            raise  # keep the original exception and traceback
        return obj


@dataclass
class SceneObject(metaclass=_SceneObjectMeta):
    id: int | None
    # no default_factory: __init__ must not create or overwrite these
    inlinks: list[Link] = field(init=False, repr=False)
    outlinks: list[Link] = field(init=False, repr=False)

    def __new__(cls, *args, **kwargs):
        obj = super().__new__(cls)
        object.__setattr__(obj, "inlinks", [])
        object.__setattr__(obj, "outlinks", [])
        return obj

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "inlinks":
            pass
        elif name == "outlinks":
            pass
        elif isinstance(value, SceneObject):
            self._destroy_outlinks_for(name)
            Link(source=self, target=value, name=name).attach()
        elif isinstance(value, list) or isinstance(value, set):
            # TODO: hook into mutation methods or freeze the instances!
            self._destroy_outlinks_for(name)
            for item in value:
                if isinstance(item, SceneObject):
                    Link(source=self, target=item, name=name).attach()
        else:
            self._destroy_outlinks_for(name)

        super().__setattr__(name, value)

    def _destroy_outlinks_for(self, name: str):
        for link in list(self.outlinks):
            if link.name == name:
                link.detach()

    def _detach_all_links(self) -> None:
        # getattr: __init__ may fail before these lists exist
        links = getattr(self, "outlinks", []) + getattr(self, "inlinks", [])
        for link in links:
            link.detach()

    @property
    def id_int(self) -> int:
        if self.id is None:
            raise ValueError
        return self.id

    ########################
    # Relationship queries #
    ########################

    @classmethod
    def _of_impl(
        cls: type[T], subject: "SceneObject", name_probe: Callable[[T], Any]
    ) -> tuple[list[T], str]:
        name = nameof_via_dummy(cls, name_probe)
        return (
            [
                link.source
                for link in subject.inlinks
                if isinstance(link.source, cls) and (name is None or link.name == name)
            ],
            name,
        )

    @classmethod
    def of(cls: type[T], subject: "SceneObject", name_probe: Callable[[T], Any]) -> T:
        """Uses scene graph links to resolve a `cls` type instance linking
        to `subject` via a field name resolved from the `name_probe`.
        Raises an exception if there is no scene object to be found or
        if there are more than one object found.

        :param subject: The inlinked object we start from.
        :param name_probe: Lambda that given a `cls` type (dummy) instance
            returns the field to be used for link name. It can also return string
            to be used directly as the link name.
        :returns: An outlinked object, linking to `subject` via `name`.
        """
        if subject is None:
            raise ValueError("Passed in subject cannot be None")

        candidates, name = cls._of_impl(subject, name_probe)

        if len(candidates) > 1:
            raise SceneRelationshipResolutionException(
                f"There are more than one {cls} linking to "
                + f"{subject} via name {name}."
            )

        if len(candidates) == 0:
            raise SceneRelationshipResolutionException(
                f"There are no {cls} linking to " + f"{subject} via name {name}."
            )

        return candidates[0]

    @classmethod
    def of_or_none(
        cls: type[T], subject: Optional["SceneObject"], name_probe: Callable[[T], Any]
    ) -> Optional[T]:
        """Uses scene graph links to resolve a `cls` type instance linking
        to `subject` via a field name resolved from the `name_probe`.
        If there is no such object found, it returns None.
        Raises an exception if there are more than one object found.

        :param subject: The inlinked object we start from.
        :param name_probe: Lambda that given a `cls` type (dummy) instance
            returns the field to be used for link name. It can also return string
            to be used directly as the link name.
        :returns: An outlinked object, linking to `subject` via `name` or `None`.
        """
        if subject is None:
            return None

        candidates, name = cls._of_impl(subject, name_probe)

        if len(candidates) > 1:
            raise SceneRelationshipResolutionException(
                f"There are more than one {cls} linking to "
                + f"{subject} via name {name}."
            )

        if len(candidates) == 0:
            return None

        return candidates[0]

    @classmethod
    def many_of(
        cls: type[T], subject: "SceneObject", name_probe: Callable[[T], Any]
    ) -> list[T]:
        """Uses scene graph links to resolve a list of `cls` type instances
        linking to `subject` via a field name resolved from the `name_probe`.

        :param subject: The inlinked object we start from.
        :param name_probe: Lambda that given a `cls` type (dummy) instance
            returns the field to be used for link name. It can also return string
            to be used directly as the link name.
        :returns: A list of outlinked objects, linking to `subject` via `name`.
        """
        if subject is None:
            raise ValueError("Passed in subject cannot be None")

        candidates, _ = cls._of_impl(subject, name_probe)

        return candidates
