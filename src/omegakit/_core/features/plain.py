from collections.abc import Collection
from typing import Any

from ._keys import INCLUDE_KEY


class NotPlainError(Exception):
    """An error for a value that only a config can hold or resolve."""


def copy_plain(value: Any, allowed_keys: Collection[str] = ()) -> Any:
    """Copy a parsed YAML value that a config would give back unchanged.

    Only what is known to be plain passes, so a new `$` or `~` key needs no change here.

    Args:
        value: The value.
        allowed_keys: The `$` keys that `value` itself, but no value below it, may
            have. Defaults to none.

    Returns:
        The copy, in which no two containers are the same object.

    Raises:
        NotPlainError: If the value holds an interpolation, a `???`, an `~include`, a
            key that starts with `$` or `~`, or a type that needs a config's checks.
    """
    # Exact types, because a config treats some subclasses in its own way
    value_type = type(value)
    if value_type is str:
        if "${" in value or value == "???" or value.startswith(INCLUDE_KEY):
            raise NotPlainError
        return value
    if value_type is dict:
        for key in value:
            if type(key) is not str or (
                key.startswith(("$", "~")) and key not in allowed_keys
            ):
                raise NotPlainError
        return {key: copy_plain(item) for key, item in value.items()}
    if value_type is list:
        return [copy_plain(item) for item in value]
    if value is None or value_type in (bool, int, float):
        return value
    raise NotPlainError
