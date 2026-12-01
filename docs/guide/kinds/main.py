from typing import TypedDict

from omegakit import ConfigKindError, Configurable, get_kind, load_config, load_kind


class ManifestConfig(TypedDict):
    name: str
    num_samples: int
    seed: int


class Manifest(Configurable, kind="Manifest", schema=ManifestConfig):
    def __init__(self, name: str, num_samples: int, seed: int) -> None:
        self.name = name
        self.num_samples = num_samples
        self.seed = seed


config = load_config("manifest.yaml", kind=get_kind(Manifest))
print("config:", config)
manifest = Manifest.from_config(config)
print("manifest.num_samples:", manifest.num_samples)
for file_name in ["manifest.yaml", "split.yaml"]:
    print(f"load_kind({file_name!r}):", load_kind(file_name))
try:
    load_config("split.yaml", kind=get_kind(Manifest))
except ConfigKindError as error:
    print("ConfigKindError:", error.message)
