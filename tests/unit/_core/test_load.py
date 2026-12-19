from pathlib import Path

import pytest

from omegakit._core.errors import (
    ConfigFileNotFoundError,
    ConfigFileSyntaxError,
    ConfigKindError,
    ConfigOverrideError,
    IncludeRootError,
)
from omegakit._core.load import load_config, load_kind


def test_loads_the_values_of_a_file(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("seed: 1\nmodel: {hidden: 32}")
    assert load_config(path) == {"seed": 1, "model": {"hidden": 32}}
    assert load_config(str(path)) == {"seed": 1, "model": {"hidden": 32}}


def test_assembles_includes_bases_and_each(tmp_path: Path):
    (tmp_path / "base.yaml").write_text(
        "epochs: 200\n"
        "data:\n"
        "  $each: {n: 256}\n"
        "  train: {seed: 0}\n"
        "  test: {$base: '${..train}', seed: 1}\n"
    )
    path = tmp_path / "experiment.yaml"
    path.write_text("$base: ~include base.yaml\nepochs: 5\n")
    assert load_config(path) == {
        "epochs": 5,
        "data": {"train": {"n": 256, "seed": 0}, "test": {"n": 256, "seed": 1}},
    }


@pytest.mark.parametrize("overrides", [["model.hidden=64", "seed=2"], {"seed": 2}])
def test_overrides_win_over_the_file(tmp_path: Path, overrides: list | dict):
    (tmp_path / "model.yaml").write_text("hidden: 32")
    path = tmp_path / "config.yaml"
    path.write_text("seed: 1\nmodel: ~include model.yaml")
    config = load_config(path, overrides)
    assert config.seed == 2
    assert config.model.hidden == (64 if isinstance(overrides, list) else 32)


def test_meta_is_removed_unless_kept(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("$meta: {title: Baseline}\nmodel: {$meta: note, hidden: 32}")
    assert load_config(path) == {"model": {"hidden": 32}}
    assert load_config(path, keep_meta=True) == {
        "$meta": {"title": "Baseline"},
        "model": {"$meta": "note", "hidden": 32},
    }


def test_targets_are_kept(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("half: {$target: fractions.Fraction, $args: [1, 2]}")
    assert load_config(path) == {
        "half": {"$target": "fractions.Fraction", "$args": [1, 2]}
    }


def test_include_outside_the_include_root_is_rejected(tmp_path: Path):
    (tmp_path / "configs").mkdir()
    (tmp_path / "model.yaml").write_text("hidden: 32")
    path = tmp_path / "configs/config.yaml"
    path.write_text("model: ~include ../model.yaml")
    assert load_config(path, include_root=tmp_path) == {"model": {"hidden": 32}}
    with pytest.raises(IncludeRootError):
        load_config(path, include_root=tmp_path / "configs")


def test_missing_file_is_rejected(tmp_path: Path):
    with pytest.raises(ConfigFileNotFoundError):
        load_config(tmp_path / "missing.yaml")


def test_list_at_the_root_is_rejected(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("- a\n- b\n")
    with pytest.raises(ConfigFileSyntaxError, match="root is a list"):
        load_config(path)


@pytest.mark.parametrize("kind", [None, "Manifest"])
def test_the_kind_is_removed(tmp_path: Path, kind: str | None):
    path = tmp_path / "manifest.yaml"
    path.write_text("$kind: Manifest\nseed: 1\n")
    assert load_config(path, kind=kind) == {"seed": 1}


def test_a_file_of_another_kind_is_rejected(tmp_path: Path):
    path = tmp_path / "split.yaml"
    path.write_text("$kind: Split\nseed: 1\n")
    with pytest.raises(ConfigKindError, match=r"kind `Manifest`.*kind `Split`"):
        load_config(path, kind="Manifest")


def test_a_file_without_the_required_kind_names_the_line_to_add(tmp_path: Path):
    path = tmp_path / "manifest.yaml"
    path.write_text("seed: 1\n")
    with pytest.raises(ConfigKindError, match=r"Add `\$kind: Manifest`"):
        load_config(path, kind="Manifest")


@pytest.mark.parametrize("kind", ["", " Manifest"])
def test_a_required_kind_that_no_file_can_have_is_rejected(tmp_path: Path, kind: str):
    path = tmp_path / "manifest.yaml"
    path.write_text("seed: 1\n")
    with pytest.raises(ValueError, match="`kind` must be a non-empty string"):
        load_config(path, kind=kind)


def test_a_malformed_kind_is_rejected_without_a_required_kind(tmp_path: Path):
    path = tmp_path / "manifest.yaml"
    path.write_text("$kind: ???\nseed: 1\n")
    with pytest.raises(ConfigKindError, match="non-empty string"):
        load_config(path)


def test_the_kind_is_checked_before_the_includes(tmp_path: Path):
    path = tmp_path / "split.yaml"
    path.write_text("$kind: Split\nmodel: ~include missing.yaml\n")
    with pytest.raises(ConfigKindError):
        load_config(path, kind="Manifest")
    with pytest.raises(ConfigFileNotFoundError):
        load_config(path, kind="Split")


def test_a_base_does_not_give_its_kind(tmp_path: Path):
    (tmp_path / "base.yaml").write_text("$kind: Manifest\nseed: 1\n")
    path = tmp_path / "wide.yaml"
    path.write_text("$base: ~include base.yaml\nwidth: 2\n")
    assert load_config(path) == {"seed": 1, "width": 2}
    with pytest.raises(ConfigKindError, match=r"has no `\$kind`"):
        load_config(path, kind="Manifest")


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("$base: {$kind: Manifest, seed: 1}\n", id="inline-base"),
        pytest.param(
            "$meta: {preset: {$kind: Manifest}}\n$base: ${$meta.preset}\n",
            id="referenced-base",
        ),
        pytest.param("m:\n  $each: {$kind: Manifest}\n  a: {}\n", id="each"),
        pytest.param("model: {$kind: Manifest}\n", id="inner-node"),
    ],
)
def test_a_kind_that_is_not_written_at_the_root_is_rejected(tmp_path: Path, text: str):
    path = tmp_path / "config.yaml"
    path.write_text(text)
    with pytest.raises(ConfigKindError, match="only at the root"):
        load_config(path)


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param(["$kind=Split"], id="root"),
        pytest.param(["model.$kind=Split"], id="inner"),
        pytest.param({"$kind": "Split"}, id="mapping"),
        pytest.param({"model": {"items": ({"$kind": "Split"},)}}, id="tuple"),
    ],
)
def test_an_override_cannot_set_the_kind(tmp_path: Path, overrides: list | dict):
    path = tmp_path / "manifest.yaml"
    path.write_text("$kind: Manifest\nmodel: {}\n")
    with pytest.raises(ConfigOverrideError, match=r"\$kind"):
        load_config(path, overrides)


