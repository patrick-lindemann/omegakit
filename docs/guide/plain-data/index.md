# Plain data

`load_container` reads a file as a plain `dict`, with every value resolved. Use it
for a file that you only read, above all a large one, such as a manifest with
thousands of records:

```{literalinclude} manifest.yaml
:language: yaml
:caption: manifest.yaml
```

```{literalinclude} main.py
:language: python
:caption: main.py
```

```{code-block} text
:caption: Output

type(manifest): dict
records: 2
first record: {'id': 'mug', 'mass': 0.31, 'tags': ['kitchen']}
```

Which function to use:

| To | Use |
|---|---|
| change settings, merge configs or build objects | `load_config` |
| read a file as plain data | `load_container` |
| read only the `$kind` of a file | `load_kind` |

## Rules

- `load_container` takes the arguments of `load_config`
  ([Loading](../loading/index.md#rules)) and gives the same result as

  ```python
  config = load_config(file_path)
  OmegaConf.to_container(config, resolve=True, throw_on_missing=True)
  ```

  So includes, `$base`, `$each`, `$kind`, `$meta`, overrides and `${…}` work as in
  `load_config`. `$target` and `$symbol` stay in the result as they are written.
- **Resolution.** Every `${…}` is resolved while the file loads. The result holds the
  value of an environment variable or a secret as plain text, so do not save or print
  it ([Secrets](../../security/secrets/index.md)).
- **Speed.** A plain file is read without building a config. For a manifest of 8,800
  records, that took 2 s instead of 17 s. A file is plain if it has only strings,
  numbers, booleans, `null`, lists, and mappings with `str` keys, and nothing below
  its root uses a feature: no `${…}`, `???` or `~include`, and no key that starts with
  `$` or `~`. A root `$kind` or `$meta` is allowed. One such feature anywhere, or any
  `overrides`, makes the whole file load through a config. The result is the same,
  only slower.
- **Node limit.** `max_nodes` applies as in `load_config`, so pass `max_nodes=None`
  for a large file that you trust.
- **Errors.** `load_container` raises the errors of `load_config`. A `???` and a value
  that cannot be resolved raise `ConfigLoadError`, as in ``The value is `???`. Set it
  in the file or with an override. (at `records[0].mass` in `…/manifest.yaml`)``.
