ARGS_KEY = "$args"
"""The key of the list of positional arguments of the `$target`."""

BASE_KEY = "$base"
"""The key of a mapping, or a list of mappings, merged under its node."""

EACH_KEY = "$each"
"""The key of a mapping merged under every mapping beside it."""

INCLUDE_KEY = "~include"
"""The prefix of a value that is replaced by a config file or one of its nodes."""

KIND_KEY = "$kind"
"""The key at the root of a file that names what the file is."""

META_KEY = "$meta"
"""The key of data about a node, which `load_config` removes."""

PARTIAL_KEY = "$partial"
"""The key that, set to `true`, builds a partial of the `$target` instead."""

SYMBOL_KEY = "$symbol"
"""The key of the import path of an object that replaces its node as it is."""

TARGET_KEY = "$target"
"""The key of the import path of the class or function that builds its node."""
