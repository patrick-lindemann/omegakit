from pathlib import Path
from typing import Any, cast

from omegaconf import DictConfig, OmegaConf
from omegaconf.errors import MissingMandatoryValue, OmegaConfBaseException

from .errors import ConfigFileSyntaxError, ConfigKindError, ConfigLoadError
from .features import (
    KIND_KEY,
    META_KEY,
    apply_each,
    apply_overrides,
    copy_plain,
    find_kind_key,
    is_kind,
    merge_bases,
    pop_kind,
    remove_meta,
    resolve_includes,
)
from .utils.describe import describe_error
from .utils.path import PathLike, resolve_path
from .utils.yaml import DEFAULT_MAX_NODES, load_yaml, parse_yaml, validate_max_nodes


def load_config(  # noqa: DOC503
    file_path: PathLike,
    overrides: DictConfig | dict[str, Any] | list[str] | None = None,
    keep_meta: bool = False,
    include_root: PathLike | None = None,
    kind: str | None = None,
    max_nodes: int | None = DEFAULT_MAX_NODES,
) -> DictConfig:
    """Load a config file and assemble it.

    The root `$kind` is checked before the includes are resolved.

    Args:
        file_path: The YAML config file.
        overrides: A mapping, or a list of `key=value` strings applied in order.
            Defaults to `None`.
        keep_meta: Whether to keep the `$meta` keys. Defaults to `False`.
        include_root: The directory that every `~include` must stay under. Defaults to
            `None`, in which case any file may be included.
        kind: The `$kind` that the root of `file_path` must have. Defaults to `None`,
            in which case any kind or none is accepted.
        max_nodes: The most YAML nodes that each file may hold, with every alias
            expanded. Defaults to OmegaConf's limit, which is
            `OMEGACONF_MAX_YAML_EXPANDED_NODES` if set, else 10,000. `None` sets no
            limit.

    Returns:
        The assembled config, without `$kind`.

    Raises:
        ValueError: If `kind` is neither `None` nor a non-empty string without
            surrounding spaces, or `max_nodes` is neither `None` nor a positive
            integer.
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
    if kind is not None and not is_kind(kind):
        raise ValueError(
            "`kind` must be a non-empty string without surrounding spaces, not "
            f"`{kind!r}`."
        )
    validate_max_nodes(max_nodes)
    file_path = resolve_path(file_path)
    config = _load_root(file_path, max_nodes)
    file_kind = pop_kind(config, file_path)
    if kind is not None and file_kind is None:
        raise ConfigKindError(
            f"Expected a file of kind `{kind}`, but the file has no `{KIND_KEY}`. "
            f"Add `{KIND_KEY}: {kind}` as its first line.",
            file_path=file_path,
        )
    if kind is not None and file_kind != kind:
        raise ConfigKindError(
            f"Expected a file of kind `{kind}`, but the file is of kind `{file_kind}`.",
            KIND_KEY,
            file_path,
        )
    config = resolve_includes(
        config, file_path, include_root, copy=False, max_nodes=max_nodes
    )
    config = merge_bases(config, copy=False)
    config = apply_each(config, copy=False)
    if overrides is not None:
        config = apply_overrides(config, overrides, copy=False)
    full_key = find_kind_key(config)
    if full_key is not None:
        raise ConfigKindError(
            f"`{KIND_KEY}` may stand only at the root of a file, as written there. "
            "This one came from a `$base`, an `$each` or an inner node. Remove it.",
            full_key,
            file_path,
        )
    if not keep_meta:
        config = remove_meta(config, copy=False)
    return config


def load_container(  # noqa: DOC503
    file_path: PathLike,
    overrides: DictConfig | dict[str, Any] | list[str] | None = None,
    keep_meta: bool = False,
    include_root: PathLike | None = None,
    kind: str | None = None,
    max_nodes: int | None = DEFAULT_MAX_NODES,
) -> dict[Any, Any]:
    """Load a config file as a plain `dict`, with every value resolved.

    The result is that of `load_config`, given to `OmegaConf.to_container` with
    `resolve=True` and `throw_on_missing=True`. A file that uses no feature of
    OmegaConf or omegakit is read without building a config, which is several times
    faster for a file of many values.

    Args:
        file_path: The YAML config file.
        overrides: A mapping, or a list of `key=value` strings applied in order.
            Defaults to `None`.
        keep_meta: Whether to keep the `$meta` keys. Defaults to `False`.
        include_root: The directory that every `~include` must stay under. Defaults to
            `None`, in which case any file may be included.
        kind: The `$kind` that the root of `file_path` must have. Defaults to `None`,
            in which case any kind or none is accepted.
        max_nodes: The most YAML nodes that each file may hold, with every alias
            expanded. Defaults to OmegaConf's limit, which is
            `OMEGACONF_MAX_YAML_EXPANDED_NODES` if set, else 10,000. `None` sets no
            limit.

    Returns:
        The assembled values as `dict` and `list`, without `$kind`.

    Raises:
        ValueError: If `kind` or `max_nodes` is invalid, as in `load_config`.
        ConfigLoadError: If `load_config` cannot load the file, or a value is `???` or
            cannot be resolved.
    """
    file_path = resolve_path(file_path)
    if overrides is None:
        container = _load_plain(file_path, keep_meta, kind, max_nodes)
        if container is not None:
            return container
    config = load_config(
        file_path,
        overrides=overrides,
        keep_meta=keep_meta,
        include_root=include_root,
        kind=kind,
        max_nodes=max_nodes,
    )
    try:
        container = OmegaConf.to_container(config, resolve=True, throw_on_missing=True)
    except MissingMandatoryValue as error:
        raise ConfigLoadError(
            "The value is `???`. Set it in the file or with an override.",
            error.full_key,
            file_path,
        ) from None
    except OmegaConfBaseException as error:
        raise ConfigLoadError(
            f"Cannot resolve the value: {describe_error(error)}",
            error.full_key,
            file_path,
        ) from error
    return cast(dict[Any, Any], container)


def load_kind(  # noqa: DOC502
    file_path: PathLike, max_nodes: int | None = DEFAULT_MAX_NODES
) -> str | None:
    """Read the `$kind` at the root of a config file, without assembling it.

    Args:
        file_path: The YAML config file.
        max_nodes: The most YAML nodes that the file may hold, with every alias
            expanded. Defaults to OmegaConf's limit, which is
            `OMEGACONF_MAX_YAML_EXPANDED_NODES` if set, else 10,000. `None` sets no
            limit.

    Returns:
        The kind, or `None` if the file has none.

    Raises:
        ValueError: If `max_nodes` is neither `None` nor a positive integer.
        ConfigFileNotFoundError: If `file_path` does not exist.
        ConfigFilePermissionError: If `file_path` may not be read.
        ConfigFileSyntaxError: If `file_path` is no valid YAML or its root is no
            mapping.
        ConfigKindError: If the root `$kind` is not a kind written out.
    """
    validate_max_nodes(max_nodes)
    file_path = resolve_path(file_path)
    config = _load_root(file_path, max_nodes)
    return pop_kind(config, file_path)


def _load_plain(
    file_path: Path, keep_meta: bool, kind: str | None, max_nodes: int | None
) -> dict[str, Any] | None:
    if not file_path.is_file():
        return None
    try:
        content = parse_yaml(file_path, max_nodes)
        container = copy_plain(content, allowed_keys=(KIND_KEY, META_KEY))
    # Whatever is wrong with the file or its content, `load_config` reports it
    except Exception:
        return None
    if not isinstance(container, dict):
        return None
    if KIND_KEY in container and not is_kind(container[KIND_KEY]):
        return None
    file_kind = container.pop(KIND_KEY, None)
    if kind is not None and file_kind != kind:
        return None
    if not keep_meta:
        container.pop(META_KEY, None)
    return container


def _load_root(file_path: Path, max_nodes: int | None) -> DictConfig:
    config = load_yaml(file_path, max_nodes)
    if not isinstance(config, DictConfig):
        raise ConfigFileSyntaxError(
            f"Cannot load `{file_path}`: its root is a list, but the root of a config "
            "must be a mapping."
        )
    return config
