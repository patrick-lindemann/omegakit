from typing import Any, ClassVar

from typing_extensions import Self, is_typeddict

from omegakit._core.errors import SchemaDefinitionError
from omegakit._core.features import is_kind

# The default of the `kind` and `schema` keywords, which keeps the parent's value
_INHERITED: Any = object()


class Configurable:
    """A class that a config builds through `from_config`, checked by its schema.

    A subclass names the `$kind` of the files it reads and its schema in the class
    keywords `kind` and `schema`.
    """

    # Set only by the class keywords. The trailing underscore keeps them apart from a
    # field or attribute of a subclass.
    _kind_: ClassVar[str | None] = None
    _schema_: ClassVar[type | None] = None

    def __init_subclass__(
        cls, *, kind: str | None = _INHERITED, schema: type | None = _INHERITED
    ) -> None:
        """Set the kind and the schema of a subclass.

        Args:
            kind: The `$kind` of the files that the class reads, or `None` for none.
                Defaults to the kind of the parent class.
            schema: The `TypedDict` that checks the keys of the config, or `None` for
                none. Defaults to the schema of the parent class.

        Raises:
            SchemaDefinitionError: If `kind` is neither a non-empty string without
                surrounding spaces nor `None`, or `schema` is neither a `TypedDict`
                nor `None`.
        """
        super().__init_subclass__()
        if kind is not _INHERITED:
            if kind is not None and not is_kind(kind):
                raise SchemaDefinitionError(
                    f"The kind of `{cls.__qualname__}` must be a non-empty string "
                    f"without surrounding spaces, not `{kind!r}`."
                )
            cls._kind_ = kind
        if schema is not _INHERITED:
            if schema is not None and not is_typeddict(schema):
                raise SchemaDefinitionError(
                    f"The schema of `{cls.__qualname__}` must be a `TypedDict`, "
                    f"not `{schema!r}`."
                )
            cls._schema_ = schema

    @classmethod
    def from_config(cls, config: Any, **kwargs: Any) -> Self:
        """Make an instance from the arguments that a config gives.

        The keyword arguments win over the arguments of the config.

        Args:
            config: The arguments of the config.
            **kwargs: Further arguments.

        Returns:
            The instance.
        """
        return cls(**{**config, **kwargs})


def get_kind(cls: type[Configurable]) -> str | None:
    """Get the `$kind` of the files that a class reads.

    Args:
        cls: The class.

    Returns:
        The kind that the class keyword `kind` set, or `None` if it set none.
    """
    return cls._kind_