def test_a_kind_inside_meta_is_kept_as_data(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("$meta: {$kind: note}\nseed: 1\n")
    assert load_config(path, keep_meta=True) == {
        "$meta": {"$kind": "note"},
        "seed": 1,
    }


def test_load_kind_reads_the_root_kind(tmp_path: Path):
    path = tmp_path / "manifest.yaml"
    path.write_text("$kind: Manifest\nseed: 1\n")
    assert load_kind(path) == "Manifest"
    assert load_kind(str(path)) == "Manifest"


def test_load_kind_of_a_file_without_kind_is_none(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("seed: 1\n")
    assert load_kind(path) is None


def test_load_kind_does_not_resolve_includes(tmp_path: Path):
    path = tmp_path / "manifest.yaml"
    path.write_text("$kind: Manifest\n$base: ~include missing.yaml\n")
    assert load_kind(path) == "Manifest"
    with pytest.raises(ConfigFileNotFoundError):
        load_config(path)


def test_load_kind_rejects_a_list_at_the_root(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("- a\n")
    with pytest.raises(ConfigFileSyntaxError, match="root is a list"):
        load_kind(path)


def test_a_file_over_the_default_node_limit_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("OMEGACONF_MAX_YAML_EXPANDED_NODES", raising=False)
    path = tmp_path / "split.yaml"
    path.write_text(_write_ids(20_000))
    with pytest.raises(ConfigFileSyntaxError, match="limit of 10000"):
        load_config(path)
    with pytest.raises(ConfigFileSyntaxError, match="limit of 10000"):
        load_kind(path)


def test_the_node_limit_follows_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    path = tmp_path / "split.yaml"
    path.write_text(_write_ids(20_000))
    monkeypatch.setenv("OMEGACONF_MAX_YAML_EXPANDED_NODES", "none")
    assert len(load_config(path).train) == 20_000


@pytest.mark.parametrize("max_nodes", [None, 30_000])
def test_max_nodes_allows_a_large_file(tmp_path: Path, max_nodes: int | None):
    path = tmp_path / "split.yaml"
    path.write_text("$kind: Split\n" + _write_ids(20_000))
    assert len(load_config(path, kind="Split", max_nodes=max_nodes).train) == 20_000
    assert load_kind(path, max_nodes=max_nodes) == "Split"


def test_max_nodes_applies_to_included_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("OMEGACONF_MAX_YAML_EXPANDED_NODES", raising=False)
    (tmp_path / "ids.yaml").write_text(_write_ids(20_000))
    path = tmp_path / "split.yaml"
    path.write_text("$base: ~include ids.yaml\n")
    with pytest.raises(ConfigFileSyntaxError, match=r"ids\.yaml"):
        load_config(path)
    assert len(load_config(path, max_nodes=None).train) == 20_000


def test_max_nodes_limits_expanded_aliases(tmp_path: Path):
    path = tmp_path / "config.yaml"
    path.write_text("a: &a [1, 2, 3, 4]\nb: [*a, *a, *a]\n")
    with pytest.raises(ConfigFileSyntaxError, match="limit of 10"):
        load_config(path, max_nodes=10)


@pytest.mark.parametrize("max_nodes", [0, -1, 1.5, True, "100"])
def test_an_invalid_max_nodes_is_rejected(tmp_path: Path, max_nodes: object):
    path = tmp_path / "config.yaml"
    path.write_text("seed: 1\n")
    with pytest.raises(ValueError, match="`max_nodes` must be a positive integer"):
        load_config(path, max_nodes=max_nodes)  # ty: ignore[invalid-argument-type]
    with pytest.raises(ValueError, match="`max_nodes` must be a positive integer"):
        load_kind(path, max_nodes=max_nodes)  # ty: ignore[invalid-argument-type]


def _write_ids(num_ids: int) -> str:
    return "train:\n" + "".join(f"- obj_{index:05d}\n" for index in range(num_ids))
