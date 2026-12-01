from pathlib import Path
from typing import cast

from omegaconf import Container, DictConfig, ListConfig, Node

from omegakit._core.errors import ConfigKindError
from omegakit._core.utils.describe import get_full_key

from .meta import META_KEY

KIND_KEY = "$kind"
"""The key at the root of a file that names what the file is."""


def read_kind(config: DictConfig, file_path: Path) -> str | None:
    """Read the kind that the root of a file names, as written.

    Args:
        config: The file's config, as loaded from YAML.
        file_path: The file.

    Returns:
        The root `$kind`, or `None` if the root has none.

    Raises:
        ConfigKindError: If `$kind` is not a non-empty string written out.
    """
    node = config._get_node(KIND_KEY)
    if node is None:
        return None
    if isinstance(node, Container):
        written = "a mapping" if isinstance(node, DictConfig) else "a list"
    else:
        value = node._value()
        if (
            isinstance(value, str)
            and value.strip()
            and not node._is_missing()
            and not node._is_interpolation()
        ):
            return value
        written = f"`{value!r}`"
    raise ConfigKindError(
        f"`{KIND_KEY}` must be a non-empty string written out, such as "
        f"`{KIND_KEY}: Manifest`, not {written}.",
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
    if isinstance(node, DictConfig):
        keys = list(node.keys())
        if KIND_KEY in keys:
            return get_full_key(cast(Node, node._get_node(KIND_KEY)))
        children = [node._get_node(key) for key in keys if key != META_KEY]
    elif isinstance(node, ListConfig):
        children = [node._get_node(index) for index in range(len(node))]
    else:
        return None
    for child in children:
        full_key = find_kind_key(cast(Node, child))
        if full_key is not None:
            return full_key
    return None
