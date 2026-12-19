# Kinds

`$kind` says what a file is, such as a manifest or a split, so that code does not
rely on file names. A file names its kind at its root:

```{literalinclude} manifest.yaml
:language: yaml
:caption: manifest.yaml
```

```{literalinclude} defaults.yaml
:language: yaml
:caption: defaults.yaml
```

```{literalinclude} split.yaml
:language: yaml
:caption: split.yaml
```

A `Configurable` names the kind of the files it reads in the class keyword `kind`,
and `get_kind` gives it to `load_config`:

```{literalinclude} main.py
:language: python
:caption: main.py
```

```{code-block} text
:caption: Output

config: {'name': 'grasps-v2', 'num_samples': 2048, 'seed': 0}
manifest.num_samples: 2048
load_kind('manifest.yaml'): Manifest
load_kind('split.yaml'): Split
ConfigKindError: Expected a file of kind `Manifest`, but the file is of kind `Split`.
```

`load_config(..., kind="Manifest")` checked the kind and removed it, so the config
holds only data and `from_config` never sees `$kind`. `load_kind` read the kind
without assembling the file, for code that accepts several kinds, such as a viewer
that lists a directory.

`manifest.yaml` writes its own `$kind`, although its `$base` has one: a file's kind
is only what its own root says. A reader can so tell what a file is from its first
line, and `load_kind` needs no other file.

## Rules

- `$kind` stands only at the root of a file, written out as a non-empty string
  without surrounding spaces, such as `$kind: Manifest`. `null`, `""`, a number, a
  mapping, a list, `???`, `${…}` and `~include …` raise `ConfigKindError`. A file
  need not have one.
- `load_config(file_path, kind=None)` reads the root `$kind` right after the file,
  before the includes ([Loading](../loading/index.md#rules)). With `kind` given,
  the file must have exactly this kind, else `ConfigKindError`, as in
  ``Expected a file of kind `Manifest`, but the file has no `$kind`. Add `$kind:
  Manifest` as its first line.`` With `kind=None`, any kind or none is accepted. A
  file of the wrong kind fails before a broken include is reported. A `kind` that
  no file can have, such as `""`, raises `ValueError`.
- The returned config has no `$kind`. Nothing can refer to it: `${$kind}` fails
  when it is read.
- A `$base` or an `~include` does not pass its kind on. The root `$kind` of an
  included file is dropped when the file is read, before `#<node>` is selected, so
  `~include file.yaml#$kind` finds no node ([Includes](../includes/index.md#rules)).
  A malformed `$kind` in an included file raises `ConfigKindError`.
- Any other `$kind` raises ``ConfigKindError: `$kind` may stand only at the root
  of a file…``, after the overrides: one that an inline `$base`, a `${…}` base or
  an `$each` brings, and one on an inner node. A `$kind` inside `$meta` is data.
- An override cannot set `$kind`, at the root or below: `$kind=Split`,
  `model.$kind=Split` and a mapping that holds `$kind` raise `ConfigOverrideError`.
- `validate` rejects a `$kind` in a config in memory: only `load_config` reads it.
- `load_kind(file_path, max_nodes=...)` returns the root `$kind` of a file, or
  `None`. `max_nodes` limits the file as in [Loading](../loading/index.md#rules). It reads
  only that file, resolves no include and takes no `include_root`, so it works on a
  file whose includes are broken. A malformed `$kind` raises `ConfigKindError`, and
  a list at the root `ConfigFileSyntaxError`.
- `class Manifest(Configurable, kind="Manifest")` sets the kind, and
  `get_kind(Manifest)` returns it. A subclass inherits it, and `kind=None` clears
  it. A value that is not a non-empty string without surrounding spaces raises
  `SchemaDefinitionError` when the class is defined. A field or attribute `kind` of
  the class is independent of it.
- `get_kind(cls)` is `None` for a class without a kind, and `load_config(...,
  kind=None)` then accepts any file. Code that passes `get_kind(cls)` checks nothing
  for such a class.
- A file that is only included may have a kind. `load_kind` then lists it as a
  document, and `load_config(file, kind=...)` accepts it on its own. Give a kind
  only to a file that is a document by itself, not to a fragment such as a file of
  model sizes.
- `omegakit show` prints the kind as the first key, except with `--node`
  ([show](../../command-line/show/index.md#rules)), and `omegakit check --kind NAME`
  requires it of every file ([check](../../command-line/check/index.md#rules)).
