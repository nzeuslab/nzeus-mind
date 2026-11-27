# PyInstaller recipe for the ready-made Windows app (NZEUS Mind.exe).
# Build:  .venv\Scripts\python.exe -m PyInstaller --noconfirm --distpath dist --workpath build "packaging\NZEUS Mind.spec"
# Result: dist\NZEUS Mind\NZEUS Mind.exe (+ the _internal folder it needs). Zip the whole "NZEUS Mind" folder.
#
# One folder (not one single .exe): it starts much faster and antivirus programs trust it more.
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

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

# the short how-to sits next to the .exe (Windows line endings so Notepad shows it right)
import os as _os
with open(_os.path.join(SPECPATH, "START HERE.txt"), encoding="utf-8") as _f:
    _text = _f.read()
with open(_os.path.join(DISTPATH, "NZEUS Mind", "START HERE.txt"), "w", encoding="utf-8", newline="\r\n") as _f:
    _f.write(_text)
