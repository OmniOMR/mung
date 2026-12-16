from contextlib import contextmanager

from mung import Node
from mung2musicxml.logger import logger

from ..utils import _log_object_creation


@contextmanager
def _construction_guard(mung_obj: Node, type_: type, critical: bool = False):
    result = None
    try:
        yield result
        if result is not None:
            _log_object_creation(result, mung_obj)
    except TypeError:
        raise
    except Exception as e:
        if not critical:
            logger.warning(
                f"Failed to create {type_.__name__} from {mung_obj}", exc_info=True
            )
        else:
            raise ValueError(
                f"Failed to create {type_.__name__} from {mung_obj}"
            ) from e
