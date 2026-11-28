"""
Hands-free keyboard, Arabic and English: the layouts, the highlight and the typed message (no screen code here).

Controls (the signals that tested reliable on his head, 2026-11-26):
    tilt head left / right -> highlight moves left / right (holding the tilt keeps moving)
    nod                    -> highlight goes down one row (bottom row wraps to the top)
    bite                   -> type the highlighted key

Row 0 is word suggestions. Letters are ordered by how often they're used in each language, so the
common ones need the fewest moves. Every row is stored LEFT-to-RIGHT as you see it on screen.
The LANG key (bottom row) switches between Arabic and English; both layouts have the same number of rows.
"""
from pathlib import Path

from nzeus_mind.paths import RECORDINGS

HERE = Path(__file__).resolve().parent
WORDS_FILES = {"ar": HERE / "arabic_words.txt", "en": HERE / "english_words.txt"}
LEARNED_FILE = RECORDINGS / "keyboard" / "learned_words.txt"

SPACE, DELETE, SEND, LANG, CLOSE = "SPACE", "DELETE", "SEND", "LANG", "CLOSE"
CENTER = "CENTER"                    # one bite: where your head is now becomes "straight"

LAYOUTS = {
    # Arabic reads right-to-left, so the MOST common letters sit on the RIGHT.
    "ar": [
        ["ه", "ن", "و", "م", "ي", "ل", "ا"],
        ["س", "د", "ك", "ع", "ت", "ب", "ر"],
        ["ى", "ة", "ش", "ج", "ح", "ق", "ف"],
        ["ذ", "ض", "ث", "ز", "خ", "ط", "ص"],
        ["ؤ", "ئ", "ء", "إ", "أ", "ظ", "غ"],
        [CLOSE, CENTER, LANG, SEND, "؟", "،", SPACE, DELETE],
    ],
    # English reads left-to-right, so the MOST common letters (e t a o i n s...) sit on the LEFT.
    "en": [
        ["e", "t", "a", "o", "i", "n", "s"],
        ["h", "r", "d", "l", "c", "u", "m"],
        ["w", "f", "g", "y", "p", "b", "v"],
        ["k", "j", "x", "q", "z", "'", "-"],
        [".", ",", "?", "!", "@", ":", ")"],
        [LANG, DELETE, SPACE, SEND, CENTER, CLOSE],
    ],
}
LETTER_ROWS = LAYOUTS["ar"]          # (older name, kept for scripts that import it)
N_SUGGEST = 3


def has_arabic(word):
    """True if the word has any Arabic letter in it."""
    return any("؀" <= ch <= "ۿ" for ch in word)


def has_latin(word):
    """True if the word has any English (a-z) letter in it."""
    return any(ch.isascii() and ch.isalpha() for ch in word)


def word_lang(word):
    return "ar" if has_arabic(word) else "en" if has_latin(word) else None


def load_words(lang):
    """Suggestion words for one language: learned ones first (yours), then the built-in list."""
    words = []
    for f in (LEARNED_FILE, WORDS_FILES[lang]):
        if f.exists():
            for line in f.read_text(encoding="utf-8").splitlines():
                w = line.strip()
                if w and not w.startswith("#") and w not in words and word_lang(w) == lang:
                    words.append(w)
    return words


