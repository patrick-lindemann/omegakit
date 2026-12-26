from pathlib import Path

from omegakit import load_container

manifest = load_container(
    Path(__file__).parent / "manifest.yaml", kind="Manifest", max_nodes=None
)
print("type(manifest):", type(manifest).__name__)
print("records:", len(manifest["records"]))
print("first record:", manifest["records"][0])
