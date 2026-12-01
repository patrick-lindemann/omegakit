from argparse import ArgumentError, ArgumentParser
from pathlib import Path

from typing_extensions import override

from omegakit._core.errors import QualifiedNameSyntaxError
from omegakit._core.load import load_config
from omegakit._core.schema import validate
from omegakit._core.utils.locate import locate

from ._routine import Arguments, Routine


class CheckArguments(Arguments):
    """The parsed arguments of `omegakit check`."""

    configs: list[Path]
    overrides: list[str] | None
    schema: str | None
    kind: str | None
    allow_missing: bool
    include_root: Path | None


class CheckRoutine(Routine[CheckArguments]):
    """Load and validate config files."""

    name = "check"
    help = "load and validate config files"
    description = "Load and validate config files."

    @override
    def add_arguments(self, parser: ArgumentParser) -> None:
        """Add the `check` arguments to its parser.

        Args:
            parser: The parser of `check`.
        """
        parser.add_argument(
            "configs",
            nargs="+",
            type=Path,
            metavar="CONFIG",
            help="config files",
        )
        parser.add_argument(
            "--overrides",
            action="extend",
            nargs="+",
            metavar="KEY=VALUE",
            help="set values in every file, such as model.depth=3",
        )
        parser.add_argument(
            "--schema",
            metavar="QUALIFIED_NAME",
            help="class the root of every file must match, such as myapp.AppConfig",
        )
        parser.add_argument(
            "--kind",
            metavar="NAME",
            help="$kind that every file must have, such as Manifest",
        )
        parser.add_argument(
            "--allow-missing",
            action="store_true",
            help="accept ???, required fields that are not given and interpolations "
            "to missing or unknown keys, as in a file that others complete",
        )
        parser.add_argument(
            "--include-root",
            type=Path,
            metavar="DIR",
            help="reject any ~include of a file outside DIR",
        )

    @override
    def run(self, args: CheckArguments) -> None:
        """Load and validate each config file named in `args`.

        Args:
            args: The parsed `check` arguments.

        Raises:
            ArgumentError: If `--include-root` is not a directory, or `--schema`
                cannot be imported or is not a class.
            SystemExit: With status 1 if a config file is invalid.
        """
        if args.include_root is not None and not args.include_root.is_dir():
            raise ArgumentError(
                None, f"--include-root {args.include_root} is not a directory"
            )
        schema = None
        if args.schema is not None:
            try:
                schema = locate(args.schema)
            except (QualifiedNameSyntaxError, ImportError) as error:
                raise ArgumentError(None, f"cannot import --schema: {error}") from error
            if not isinstance(schema, type):
                raise ArgumentError(None, f"--schema {args.schema} is not a class")
        invalid = 0
        for path in args.configs:
            try:
                config = load_config(
                    path,
                    overrides=args.overrides,
                    include_root=args.include_root,
                    kind=args.kind,
                )
                validate(config, schema, allow_missing=args.allow_missing)
            # A module that exits while it is imported must not pass the check.
            except (Exception, SystemExit) as error:
                invalid += 1
                self.report_failure(path, error)
        if invalid:
            raise SystemExit(1)
