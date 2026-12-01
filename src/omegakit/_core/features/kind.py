from pathlib import Path
from typing import Any, cast

from omegaconf import Container, DictConfig, Node

from omegakit._core.errors import ConfigKindError
from omegakit._core.utils.describe import get_full_key
from omegakit._core.utils.walk import walk

from .meta import META_KEY

KIND_KEY = "$kind"
"""The key at the root of a file that names what the file is."""

# The value of `INCLUDE_KEY`, which would be a circular import here
_INCLUDE_PREFIX = "~include"


def is_kind(value: Any) -> bool:
    """Check whether a value can be a kind.

    Args:
        value: The value.

    Returns:
        `True` for a non-empty string without surrounding spaces.
    """
    return isinstance(value, str) and bool(value) and value == value.strip()


def pop_kind(config: DictConfig, file_path: Path) -> str | None:
    """Remove the root `$kind` of a file's config and return it.

    Args:
        config: The file's config, as loaded from YAML.
        file_path: The file.

    Returns:
        The kind, or `None` if the root has none.

    Raises:
        ConfigKindError: If `$kind` is not a kind written out.
    """
    node = config._get_node(KIND_KEY)
    if node is None:
        return None
    if isinstance(node, Container):
        written = "a mapping" if isinstance(node, DictConfig) else "a list"
    else:
        value = node._value()
        if (
            is_kind(value)
            and not node._is_missing()
            and not node._is_interpolation()
            and value.split(maxsplit=1)[0] != _INCLUDE_PREFIX
        ):
            del config[KIND_KEY]
            return value
        written = f"`{value!r}`"
    raise ConfigKindError(
        f"`{KIND_KEY}` must be a non-empty string without surrounding spaces, "
        f"written out, such as `{KIND_KEY}: Manifest`, not {written}.",
        KIND_KEY,
        file_path,
    )


def find_kind_key(node: Node) -> str | None:
    """Find a `$kind` key in a node or below it, outside `$meta`.

    Args:
        node: The node to search.

    Returns:
        The full key of the first `$kind` found, or `None` if there is none.
    """
    for child in walk(node):
        if child._key() == KIND_KEY and not _is_in_meta(child, node):
            return get_full_key(child)
    return None


def _is_in_meta(node: Node, root: Node) -> bool:
    while node is not root:
        if node._key() == META_KEY:
            return True
        node = cast(Node, node._get_parent())
    return False
