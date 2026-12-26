from pathlib import Path
from typing import Any

import pytest
from omegaconf import OmegaConf

from omegakit._core import load
from omegakit._core.errors import (
    ConfigFileNotFoundError,
    ConfigLoadError,
    IncludeRootError,
)
from omegakit._core.load import load_config, load_container

PLAIN_TEXTS = {
    "scalars": "a: 1\nb: 1e3\nc: null\nd: true\ne: text\nf: 2024-01-01\n",
    "nested": "a: [{b: [1, 2]}, {c: {}}, []]\n",
    "kind-and-meta": "$kind: Manifest\n$meta: {title: Toy}\na: 1\n",
    "meta-first": "$meta: note\na: 1\n",
    "alias": "a: &a [1, 2]\nb: *a\n",
    "merge-key": "a: &a {p: 1}\nb: {<<: *a, q: 2}\n",
    "question-marks-in-text": "a: why???\n",
    "unicode": "a: Größe\n",
}
ASSEMBLED_TEXTS = {
    "interpolation": "a: ${b}\nb: 1\n",
    "relative-interpolation": "a: [{b: 1, c: '${.b}'}]\n",
    "interpolation-to-mapping": "a: ${b}\nb: {c: [1]}\n",
    "resolver": "a: ${oc.select:b,3}\n",
    "interpolation-in-yaml-escape": 'a: "\\x24{b}"\nb: 1\n',
    "escaped-interpolation": "a: '\\${b}'\n",
    "include": "a: ~include part.yaml\n",
    "include-in-meta": "$meta: ~include part.yaml\na: 1\n",
    "include-node": "a: [~include part.yaml#size]\n",
    "base": "a: {$base: {b: 1}, c: 2}\n",
    "each": "a: {$each: {b: 1}, c: {d: 2}}\n",
    "nested-meta": "a: {$meta: {b: 1}, c: 2}\n",
    "kind-in-meta": "$meta: {$kind: Shape}\na: 1\n",
    "target": "a: {$target: fractions.Fraction, $args: [1, 2], $partial: true}\n",
    "symbol": "a: {$symbol: fractions.Fraction}\n",
    "unknown-dollar-key": "a: {$new: 1}\n",
    "tilde-key": "~include: 1\n",
    "number-keys": "1: a\n2.5: b\ntrue: c\n",
    "binary": "a: !!binary aGk=\n",
    "pairs": "a: !!pairs [x: 1]\n",
    "empty": "",
    "null": "null\n",
    "string": "hello\n",
}
INVALID_TEXTS = {
    "bad-yaml": "a: [1\n",
    "duplicate-key": "a: 1\na: 2\n",
    "two-documents": "a: 1\n---\nb: 2\n",
    "recursive-alias": "a: &a [*a]\n",
    "list-root": "- 1\n",
    "number-root": "3\n",
    "null-key": "null: 1\n",
    "set": "a: !!set {x, y}\n",
    "timestamp": "a: !!timestamp 2024-01-01\n",
    "open-interpolation": "a: 'cost ${ x'\n",
    "null-kind": "$kind: null\n",
    "spaced-kind": "$kind: ' Manifest'\n",
    "missing-kind-value": "$kind: ???\n",
    "nested-kind": "a: {$kind: Shape}\n",
    "missing-include": "a: ~include nothing.yaml\n",
    "include-without-file": "a: ~include\n",
    "bad-base": "a: {$base: 1}\n",
}


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    (tmp_path / "part.yaml").write_text("$kind: Part\nsize: 3\n")
    return tmp_path / "config.yaml"


def assemble(file_path: Path, **kwargs: Any) -> Any:
    config = load_config(file_path, **kwargs)
    return OmegaConf.to_container(config, resolve=True, throw_on_missing=True)


@pytest.mark.parametrize("keep_meta", [False, True])
@pytest.mark.parametrize(
    "text",
    [*PLAIN_TEXTS.values(), *ASSEMBLED_TEXTS.values()],
    ids=[*PLAIN_TEXTS, *ASSEMBLED_TEXTS],
)
def test_gives_the_container_of_the_config(
    config_path: Path, text: str, keep_meta: bool
):
    config_path.write_text(text, encoding="utf-8")
    container = load_container(config_path, keep_meta=keep_meta)
    # `repr` also compares the types and the order of the keys
    assert repr(container) == repr(assemble(config_path, keep_meta=keep_meta))


