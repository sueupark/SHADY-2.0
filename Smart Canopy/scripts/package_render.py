"""Build an allowlisted upload without touching private research artifacts."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import shutil

root = Path(__file__).resolve().parents[1]
out = root / "render-upload"
paths = [line[1:] for line in (root / ".dockerignore").read_text().splitlines()
         if line.startswith("!")]
paths += ["Dockerfile", "render.yaml", ".dockerignore"]
files = {p: root / p for p in paths}
files["README.md"] = root / "docs/RENDER.md"
for name, source in files.items():
    if not source.is_file() or not source.resolve().is_relative_to(root):
        raise ValueError(f"Invalid or missing file: {name}")
    if not (out / name).resolve().is_relative_to(out.resolve()) or out.is_symlink():
        raise ValueError(f"Unexpected destination: {name}")
with ZipFile(root / "SHADY-Render.zip", "w", ZIP_DEFLATED) as archive:
    for name, source in files.items():
        target = out / name
        target.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(source, target)
        archive.write(source, name)
print(f"Packaged {len(files)} files in {out} and SHADY-Render.zip")
