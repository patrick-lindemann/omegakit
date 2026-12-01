from pathlib import Path
from typing import Any

import pytest
from omegaconf import OmegaConf

from omegakit._core.errors import ConfigKindError
from omegakit._core.features.kind import find_kind_key, pop_kind


def test_pops_the_root_kind():
    config = OmegaConf.create({"$kind": "Manifest", "seed": 1})
    assert pop_kind(config, Path("a.yaml")) == "Manifest"
    assert config == {"seed": 1}


def test_a_root_without_kind_has_none():
    config = OmegaConf.create({"seed": 1})
    assert pop_kind(config, Path("a.yaml")) is None


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(None, id="null"),
        pytest.param("", id="empty"),
        pytest.param(" ", id="blank"),
        pytest.param(" Manifest", id="surrounding-spaces"),
        pytest.param(5, id="number"),
        pytest.param("???", id="missing"),
        pytest.param("${name}", id="interpolation"),
        pytest.param("~include kind.yaml#name", id="include"),
        pytest.param({"name": "Manifest"}, id="mapping"),
        pytest.param(["Manifest"], id="list"),
    ],
)
def test_a_kind_that_is_not_written_out_is_rejected(value: Any):
    config = OmegaConf.create({"$kind": value, "name": "Manifest"})
    with pytest.raises(ConfigKindError, match=r"must be a non-empty string"):
        pop_kind(config, Path("a.yaml"))


@pytest.mark.parametrize(
    ("config", "full_key"),
    [
        pytest.param(
            {"models": [{"a": 1}, {"inner": {"$kind": "Q"}}]},
            "models[1].inner.$kind",
            id="list",
        ),
        pytest.param({"models": ({"$kind": "Q"},)}, "models[0].$kind", id="tuple"),
    ],
)
def test_finds_a_kind_below_the_root(config: dict[str, Any], full_key: str):
    assert find_kind_key(OmegaConf.create(config)) == full_key


def test_a_kind_inside_meta_is_data():
    config = OmegaConf.create({"$meta": {"notes": [{"$kind": "note"}]}, "a": 1})
    assert find_kind_key(config) is None
