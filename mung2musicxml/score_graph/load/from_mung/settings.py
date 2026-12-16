from dataclasses import dataclass, field

from ...graph import Beam, SceneObject, TremoloBeam, Tuplet


@dataclass
class MuNG_LoadSettings:
    critical_class_types: set[type[SceneObject]] = field(
        default_factory=lambda: {Beam, Tuplet, TremoloBeam}
    )
    measure_index_start: int = 1
    voice_limit: int = 8
    lyrics_unisono_character: str = "//"
