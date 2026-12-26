import os
from pathlib import Path
from typing import Any

import yaml
from omegaconf import DictConfig, ListConfig, OmegaConf
from omegaconf._yaml import _DEFAULT_MAX_YAML_EXPANDED_NODES, get_yaml_loader

from omegakit._core.errors import (
    ConfigFileNotFoundError,
    ConfigFilePermissionError,
    ConfigFileSyntaxError,
)

from .describe import describe_error

DEFAULT_MAX_NODES = _DEFAULT_MAX_YAML_EXPANDED_NODES
"""OmegaConf's default limit: `OMEGACONF_MAX_YAML_EXPANDED_NODES` if set, else
10,000."""


def load_yaml(  # noqa: DOC503
    file_path: Path, max_nodes: int | None = DEFAULT_MAX_NODES
) -> DictConfig | ListConfig:
    """Load a YAML file as a config, without assembling it.

    Args:
        file_path: The file.
        max_nodes: The most YAML nodes that the file may hold, with every alias
            expanded. Defaults to `DEFAULT_MAX_NODES`. `None` sets no limit.

    Returns:
        The config.

    Raises:
        ConfigFileNotFoundError: If `file_path` is not a file.
        ConfigFilePermissionError: If the file may not be read.
        OSError: If reading the file fails otherwise.
        ConfigFileSyntaxError: If the file cannot be parsed.
    """
    if not os.path.isfile(file_path):
        not_found_error = ConfigFileNotFoundError(f"`{file_path}` is not a file.")
        # Handlers of a builtin `OSError` read the file from `filename`
        not_found_error.filename = str(file_path)
        raise not_found_error
    try:
        return OmegaConf.load(file_path, max_yaml_expanded_nodes=max_nodes)
    except PermissionError as error:
        permission_error = ConfigFilePermissionError(f"Cannot read `{file_path}`.")
        permission_error.filename = str(file_path)
        raise permission_error from error
    # PyYAML and OmegaConf raise assorted builtin errors for invalid content
    except Exception as error:
        # A failing disk or a file that vanished is no mistake in the content. For a
        # file that holds a single number, OmegaConf raises an `OSError` without an
        # error number.
        if isinstance(error, OSError) and error.errno is not None:
            raise
        raise ConfigFileSyntaxError(
            f"Cannot parse `{file_path}`: {describe_error(error)}"
        ) from error


def parse_yaml(file_path: Path, max_nodes: int | None = DEFAULT_MAX_NODES) -> Any:  # noqa: DOC502
    """Parse a YAML file by the rules of `load_yaml`, without making a config of it.

    Args:
        file_path: The file.
        max_nodes: The most YAML nodes that the file may hold, with every alias
            expanded. Defaults to `DEFAULT_MAX_NODES`. `None` sets no limit.

    Returns:
        The parsed value, in which the uses of an alias share one object.

    Raises:
        OSError: If the file cannot be read.
        ValueError: If the file is not UTF-8, or `max_nodes` is invalid.
        yaml.YAMLError: If the file is no valid YAML.
    """
    loader = get_yaml_loader(max_yaml_expanded_nodes=max_nodes)
    with file_path.open(encoding="utf-8") as file:
        return yaml.load(file, Loader=loader)


def validate_max_nodes(max_nodes: Any) -> None:
    """Check that a limit of YAML nodes is `None` or a positive integer.

    Args:
        max_nodes: The limit.

    Raises:
        ValueError: If `max_nodes` is neither `None` nor a positive integer.
    """
    if max_nodes is None:
        return
    if not isinstance(max_nodes, int) or isinstance(max_nodes, bool) or max_nodes <= 0:
        raise ValueError(
            f"`max_nodes` must be a positive integer or `None`, not `{max_nodes!r}`."
        )
