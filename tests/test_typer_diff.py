"""
The rule behind type-into-any-app: only the DIFFERENCE between what was typed and the keyboard's text
is sent. These are the cases the keyboard produces (letters, delete, space, a whole suggested word).

Run:  .venv\\Scripts\\python.exe tests\\test_typer_diff.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nzeus_mind.keyboard import Keyboard          # noqa: E402
from nzeus_mind.typer import diff                 # noqa: E402

CASES = [
    ("", "س", (0, "س")),                           # first letter
    ("سل", "سلا", (0, "ا")),                       # next letter
    ("سلا", "سل", (1, "")),                        # delete
    ("هلا", "هلا ", (0, " ")),                     # space
    ("هل", "هلا والله ", (0, "ا والله ")),          # suggestion: only the missing part is typed
    ("شو", "شلونك ", (1, "لونك ")),                # suggestion that changes a letter you typed
    ("abc", "", (3, "")),                          # everything removed
]


def main():
    ok = True
    for old, new, want in CASES:
        got = diff(old, new)
        good = got == want
        ok &= good
        print(("PASS" if good else "FAIL"), ascii(old), "->", ascii(new), ascii(got))
    # a suggestion picked by the keyboard itself: the typed text must end up exactly the word + space
    kb = Keyboard(words=["هلا والله"])
    kb.text = "هلا"
    kb.row, kb.col = 0, kb.rows()[0].index("هلا والله")
    kb.press()
    back, add = diff("هلا", kb.text)
    sim = "هلا"[: len("هلا") - back] + add
    good = sim == "هلا والله " == kb.text
    ok &= good
    print(("PASS" if good else "FAIL"), "keyboard suggestion typed as", ascii(sim))
    print("ALL PASS" if ok else "SOMETHING FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
