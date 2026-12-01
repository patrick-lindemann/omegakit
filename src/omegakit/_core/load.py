from pathlib import Path
from typing import Any

from omegaconf import DictConfig

from .errors import ConfigFileSyntaxError, ConfigKindError
from .features import (
    KIND_KEY,
    apply_each,
    apply_overrides,
    find_kind_key,
    merge_bases,
    read_kind,
    remove_meta,
    resolve_includes,
)
from .utils.path import PathLike, resolve_path
from .utils.yaml import load_yaml


def load_config(  # noqa: DOC503
    file_path: PathLike,
    overrides: DictConfig | dict[str, Any] | list[str] | None = None,
    keep_meta: bool = False,
    include_root: PathLike | None = None,
    kind: str | None = None,
) -> DictConfig:
    """Load a config file and assemble it.

    The root `$kind` is read and removed first. Then the includes are resolved,
    `$base` and `$each` are merged, the overrides are applied and `$meta` is removed.

    Args:
        file_path: The YAML config file.
        overrides: A mapping, or a list of `key=value` strings applied in order.
            Defaults to `None`.
        keep_meta: Whether to keep the `$meta` keys. Defaults to `False`.
        include_root: The directory that every `~include` must stay under. Defaults to
            `None`, in which case any file may be included.
        kind: The `$kind` that the root of `file_path` must have. Defaults to `None`,
            in which case any kind or none is accepted.

    Returns:
        The assembled config, without `$kind`.

    Raises:
        ConfigFileNotFoundError: If `file_path` or an included file does not exist.
        ConfigFilePermissionError: If a config file may not be read.
        ConfigFileSyntaxError: If a config file is no valid YAML, or the root of
            `file_path` is no mapping.
        ConfigKindError: If the root `$kind` is malformed, missing or not `kind`, or
            the assembled config has a `$kind` anywhere.
        ConfigIncludeError: If an `~include` cannot be resolved, or names a file
            outside `include_root`.
        ConfigMergeError: If a `$base` or `$each` cannot be merged.
        ConfigOverrideError: If an override cannot be parsed or applied, or sets
            `$kind`.
    """
    file_path = resolve_path(file_path)
    config = _load_root(file_path)
    file_kind = read_kind(config, file_path)
    if kind is not None and file_kind != kind:
        raise _make_kind_error(kind, file_kind, file_path)
    if file_kind is not None:
        del config[KIND_KEY]
    config = resolve_includes(config, file_path, include_root, copy=False)
    config = merge_bases(config, copy=False)
    config = apply_each(config, copy=False)
    if overrides is not None:
        config = apply_overrides(config, overrides, copy=False)
    full_key = find_kind_key(config)
    if full_key is not None:
        raise ConfigKindError(
            f"`{KIND_KEY}` may stand only at the root of a file, as written there. "
            "This one came from a `$base`, an `$each`, a YAML merge key or an inner "
            "node. Remove it.",
            full_key,
            file_path,
        )
    if not keep_meta:
        config = remove_meta(config, copy=False)
    return config


def load_kind(file_path: PathLike) -> str | None:  # noqa: DOC502
    """Read the `$kind` at the root of a config file, without assembling it.

    Args:
        file_path: The YAML config file.

    Returns:
        The kind, or `None` if the file has none.

    Raises:
        ConfigFileNotFoundError: If `file_path` does not exist.
        ConfigFilePermissionError: If `file_path` may not be read.
        ConfigFileSyntaxError: If `file_path` is no valid YAML or its root is no
            mapping.
        ConfigKindError: If the root `$kind` is not a non-empty string written out.
    """
    file_path = resolve_path(file_path)
    config = _load_root(file_path)
    return read_kind(config, file_path)


def _load_root(file_path: Path) -> DictConfig:
    config = load_yaml(file_path)
    if not isinstance(config, DictConfig):
        raise ConfigFileSyntaxError(
            f"Cannot load `{file_path}`: its root is a list, but the root of a config "
            "must be a mapping."
        )
    return config


def _make_kind_error(
    expected_kind: str, file_kind: str | None, file_path: Path
) -> ConfigKindError:
    if file_kind is None:
        return ConfigKindError(
            f"Expected a file of kind `{expected_kind}`, but the file has no "
            f"`{KIND_KEY}`. Add `{KIND_KEY}: {expected_kind}` as its first line.",
            file_path=file_path,
        )
    return ConfigKindError(
        f"Expected a file of kind `{expected_kind}`, but the file is of kind "
        f"`{file_kind}`.",
        KIND_KEY,
        file_path,
    )