@pytest.mark.parametrize("text", INVALID_TEXTS.values(), ids=INVALID_TEXTS.keys())
def test_an_invalid_file_fails_as_in_load_config(config_path: Path, text: str):
    config_path.write_text(text)
    with pytest.raises(ConfigLoadError) as expected:
        load_config(config_path)
    with pytest.raises(ConfigLoadError) as raised:
        load_container(config_path)
    assert type(raised.value) is type(expected.value)
    assert str(raised.value) == str(expected.value)


@pytest.mark.parametrize("text", PLAIN_TEXTS.values(), ids=PLAIN_TEXTS.keys())
def test_a_plain_file_builds_no_config(
    config_path: Path, text: str, monkeypatch: pytest.MonkeyPatch
):
    config_path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(load, "load_config", None)
    assert load_container(config_path)


def test_aliased_values_are_separate_copies(config_path: Path):
    config_path.write_text("a: &a [1, 2]\nb: *a\n")
    container = load_container(config_path)
    container["a"].append(3)
    assert container["b"] == [1, 2]


@pytest.mark.parametrize("overrides", [["a.b=2"], {"a": {"b": 2}}])
def test_overrides_are_applied(config_path: Path, overrides: list | dict):
    config_path.write_text("a: {b: 1, c: 1}\n")
    assert load_container(config_path, overrides) == {"a": {"b": 2, "c": 1}}


@pytest.mark.parametrize("text", ["a: [{b: '???'}]\n", "a: [{b: '${c}'}]\nc: ???\n"])
def test_a_missing_value_names_its_key_and_file(config_path: Path, text: str):
    config_path.write_text(text)
    with pytest.raises(ConfigLoadError) as raised:
        load_container(config_path)
    assert raised.value.full_key == "a[0].b"
    assert raised.value.file_path == config_path


def test_an_unknown_reference_names_its_key_and_file(config_path: Path):
    config_path.write_text("a: {b: '${nothing}'}\n")
    with pytest.raises(ConfigLoadError, match="nothing") as raised:
        load_container(config_path)
    assert raised.value.full_key == "a.b"
    assert raised.value.file_path == config_path


@pytest.mark.parametrize("text", ["a: 1\n", "$kind: Split\na: 1\n"])
def test_a_file_of_another_kind_fails_as_in_load_config(config_path: Path, text: str):
    config_path.write_text(text)
    with pytest.raises(ConfigLoadError) as expected:
        load_config(config_path, kind="Manifest")
    with pytest.raises(ConfigLoadError) as raised:
        load_container(config_path, kind="Manifest")
    assert str(raised.value) == str(expected.value)


def test_a_file_of_the_required_kind_loads(config_path: Path):
    config_path.write_text("$kind: Manifest\na: 1\n")
    assert load_container(config_path, kind="Manifest") == {"a": 1}


def test_an_include_outside_the_include_root_is_rejected(tmp_path: Path):
    (tmp_path / "part.yaml").write_text("size: 3\n")
    config_path = tmp_path / "configs" / "config.yaml"
    config_path.parent.mkdir()
    config_path.write_text("a: ~include ../part.yaml\n")
    with pytest.raises(IncludeRootError):
        load_container(config_path, include_root=config_path.parent)


@pytest.mark.parametrize("name", ["nothing.yaml", "."])
def test_a_path_that_is_no_file_is_rejected(tmp_path: Path, name: str):
    with pytest.raises(ConfigFileNotFoundError):
        load_container(tmp_path / name)


def test_max_nodes_limits_a_plain_file(config_path: Path):
    config_path.write_text("a: [1, 2, 3, 4, 5, 6, 7, 8, 9]\n")
    with pytest.raises(ConfigLoadError, match="limit of 10"):
        load_container(config_path, max_nodes=10)


def test_no_node_limit_loads_a_large_file(config_path: Path):
    records = "".join(f"- {{id: obj_{index}, mass: 0.5}}\n" for index in range(10_000))
    config_path.write_text(f"records:\n{records}")
    assert len(load_container(config_path, max_nodes=None)["records"]) == 10_000


@pytest.mark.parametrize(
    "arguments", [{"max_nodes": 0}, {"max_nodes": True}, {"kind": ""}, {"kind": " a"}]
)
def test_an_invalid_argument_is_rejected(config_path: Path, arguments: dict[str, Any]):
    config_path.write_text("a: 1\n")
    with pytest.raises(ValueError, match="must be a"):
        load_container(config_path, **arguments)
