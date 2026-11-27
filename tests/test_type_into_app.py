r"""
End-to-end test of "type into any app", no headset needed:
  1. a stand-in app (tests/typing_target.py: a text box) opens and takes the focus
  2. the hands-free keyboard opens ON TOP with the simulated headset and types by itself through its real
     controls: Arabic letters, the delete key, a space, the EN key + English words, SEND (= Enter),
     then a new word
  3. we check what arrived in the other app, and that the keyboard never took the focus away from it

Run:  .venv\Scripts\python.exe tests\test_type_into_app.py
(Don't touch the mouse/keyboard for the ~90 s it runs: it types into whatever window is in front.)
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.environ["NZEUS_TYPE_ONLY_INTO"] = "Typing target (test)"   # never types into anything else
ROOT = Path(__file__).resolve().parent.parent
DEMO = "سلام\bم عليكم hi i am\nok"            # \b = delete key, \n = SEND (Enter)
WANT = "سلام عليكم hi I am\nOk"


def main():
    out = Path(tempfile.mkdtemp()) / "typed.txt"
    target = subprocess.Popen([sys.executable, str(ROOT / "tests" / "typing_target.py"), str(out), "100"])
    time.sleep(2.5)                                          # let it open and take the focus
    kb = subprocess.run([sys.executable, str(ROOT / "type_hands_free.py"), "--headset", "fake", "--lang", "ar",
                         "--demo", DEMO, "--max-seconds", "80"], capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=120)
    target.wait(timeout=60)
    got = out.read_text(encoding="utf-8") if out.exists() else ""
    ok = got == WANT
    print("typed into the other app:", ascii(got))
    print("wanted                  :", ascii(WANT))
    if kb.returncode != 0:
        print("keyboard error output:", kb.stderr[-600:])
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
