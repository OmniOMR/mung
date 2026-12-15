from mung import Node
import math
import numpy as np

from ..logger import logger

STAFF_POSITIONS_COUNT = 11
STAFFLINE_DELTAS = list(range(-5, 5 + 1))


def first_and_last_one(
    arr: np.ndarray,
) -> tuple[int, int] | tuple[None, None]:
    """
    Indices of the first and last one in `arr`,
    `(None, None)` if there are no ones in `arr`.
    """
    indices = np.flatnonzero(arr)

    if len(indices) > 0:
        first, last = indices[0], indices[-1]
    else:
        first, last = None, None

    return first, last


def _first_and_last_strict(
    staff: Node,
    column_index: int,
    one_top: int | None,
    one_bottom: int | None,
    strict: bool,
) -> tuple[int, int]:
    if one_top is None or one_bottom is None:
        msg = (
            f"{staff} mask is broken or empty at mask column index {column_index}, "
            "working with bounding box height."
        )

        if strict:
            raise ValueError(msg)
        else:
            logger.warning(msg)
            return 0, staff.height
    return one_top, one_bottom


def clamp(value: float, min_: float, max_: float) -> float:
    """
    Clamps value between `min_` and `max_`.
    """

    return max(min_, min(max_, value))


def clamp_relative_pitch(value: float) -> float:
    """
    `value` clamped to available relative pitches.
    """

    return clamp(value, min_=min(STAFFLINE_DELTAS), max_=max(STAFFLINE_DELTAS))


def round_away_from_zero(value: float) -> int:
    """
    1.3 => 0, -1.3 => -1, 2.6 => 3, -2.6 => -3.
    """

    return math.floor(value + 0.5) if value >= 0 else math.ceil(value - 0.5)


def staffline_delta_from_staff_mask(
    staff: Node,
    notehead: Node,
    strict: bool = False,
) -> int:
    """
    Compute staffline delta from `staff` mask a notehead position.
    """
    assert staff.mask is not None

    center_top, center_left = notehead.middle
    mask_offset_left = center_left - staff.left

    mask_offset_left = int(clamp(mask_offset_left, 0, staff.width - 1))

    mask_column = staff.mask[..., mask_offset_left]
    one_top, one_bottom = first_and_last_one(mask_column)

    one_top, one_bottom = _first_and_last_strict(
        staff, mask_offset_left, one_top, one_bottom, strict
    )

    height = one_bottom - one_top

    segment_size = height / 8
    note_pitch_from_top = (center_top - (staff.top + one_top)) / segment_size
    relative_pitch = round_away_from_zero(clamp_relative_pitch(4 - note_pitch_from_top))

    return relative_pitch