class Keyboard:
    def __init__(self, words=None, lang="ar"):
        # words=None: load the word lists. A list (used by the tests) is used for both languages.
        if words is None:
            self.word_lists = {lg: load_words(lg) for lg in LAYOUTS}
        else:
            self.word_lists = {lg: list(words) for lg in LAYOUTS}
        self.lang = lang if lang in LAYOUTS else "ar"
        self.text = ""
        self.send_armed_until = 0.0                          # SEND needs a second bite to confirm
        self.close_armed_until = 0.0                         # so does CLOSE (leaves the keyboard)
        self.home()

    # ----- layout -----
    @property
    def words(self):
        return self.word_lists[self.lang]

    def letter_rows(self):
        return LAYOUTS[self.lang]

    def rows(self):
        """All rows as you see them: row 0 = suggestions, then the letter rows."""
        return [self.suggestions()] + self.letter_rows()

    def home(self):
        """Put the highlight on the most common letter: "ا" (right end) or "e" (left end)."""
        self.row = 1
        self.col = len(self.letter_rows()[0]) - 1 if self.lang == "ar" else 0

    def current_word(self):
        """The half-typed word at the end of the message (what suggestions complete)."""
        return self.text.split(" ")[-1] if self.text and not self.text.endswith(" ") else ""

    def suggestions(self):
        """Up to 3 words that start with what you're typing (empty word = the most common words).
        The best suggestion sits where your eyes start: on the right for Arabic, on the left for English."""
        part = self.current_word().lower()
        found = [w for w in self.words if w.lower().startswith(part) and w.lower() != part][:N_SUGGEST]
        if self._wants_capital():                            # show them exactly as they'll be typed
            found = [w[0].upper() + w[1:] for w in found]
        found += [""] * (N_SUGGEST - len(found))
        return list(reversed(found)) if self.lang == "ar" else found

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
    def _sentence_start(self):
        """True at the start of the message or after . ? ! and a space (English capitals go there)."""
        t = self.text.rstrip(" ")
        return not t or (t[-1] in ".?!" and self.text.endswith(" "))

    def _wants_capital(self):
        """English suggestions start with a capital when you typed one, or at the start of a sentence."""
        if self.lang != "en":
            return False
        part = self.current_word()
        return part[:1].isupper() or (not part and self._sentence_start())

    def _fix_lone_i(self):
        """English: a lone "i" becomes "I" when the word ends."""
        if self.lang == "en" and self.current_word() == "i":
            self.text = self.text[:-1] + "I"

    def press(self, now=0.0):
        """Type the highlighted key. Returns what happened: 'type', 'word', 'space', 'delete', 'lang',
        'arm-send' (first bite on SEND), 'send' (second bite), 'arm-close' / 'close' (the same for CLOSE),
        'center' (CENTER: the screen re-centers your head) or 'none'."""
        k = self.key()
        if k == CENTER:                                      # one bite is enough: it can't lose anything
            self.close_armed_until = self.send_armed_until = 0.0
            return "center"
        if k == CLOSE:
            if now < self.close_armed_until:
                self.close_armed_until = 0.0
                return "close"
            self.close_armed_until = now + 3.0
            return "arm-close"
        self.close_armed_until = 0.0
        if k == SEND:
            if not self.text.strip():
                return "none"
            if now < self.send_armed_until:
                self.send_armed_until = 0.0
                self._fix_lone_i()
                return "send"
            self.send_armed_until = now + 3.0
            return "arm-send"
        self.send_armed_until = 0.0
        if k == LANG:
            self.lang = "en" if self.lang == "ar" else "ar"
            self.home()
            return "lang"
        if self.row == 0:                                    # a suggestion
            if not k:
                return "none"
            part = self.current_word()                       # (already capitalised by suggestions())
            self.text = self.text[: len(self.text) - len(part)] + k + " "
            self.home()                                      # back to the letters
            return "word"
        if k == SPACE:
            self._fix_lone_i()
            self.text += " "
            return "space"
        if k == DELETE:
            self.text = self.text[:-1]
            return "delete"
        if self.lang == "en" and k.isalpha() and self._sentence_start():
            k = k.upper()                                    # capital at the start of a sentence
        self.text += k
        return "type"

    def delete(self):
        """Left-side bite: remove the last character."""
        self.text = self.text[:-1]

    def space(self):
        """Right-side bite: add a space (ends the word)."""
        if self.text and not self.text.endswith(" "):
            self._fix_lone_i()
            self.text += " "

    def learn(self):
        """Remember words from a sent message, so they're suggested first next time."""
        new = []
        for w in self.text.split():
            w = w.strip(".,?!:)،؟")
            lang = word_lang(w)
            if len(w) < 2 or not lang:
                continue
            if lang == "en" and not w.startswith("I'"):
                w = w.lower()                                # "Hello" at a sentence start is learned as "hello"
            if w not in self.word_lists[lang] and w not in new:
                new.append(w)
        if new:
            LEARNED_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(LEARNED_FILE, "a", encoding="utf-8") as f:
                f.write("\n".join(new) + "\n")
            for w in new:
                self.word_lists[word_lang(w)].insert(0, w)
