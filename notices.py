from importlib.metadata import distribution
from pathlib import Path
from shutil import copy2, copytree

target = Path("dist/OpenMix")
for name in ("README.md", "README.en.md", "LICENSE", "THIRD_PARTY.md", "CHANGELOG.md"):
    copy2(name, target)
folder = target / "licenses"
copytree("licenses", folder, dirs_exist_ok=True)
packages = "numpy scipy soundfile sounddevice PySide6-Essentials shiboken6 librosa numba llvmlite pyloudnorm future msgpack soxr lazy_loader packaging cffi pycparser decorator joblib audioread pyinstaller".split()
for package in packages:
    d = distribution(package)
    out = folder / (package + "-" + d.version)
    out.mkdir(exist_ok=True)
    for file in d.files or []:
        if (
            file.name.lower().startswith(("license", "copying", "notice", "copyright"))
            and file.locate().is_file()
        ):
            copy2(file.locate(), out / (str(file).replace("/", "_")))
    (out / "metadata.txt").write_text(d.read_text("METADATA") or "", encoding="utf8")
