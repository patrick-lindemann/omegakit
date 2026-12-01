import dataclasses
from dataclasses import dataclass
from typing import Any, TypedDict

import pytest

from omegakit._core.configurable import Configurable, get_kind
from omegakit._core.errors import SchemaDefinitionError


class _Layer(Configurable):
    def __init__(self, width: int, depth: int = 2, name: str = "layer"):
        self.width = width
        self.depth = depth
        self.name = name


class _LayerConfig(TypedDict):
    width: int


@dataclass
class _Section:
    width: int = 1


def test_from_config_passes_the_items_of_a_mapping():
    layer = _Layer.from_config({"width": 3, "depth": 5})
    assert (layer.width, layer.depth, layer.name) == (3, 5, "layer")


def test_from_config_passes_extra_arguments():
    layer = _Layer.from_config({"width": 3}, name="first", depth=7)
    assert (layer.width, layer.depth, layer.name) == (3, 7, "first")


@pytest.mark.parametrize("schema", [dict, _Section, _Section()])
def test_schema_must_be_a_typed_dict(schema: Any):
    with pytest.raises(SchemaDefinitionError, match="`Broken` must be a `TypedDict`"):
        type("Broken", (Configurable,), {}, schema=schema)


def test_kind_is_set_by_the_class_keyword_and_inherited():
    class Manifest(Configurable, kind="Manifest"):
        pass

    class ExtendedManifest(Manifest):
        pass

    class Plain(Manifest, kind=None):
        pass

    assert (get_kind(Manifest), get_kind(ExtendedManifest), get_kind(Plain)) == (
        "Manifest",
        "Manifest",
        None,
    )


def test_kind_is_no_default_of_a_dataclass_field():
    @dataclass
    class Shape(Configurable, kind="Shape"):
        kind: str
        width: int

    assert all(
        field.default is dataclasses.MISSING for field in dataclasses.fields(Shape)
    )
    assert get_kind(Shape) == "Shape"


@pytest.mark.parametrize("kind", ["", " ", " Manifest", 5])
def test_kind_must_be_a_non_empty_string(kind: Any):
    with pytest.raises(SchemaDefinitionError, match="`Broken` must be a non-empty"):
        type("Broken", (Configurable,), {}, kind=kind)


def test_unknown_class_keyword_is_rejected():
    with pytest.raises(TypeError, match="shema"):
        type("Misspelled", (Configurable,), {}, shema=_LayerConfig)


class _Plugin:
    def __init_subclass__(cls, *, name: str = "", **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls.name = name


def test_base_with_its_own_class_keywords_comes_first():
    class Model(_Plugin, Configurable, name="mlp", schema=_LayerConfig):
        pass

    assert Model.name == "mlp"
