# PyInstaller recipe for the ready-made Windows app (NZEUS Mind.exe).
# Build:  .venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist --workpath build "packaging\NZEUS Mind.spec"
# Result: dist\NZEUS Mind\NZEUS Mind.exe (+ the _internal folder it needs). Zip the whole "NZEUS Mind" folder.
#
# One folder (not one single .exe): it starts much faster and antivirus programs trust it more.
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules
from importlib.metadata import distribution, distributions
from pathlib import Path
from shutil import copy2, copytree
import sys

ROOT = SPECPATH + "\\.."

datas = [
    (ROOT + "\\nzeus_mind\\arabic_words.txt", "nzeus_mind"),     # keyboard word suggestions
    (ROOT + "\\nzeus_mind\\english_words.txt", "nzeus_mind"),
]
datas += collect_data_files("customtkinter")                     # the app's colour themes
datas += collect_data_files("brainflow")                         # BrainFlow's headset drivers (DLLs + files)
binaries = collect_dynamic_libs("brainflow")


def windows_64bit_only(items):
    """BrainFlow ships drivers for Mac, Linux and 32-bit Windows too: keep only 64-bit Windows (saves ~60 MB)."""
    def keep(src):
        name = src.replace("\\", "/").rsplit("/", 1)[-1].lower()
        return not (name.endswith((".dylib", ".so")) or name.endswith("32.dll") or name.endswith("_x86.dll"))
    return [item for item in items if keep(item[0])]


datas = windows_64bit_only(datas)
binaries = windows_64bit_only(binaries)

hiddenimports = (
    ["type_hands_free", "signal_test"]                           # the keyboard runs from the same .exe (--keyboard)
    + ["app_selftest"]                                           # tiny self-check: "NZEUS Mind.exe --headset fake --screenshot <folder>"
    + collect_submodules("pynput")                               # media keys + shortcuts (Windows backend)
    + collect_submodules("bleak")                                # Bluetooth scan before connecting a Muse
)

a = Analysis(
    [ROOT + "\\nzeus_mind_app.py"],
    pathex=[ROOT, ROOT + "\\tests"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["matplotlib", "IPython", "pytest", "PyQt5", "PySide6", "muselsl"],   # research-only, not in the app
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="NZEUS Mind",
    icon=SPECPATH + "\\nzeus-mind.ico",
    console=False,                                               # a window app: no black console behind it
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="NZEUS Mind")

release = Path(DISTPATH) / "NZEUS Mind"
copy2(Path(ROOT) / "LICENSE", release / "LICENSE")
copy2(Path(SPECPATH) / "START HERE.txt", release / "START HERE.txt")

# PyInstaller does not include every wheel's notices. Keep the upstream files together
# with the package name and version so they can be checked in the portable ZIP.
notice_packages = {
    "bleak", "brainflow", "charset-normalizer", "customtkinter", "darkdetect", "numpy", "packaging",
    "pillow", "psutil", "pygame-ce", "pynput", "pyinstaller", "scipy", "six", "threadpoolctl", "typing-extensions",
}
notice_packages.update(d.metadata["Name"] for d in distributions()
                       if d.metadata.get("Name", "").lower().replace("_", "-").startswith("winrt-"))
notices = release / "THIRD-PARTY-NOTICES"
notices.mkdir(exist_ok=True)
copy2(Path(SPECPATH) / "THIRD-PARTY-SOURCES.txt", notices / "SOURCES.txt")
copy2(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python-LICENSE.txt")
pygame_version = distribution("pygame-ce").version
copytree(Path(SPECPATH) / f"pygame-ce-{pygame_version}-notices",
         notices / f"pygame-ce-{pygame_version}" / "native", dirs_exist_ok=True)
copytree(Path(SPECPATH) / "runtime-notices", notices / "runtime", dirs_exist_ok=True)
for name in sorted(notice_packages):
    dist = distribution(name)
    files = [file for file in dist.files or () if file.name.lower().startswith(
        ("license", "copying", "notice", "lgpl", "copyright")) and file.locate().is_file()]
    if not files:
        raise RuntimeError(f"Missing distribution notices for {name} {dist.version}")
    folder = notices / f"{name}-{dist.version}"
    for file in files:
        # Preserve nesting: NumPy and SciPy contain several distinct files named LICENSE.
        if ".." in file.parts:
            continue
        dest = folder / file
        dest.parent.mkdir(parents=True, exist_ok=True)
        copy2(file.locate(), dest)
