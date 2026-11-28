"""
Arabic + English keyboard logic (no headset, no window):
  - every key of both layouts can be reached and typed by the moves the demo/test planner makes
  - the EN / عربي key switches language; a mixed message types correctly
  - English niceties: capital at the start of a sentence, a lone "i" becomes "I", suggestions keep the capital
  - learned words go to the right language

Run:  .venv\\Scripts\\python.exe tests\\test_keyboard_lang.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nzeus_mind.keyboard as keyboard                     # noqa: E402
from nzeus_mind.keyboard import LAYOUTS, Keyboard          # noqa: E402
from type_hands_free import demo_plan                      # noqa: E402

ok = True


def check(name, got, want):
    global ok
    good = got == want
    ok &= good
    print(("PASS" if good else "FAIL"), name, ascii(got), "" if good else f"(wanted {ascii(want)})")


def type_by_moves(text, lang):
    """Type `text` the way the head does it: only moves and bites, as planned by demo_plan."""
    kb = Keyboard(words=[], lang=lang)
    sent = []
    t = 0.0
    for a in demo_plan(kb, text):
        t += 0.5
        if a == "left":
            kb.move(-1)
        elif a == "right":
            kb.move(+1)
        elif a == "down":
            kb.next_row()
        elif a == "press":
            if kb.press(t) == "send":
                sent.append(kb.text)
                kb.text = ""
    return "\n".join(sent + [kb.text])


def main():
    # every letter/symbol of each layout, typed from that layout's start
    for lang, rows in LAYOUTS.items():
        chars = [k for row in rows for k in row if len(k) == 1]
        got = "".join(type_by_moves(c, lang) for c in chars)
        want = "".join(c.upper() if lang == "en" and c.isalpha() else c for c in chars)  # each one starts a message
        check(f"every {lang} key reachable", got, want)

    # starting position = the most common letter
    check("Arabic starts on alef", Keyboard(words=[], lang="ar").key(), "ا")
    check("English starts on e", Keyboard(words=[], lang="en").key(), "e")

    # switching language in the middle of a message, both ways
    check("Arabic -> English -> Arabic", type_by_moves("سلام hi i am ok مرحبا", "ar"), "سلام hi I am ok مرحبا")
    check("English sentence + delete + SEND", type_by_moves("hi. how are yuo\b\bou\nok", "en"),
          "Hi. How are you\nOk")

    # suggestions: English best on the LEFT, Arabic best on the RIGHT, capital kept
    kb = Keyboard(words=["thanks", "the", "that", "this"], lang="en")
    kb.text = "Th"
    check("English suggestions, best left, with your capital", kb.suggestions(), ["Thanks", "The", "That"])
    kb.row, kb.col = 0, 1
    kb.press()
    check("suggestion keeps your capital", kb.text, "The ")
    kb = Keyboard(words=["هلا", "هلا والله", "هلو"], lang="ar")
    kb.text = "هل"
    check("Arabic suggestions, best right", kb.suggestions(), ["هلو", "هلا والله", "هلا"])

    kb = Keyboard(words=["hello"], lang="en")
    kb.row, kb.col = 0, 0
    kb.press()
    check("suggestion at sentence start gets a capital", kb.text, "Hello ")

    # learned words land in the right language list, English in lower case
    keyboard.LEARNED_FILE = Path(tempfile.mkdtemp()) / "learned_words.txt"
    kb = Keyboard(words=[], lang="en")
    kb.text = "Hello Sam مرحبا I'm fine."
    kb.learn()
    check("learned English", kb.word_lists["en"], ["fine", "I'm", "sam", "hello"])
    check("learned Arabic", kb.word_lists["ar"], ["مرحبا"])

    # CLOSE: the hands-free way out of the keyboard, two bites like SEND so it can't happen by one slip
    from nzeus_mind.keyboard import CLOSE
    for lang in ("en", "ar"):
        kb = Keyboard(words=[], lang=lang)
        kb.row = len(kb.rows()) - 1
        kb.col = kb.rows()[-1].index(CLOSE)
        check(f"{lang} close: first bite only arms it", kb.press(10.0), "arm-close")
        check(f"{lang} close: second bite in 3 s closes", kb.press(11.5), "close")
        check(f"{lang} close: a slow second bite only re-arms", (kb.press(20.0), kb.press(24.0)),
              ("arm-close", "arm-close"))
        kb.text = "hi"
        kb.press(30.0)
        kb.col = kb.rows()[-1].index("DELETE")
        kb.press(31.0)
        kb.col = kb.rows()[-1].index(CLOSE)
        check(f"{lang} close: another key in between cancels the first bite", kb.press(32.0), "arm-close")

    # CENTER: one bite re-centers the head (2026-11-28: his "straight" sat off to the side = stray rights)
    from nzeus_mind.keyboard import CENTER
    for lang in ("en", "ar"):
        kb = Keyboard(words=[], lang=lang)
        kb.row = len(kb.rows()) - 1
        row = kb.rows()[-1]
        check(f"{lang} center sits right beside close", abs(row.index(CENTER) - row.index(CLOSE)), 1)
        kb.col = row.index(CLOSE)
        kb.press(40.0)                                           # close armed...
        kb.col = row.index(CENTER)
        check(f"{lang} center: one bite is enough", kb.press(41.0), "center")
        kb.col = row.index(CLOSE)
        check(f"{lang} center: it un-arms close", kb.press(42.0), "arm-close")

    # ...and what the key does: the head's position right now becomes "straight", both directions
    import numpy as np
    import signal_test as st
    import type_hands_free as thf
    live = st.Live(256)
    live.g0 = np.array([0.0, 0.0, 1.0])
    head_in = thf.HeadInput(live)
    head_in.hold = ("right", 0.0)
    head_in.queue.append("tilt-right")
    now_tilted = np.tile([0.38, -0.2, 0.9, 0, 0, 0], (50, 1))   # 50 samples, head off to the side and forward
    check("center key: does it", head_in.center_now(now_tilted, 5.0), True)
    check("center key: this position is the new straight", [round(v, 2) for v in live.g0], [0.38, -0.2, 0.9])
    check("center key: a held tilt stops", (head_in.hold, len(head_in.queue)), (None, 0))
    check("center key: nothing to go on = no change", head_in.center_now(None, 6.0), False)

    print("ALL PASS" if ok else "SOMETHING FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
