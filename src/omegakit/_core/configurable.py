from typing import Any, ClassVar

from typing_extensions import Self, is_typeddict

from omegakit._core.errors import SchemaDefinitionError

# The default of the `kind` and `schema` keywords, which keeps the parent's value
_INHERITED: Any = object()


class Configurable:
    """A class that a config builds through `from_config`, checked by its schema.

    A subclass names the `$kind` of the files it reads in the class keyword `kind`,
    and its schema in the class keyword `schema`, as in
    `class Model(Configurable, kind="Model", schema=ModelConfig)`. A keyword, unlike
    a class attribute, is checked by type checkers, and a misspelled one raises when
    the class is defined.
    """

    # Set through the class keyword `kind`, and shared by the instances of a class
    kind: ClassVar[str | None] = None
    _schema: ClassVar[type | None] = None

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
            SchemaDefinitionError: If `kind` is neither a non-empty string nor `None`,
                or `schema` is neither a `TypedDict` nor `None`.
        """
        super().__init_subclass__()
        if kind is not _INHERITED:
            if kind is not None and not (isinstance(kind, str) and kind.strip()):
                raise SchemaDefinitionError(
                    f"The kind of `{cls.__qualname__}` must be a non-empty string, "
                    f"not `{kind!r}`."
                )
            cls.kind = kind
        if schema is not _INHERITED:
            if schema is not None and not is_typeddict(schema):
                raise SchemaDefinitionError(
                    f"The schema of `{cls.__qualname__}` must be a `TypedDict`, "
                    f"not `{schema!r}`."
                )
            cls._schema = schema

    @classmethod
    def from_config(cls, config: Any, **kwargs: Any) -> Self:
        """Make an instance from the arguments that a config gives.

        The arguments of the config are built and checked against the schema. The
        keyword arguments, such as those given when a partial is called, win over them.

        Args:
            config: The arguments of the config.
            **kwargs: Further arguments.

        Returns:
            The instance.
        """
        return cls(**{**config, **kwargs})
