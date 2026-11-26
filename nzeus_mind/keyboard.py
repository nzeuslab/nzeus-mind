"""
Hands-free Arabic keyboard: the layout, the highlight and the typed message (no screen code here).

Controls (the signals that tested reliable on his head, 2026-11-26):
    tilt head left / right -> highlight moves left / right (holding the tilt keeps moving)
    nod                    -> highlight goes down one row (bottom row wraps to the top)
    bite                   -> type the highlighted key

Row 0 is word suggestions. Letters are ordered by how often they're used in Arabic, so the
common ones need the fewest moves. Every row is stored LEFT-to-RIGHT as you see it on screen.
"""
from pathlib import Path

WORDS_FILE = Path(__file__).resolve().parent / "arabic_words.txt"
from nzeus_mind.paths import RECORDINGS  # noqa: E402

LEARNED_FILE = RECORDINGS / "keyboard" / "learned_words.txt"

SPACE, DELETE, SEND = "SPACE", "DELETE", "SEND"

# Visual left-to-right. Arabic reads right-to-left, so the MOST common letters sit on the right.
LETTER_ROWS = [
    ["ه", "ن", "و", "م", "ي", "ل", "ا"],
    ["س", "د", "ك", "ع", "ت", "ب", "ر"],
    ["ى", "ة", "ش", "ج", "ح", "ق", "ف"],
    ["ذ", "ض", "ث", "ز", "خ", "ط", "ص"],
    ["ؤ", "ئ", "ء", "إ", "أ", "ظ", "غ"],
    [SEND, "؟", "،", SPACE, DELETE],
]
N_SUGGEST = 3


def load_words():
    """Suggestion words: learned ones first (yours), then the built-in list."""
    words = []
    for f in (LEARNED_FILE, WORDS_FILE):
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                w = line.strip()
                if w and not w.startswith("#") and w not in words:
                    words.append(w)
    return words


class Keyboard:
    def __init__(self, words=None):
        self.words = load_words() if words is None else words
        self.text = ""
        self.row, self.col = 1, len(LETTER_ROWS[0]) - 1     # start on "ا", the most common letter
        self.send_armed_until = 0.0                          # SEND needs a second bite to confirm

    # ----- layout -----
    def rows(self):
        """All rows as you see them: row 0 = suggestions, then the letter rows."""
        return [self.suggestions()] + LETTER_ROWS

    def current_word(self):
        """The half-typed word at the end of the message (what suggestions complete)."""
        return self.text.split(" ")[-1] if self.text and not self.text.endswith(" ") else ""

    def suggestions(self):
        """Up to 3 words that start with what you're typing (empty word = the most common words).
        Shown right-to-left: the best suggestion sits on the right, where your eyes start."""
        part = self.current_word()
        found = [w for w in self.words if w.startswith(part) and w != part][:N_SUGGEST]
        found += [""] * (N_SUGGEST - len(found))
        return list(reversed(found))

    def key(self):
        return self.rows()[self.row][self.col]

    # ----- moving -----
    def _fix_col(self):
        self.col = max(0, min(self.col, len(self.rows()[self.row]) - 1))

    def move(self, step):
        """step = -1 (left) or +1 (right). Wraps around the row."""
        n = len(self.rows()[self.row])
        self.col = (self.col + step) % n

    def next_row(self):
        """Down one row; from the bottom row back to the suggestions."""
        old_n = len(self.rows()[self.row])
        frac = self.col / max(1, old_n - 1)
        self.row = (self.row + 1) % len(self.rows())
        new_n = len(self.rows()[self.row])
        self.col = round(frac * (new_n - 1))                 # keep roughly the same side
        self._fix_col()

    def prev_row(self):
        """Up one row; from the suggestions back to the bottom row."""
        old_n = len(self.rows()[self.row])
        frac = self.col / max(1, old_n - 1)
        self.row = (self.row - 1) % len(self.rows())
        new_n = len(self.rows()[self.row])
        self.col = round(frac * (new_n - 1))                 # keep roughly the same side
        self._fix_col()

    # ----- typing -----
    def press(self, now=0.0):
        """Type the highlighted key. Returns what happened: 'type', 'word', 'space', 'delete',
        'arm-send' (first bite on SEND), 'send' (second bite) or 'none'."""
        k = self.key()
        if k == SEND:
            if not self.text.strip():
                return "none"
            if now < self.send_armed_until:
                self.send_armed_until = 0.0
                return "send"
            self.send_armed_until = now + 3.0
            return "arm-send"
        self.send_armed_until = 0.0
        if self.row == 0:                                    # a suggestion
            if not k:
                return "none"
            part = self.current_word()
            self.text = self.text[: len(self.text) - len(part)] + k + " "
            self.row, self.col = 1, len(LETTER_ROWS[0]) - 1  # back to the letters, on "ا"
            return "word"
        if k == SPACE:
            self.text += " "
            return "space"
        if k == DELETE:
            self.text = self.text[:-1]
            return "delete"
        self.text += k
        return "type"

    def delete(self):
        """Left-side bite: remove the last character."""
        self.text = self.text[:-1]

    def space(self):
        """Right-side bite: add a space (ends the word)."""
        if self.text and not self.text.endswith(" "):
            self.text += " "

    def learn(self):
        """Remember words from a sent message, so they're suggested first next time."""
        new = [w for w in self.text.split() if len(w) > 1 and w not in self.words]
        if new:
            LEARNED_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(LEARNED_FILE, "a", encoding="utf-8") as f:
                f.write("\n".join(new) + "\n")
            self.words = new + self.words
