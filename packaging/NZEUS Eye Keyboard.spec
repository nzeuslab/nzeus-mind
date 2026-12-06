# Build on 64-bit Windows from the project root; see docs/development.md.
from importlib.metadata import distribution, packages_distributions
from pathlib import Path
from shutil import copy2, copytree
import sys

from PyInstaller.utils.hooks import collect_dynamic_libs

packaging = Path(SPECPATH)
root = packaging.parent
name = "NZEUS Eye Keyboard"
a = Analysis(
    [str(packaging / "eye_keyboard_entry.py")],
    pathex=[str(root)],
    binaries=collect_dynamic_libs("mediapipe"),
    datas=[],
    # MediaPipe locates this DLL through importlib.resources at runtime.
    hiddenimports=["mediapipe.tasks.c"],
    hookspath=[],
    hooksconfig={"matplotlib": {"backends": ["Agg"]}},
    excludes=["brainflow", "scipy", "IPython", "pytest", "tensorflow", "torch", "PyQt5", "PySide6"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=name,
          icon=str(packaging / "nzeus-mind.ico"), console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name=name, strip=False, upx=False)

release = Path(DISTPATH) / name
copy2(root / "LICENSE", release / "LICENSE")
copy2(packaging / "EYE KEYBOARD - START HERE.txt", release / "START HERE.txt")
notices = release / "THIRD-PARTY-NOTICES"
notices.mkdir(exist_ok=True)
copy2(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python-LICENSE.txt")
copytree(packaging / "runtime-notices", notices / "runtime", dirs_exist_ok=True)
pygame_notices = f"pygame-ce-{distribution('pygame-ce').version}-notices"
copytree(packaging / pygame_notices, notices / pygame_notices, dirs_exist_ok=True)

# Look up notices for the wheels actually imported by the frozen app.
owners = packages_distributions()
wheel_names = {"pyinstaller", "opencv-contrib-python", "mediapipe"}
for mod, _, _ in a.pure:
    wheel_names.update(owners.get(mod.split(".")[0], ()))
for name in sorted(wheel_names):
    dist = distribution(name)
    folder = notices / f"{name}-{dist.version}"
    for file in dist.files or ():
        if ".." in file.parts or not file.locate().is_file():
            continue
        if file.name.lower().startswith(("license", "copying", "notice", "copyright", "lgpl")):
            dest = folder / file
            dest.parent.mkdir(parents=True, exist_ok=True)
            copy2(file.locate(), dest)
    if not folder.exists():
        folder.mkdir()
        (folder / "METADATA.txt").write_text(dist.read_text("METADATA") or "", encoding="utf-8")
copy2(packaging / "flatbuffers-LICENSE.txt", notices / "flatbuffers-LICENSE.txt")
