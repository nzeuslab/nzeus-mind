"""
The app's languages: English (written in the code itself) and Arabic (the table below).

    set_language("ar")
    t("Connect")                                  # -> "توصيل"
    t("Found {n} lights.", n=3)                   # -> "عُثر على 3 أضواء." (a template with a number in it)

Every text the window shows is looked up in AR when Arabic is on (rtl.py does that as the text is drawn),
so plain texts in the code need nothing. Texts built from parts (a number, a gesture's name) use t()
with a template, so the whole sentence can be translated, not just its pieces.
A text missing from the table simply stays English: nothing breaks.
"""
import re

LANG = "en"                 # "en" or "ar"
LANGUAGES = {"en": "English", "ar": "العربية"}


def set_language(code):
    global LANG
    LANG = code if code in LANGUAGES else "en"


def is_rtl():
    """True while the app is in a right-to-left language (Arabic)."""
    return LANG == "ar"


def t(text, **values):
    """The text in the app's language. With values, a template: t("{n} s", n=5). A value that is itself a
    known text (a gesture's name, an action) is translated too."""
    out = AR.get(text, text) if LANG == "ar" else text
    if values:
        out = out.format(**{k: tr(v) if isinstance(v, str) else v for k, v in values.items()})
    return out


def tr(text):
    """What the window shows for a text: its Arabic when known (spaces around it kept), else unchanged."""
    if LANG != "ar" or not text or not isinstance(text, str):
        return text
    core = text.strip()
    if not core:
        return text
    if core in AR:
        return text.replace(core, AR[core], 1)
    if " → " in core:                                       # a combo's name: "nod → double bite"
        return text.replace(core, " ← ".join(tr(p) for p in core.split(" → ")), 1)
    for en, ar in PREFIXES:                                  # "shortcut: ctrl + f9"
        if core.startswith(en):
            return text.replace(core, ar + core[len(en):], 1)
    for rx, ar in PATTERNS:                                  # texts with a number or a name inside
        m = rx.fullmatch(core)
        if m:
            return text.replace(core, ar.format(*(tr(g) for g in m.groups())), 1)
    return text


# ---- page titles: (first word, cyan word) -> the same in Arabic (the order of words differs) ----
TITLES = {
    ("", "settings"): ("", "الإعدادات"),
    ("", "brain"): ("", "الدماغ"),
    ("", "gestures"): ("", "الإيماءات"),
    ("", "relax"): ("", "الاسترخاء"),
    ("", "log"): ("", "السجل"),
    ("teach a", "head gesture"): ("تعليم", "إيماءة رأس"),
    ("make a", "combo"): ("إنشاء", "إيماءة مركّبة"),
    ("heart", "rate"): ("نبض", "القلب"),
    ("hands-free", "keyboard"): ("لوحة مفاتيح", "بلا يدين"),
    ("send to", "apps"): ("الإرسال إلى", "البرامج"),
    ("smart", "lights"): ("الإضاءة", "الذكية"),
    ("how to", "use"): ("طريقة", "الاستخدام"),
}

# ---- the start of a text that goes on with something typed by you ----
PREFIXES = [("shortcut: ", "اختصار: "), ("open: ", "فتح: "), ("type: ", "كتابة: ")]

# ---- texts with a part that changes (a number, a name): regular expression -> Arabic ----
PATTERNS = [(re.compile(rx), ar) for rx, ar in [
    (r"taught · (\d+)/10 test", "علّمتها أنت · {0}/10 في الاختبار"),
    (r"(\d+(?:\.\d+)?) s", "{0} ث"),
    (r"pressed (.+)", "ضُغط {0}"),
    (r"opened (.+)", "فُتح {0}"),
    (r"typed (.+)", "كُتب {0}"),
    (r"action failed: (.+)", "تعذّر التنفيذ: {0}"),
]]

AR = {
    # ---------- home: the tile wall and the line under the name ----------
    "tiles": "الرئيسية",
    "brain": "الدماغ",
    "gestures": "الإيماءات",
    "settings": "الإعدادات",
    "hands-free keyboard": "لوحة مفاتيح بلا يدين",
    "Connect the headset": "توصيل الجهاز",
    "Change headset": "تغيير الجهاز",
    "Connect": "توصيل",
    "Disconnect": "قطع الاتصال",
    "Pause gestures": "إيقاف الإيماءات",
    "Resume gestures": "استئناف الإيماءات",
    "Pause": "إيقاف",
    "Resume": "استئناف",
    "Mini bar": "الشريط المصغّر",
    "Settings": "الإعدادات",
    "Open": "فتح",
    "Cancel  (Esc)": "إلغاء  (Esc)",
    "gestures paused": "الإيماءات متوقفة",
    "-- bpm": "-- نبضة/د",
    "{n} bpm": "{n} نبضة/د",
    "not connected": "غير متصل",
    "connecting… (up to 20 s)": "جارٍ الاتصال… (حتى 20 ثانية)",
    "connected": "متصل",
    "calibrating": "جارٍ المعايرة",
    "connecting…": "جارٍ الاتصال…",
    "{headset}  (change in settings)": "{headset}  (يمكن تغييره من الإعدادات)",
    "battery {n} %": "البطارية {n}%",
    "battery {n} %  charge it soon": "البطارية {n}%  اشحنه قريبًا",
    "battery {n} %  charge it now": "البطارية {n}%  اشحنه الآن",
    "open now · bite close twice on it to come back here": "مفتوحة الآن · عضّ مرتين على مفتاح الإغلاق للعودة",
    "the keyboard is using the headset": "لوحة المفاتيح تستخدم الجهاز",
    "the keyboard is using the headset · it comes back here when you close the keyboard":
        "لوحة المفاتيح تستخدم الجهاز · سيعود إلى هنا عند إغلاقها",
    "the keyboard is using the headset · close it to connect here":
        "لوحة المفاتيح تستخدم الجهاز · أغلقها للاتصال من هنا",
    "Lost the headset. Is it charged and close to the PC?":
        "انقطع الاتصال بالجهاز. هل هو مشحون وقريب من الحاسوب؟",
    "Couldn't connect. Is it on and charged, with its phone app closed?":
        "تعذّر الاتصال. هل الجهاز يعمل ومشحون، وتطبيقه على الهاتف مغلق؟",
    "connect the headset to see your brain waves": "وصّل الجهاز لترى موجات دماغك",
    "waiting for signal…": "بانتظار الإشارة…",
    "contact good": "التلامس جيد",
    "1 sensor: press on": "حسّاس واحد: اضغطه على الجلد",
    "{n} sensors: press on": "حسّاسات ({n}): اضغطها على الجلد",
    "{band}  {n}%": "{band}  {n}%",
    "delta": "دلتا", "theta": "ثيتا", "alpha": "ألفا", "beta": "بيتا", "gamma": "غاما",
    "steady": "ثابتة", "busy": "مضطربة", "noisy": "مشوّشة", "flat": "منقطعة",
    "relax: calibrate": "الاسترخاء: يحتاج معايرة",
    "relax --": "الاسترخاء --",
    "relax {n}%": "الاسترخاء {n}%",
    # the 4 setup steps
    "connect": "التوصيل",
    "check the signal": "فحص الإشارة",
    "calibrate bite": "معايرة العضّة",
    "calibrate relax": "معايرة الاسترخاء",
    "done": "تم",

    # ---------- gestures, as tiles and cards ----------
    "paused": "متوقفة",
    "{g} to resume": "{g} للاستئناف",
    "nothing fires · press Resume": "لن يعمل شيء · اضغط استئناف",
    "{g} → {what}": "{g} ← {what}",
    "→ {what}": "← {what}",
    "→ {what} in {app}": "← {what} في {app}",
    "+ {n} more": "+ {n} أخرى",
    "last: {g} → {what} · {ago}": "الأخيرة: {g} ← {what} · {ago}",
    "last: {g} → {what} in {app} · {ago}": "الأخيرة: {g} ← {what} في {app} · {ago}",
    "nothing set yet: pick what each gesture does": "لم يُحدَّد شيء بعد: اختر وظيفة كل إيماءة",
    "paused · {g} to resume": "متوقفة · {g} للاستئناف",
    "paused · nothing fires · press Resume gestures": "متوقفة · لن يعمل شيء · اضغط استئناف الإيماءات",
    "+{n} yours": "+{n} من إيماءاتك",
    "taught + combos": "مُعلَّمة ومركّبة",
    "resume": "استئناف",
    "pause all": "إيقاف الكل",
    "keyboard": "لوحة المفاتيح",
    "never": "لم تحدث",
    "just now": "الآن",
    "{n} s ago": "قبل {n} ث",
    "{n} min ago": "قبل {n} د",
    "relax": "الاسترخاء",
    "relax · not connected": "الاسترخاء · غير متصل",
    "heart bpm": "نبضة/د",
    "no heart sensor": "لا يوجد حسّاس نبض",
    # the built-in gestures and how to do them
    "double bite": "عضّتان",
    "tilt left": "إمالة لليسار",
    "tilt right": "إمالة لليمين",
    "nod": "خفض الرأس",
    "look up": "النظر للأعلى",
    "eyes closed": "إغماض العينين",
    "two quick bites, mouth closed": "عضّتان سريعتان والفم مغلق",
    "ear to shoulder": "الأذن نحو الكتف",
    "down and back up": "للأسفل ثم للأعلى",
    "tip your head back": "أمِل رأسك إلى الخلف",
    "close your eyes and relax for 3 s": "أغمض عينيك واسترخِ 3 ثوانٍ",
    "taught by you": "علّمتها أنت",
    "{a}, then {b} within {s} s": "{a} ثم {b} خلال {s} ث",
    # what a gesture can do
    "off": "متوقف",
    "on": "يعمل",
    "play / pause": "تشغيل / إيقاف مؤقت",
    "next track": "المقطع التالي",
    "previous track": "المقطع السابق",
    "mute": "كتم الصوت",
    "lights on / off": "تشغيل / إطفاء الأضواء",
    "beep": "صافرة",
    "pause / resume gestures": "إيقاف / استئناف الإيماءات",
    "open the keyboard": "فتح لوحة المفاتيح",
    "record a shortcut…": "تسجيل اختصار…",
    "open an app or website…": "فتح تطبيق أو موقع…",
    "type text…": "كتابة نص…",
    "resumed gestures": "استُؤنفت الإيماءات",
    "paused gestures": "أوقفت الإيماءات",
    "lights ON": "الأضواء تعمل",
    "lights OFF": "الأضواء مطفأة",
    "play-pause": "تشغيل / إيقاف مؤقت",
    "next-track": "المقطع التالي",
    "prev-track": "المقطع السابق",

    # ---------- settings ----------
    "headset": "الجهاز",
    "the one you wear · Bluetooth ones are found by themselves":
        "الجهاز الذي ترتديه · أجهزة البلوتوث يُعثر عليها تلقائيًا",
    "Find": "بحث",
    "start": "بدء التشغيل",
    "for hands-free use: a helper turns this on once": "للاستخدام بلا يدين: يفعّله مساعدٌ مرة واحدة",
    "Connect by itself when the app starts": "الاتصال تلقائيًا عند فتح التطبيق",
    "lights": "الإضاءة",
    "any brand: Govee, WiZ, LIFX, Hue, Home Assistant": "أي نوع: Govee و WiZ و LIFX و Hue و Home Assistant",
    "send to apps": "الإرسال إلى البرامج",
    "OSC to TouchDesigner, Unity, Max…": "عبر OSC إلى TouchDesigner و Unity و Max",
    "log": "السجل",
    "what happened": "ما حدث",
    "how to use": "المساعدة",
    "5 steps": "5 خطوات",
    "on · {n} light": "يعمل · ضوء واحد",
    "on · {n} lights": "يعمل · الأضواء: {n}",
    "off · {n} light": "متوقف · ضوء واحد",
    "off · {n} lights": "متوقف · الأضواء: {n}",
    "on · {port}": "يعمل · {port}",
    "{state} · {n}%": "{state} · {n}%",
    "Simulated headset (test)": "جهاز محاكاة (للتجربة)",
    "Bluetooth address (optional)": "عنوان البلوتوث (اختياري)",
    "COM port, e.g. COM3": "منفذ COM، مثل COM3",
    "device ID": "معرّف الجهاز",
    "language": "اللغة",

    # ---------- brain page ----------
    "Bands are how fast the waves are. alpha (8-13 per second) rises when you relax with eyes closed; gamma "
    "on a forehead headset is mostly muscle. A sensor dot turns amber or red when its signal is noisy: press "
    "it on so it touches your skin.":
        "النطاقات تعني سرعة الموجات. موجات ألفا (من 8 إلى 13 في الثانية) ترتفع عندما تسترخي مغمض العينين، "
        "وموجات غاما في جهاز الجبهة معظمها من العضلات. تتحول نقطة الحسّاس إلى البرتقالي أو الأحمر عندما "
        "تكون إشارته مشوّشة: اضغطه حتى يلامس جلدك.",

    # ---------- gestures page ----------
    "bite strength": "قوة العضّة",
    "Calibrate bite  {s} s": "معايرة العضّة  {s} ث",
    "Recalibrate bite  {s} s": "إعادة معايرة العضّة  {s} ث",
    "Wrong click (F)": "نقرة خاطئة (F)",
    "Missed (M)": "لم تُلتقط (M)",
    "your head now": "وضع رأسك الآن",
    "make a combo": "إنشاء إيماءة مركّبة",
    "teach a head gesture": "تعليم إيماءة رأس",
    "gestures on": "الإيماءات مفعّلة",
    "built in": "المدمجة",
    "yours": "إيماءاتك",
    "Your own gestures show up here: teach a head movement, or combine two gestures into one (buttons on the "
    "left).":
        "تظهر إيماءاتك الخاصة هنا: علّم التطبيق حركة رأس، أو اجمع إيماءتين في واحدة (الأزرار على اليمين).",
    "Remove": "حذف",
    "Sure?": "متأكد؟",
    "press the keys now…": "اضغط المفاتيح الآن…",
    "Cancel": "إلغاء",
    "open:": "فتح:",
    "type:": "كتابة:",
    "https://… or notepad": "https://… أو notepad",
    "On my way!": "في الطريق!",
    "Save": "حفظ",
    "No bite seen: calibrate again": "لم تُرصد عضّة: أعد المعايرة",
    "Relax your face and jaw  {s} s": "أرخِ وجهك وفكّك  {s} ث",
    "Now bite down once": "الآن عضّ مرة واحدة",
    "Calibrated ✓": "تمت المعايرة ✓",
    "keep still: this is your resting level": "ابقَ ثابتًا: هذا مستواك في الراحة",
    "bite until the bar crosses the white line": "عضّ حتى يتجاوز الشريط الخط الأبيض",
    "bite {x}× resting · a bite crosses the white line · {n} double bites":
        "العضّة {x}× من الراحة · العضّة تتجاوز الخط الأبيض · العضّات المزدوجة: {n}",
    "calibrate to start": "عاير للبدء",
    "connect the headset first": "وصّل الجهاز أولًا",
    "no motion sensor": "لا يوجد حسّاس حركة",

    # ---------- teach a head gesture ----------
    "1  name it": "1  التسمية",
    "2  do it 5 times": "2  نفّذها 5 مرات",
    "3  test it 10 times": "3  اختبرها 10 مرات",
    "4  pick what it does": "4  اختر وظيفتها",
    "Connect the headset first.": "وصّل الجهاز أولًا.",
    "The {name} has no motion sensor, so it can't learn head gestures.":
        "جهاز {name} لا يحتوي على حسّاس حركة، لذا لا يمكنه تعلّم إيماءات الرأس.",
    "Back to gestures": "العودة إلى الإيماءات",
    "What will you call it?": "ماذا ستسمّيها؟",
    "Pick a movement you can do the same way every time, in one smooth go: a head shake, a double nod, turning "
    "your head to one side and back. Avoid movements you make without thinking.":
        "اختر حركة تستطيع تكرارها بالطريقة نفسها في كل مرة، دفعة واحدة وبسلاسة: هزّ الرأس، أو خفضه مرتين، "
        "أو التفاتة إلى جانب ثم العودة. تجنّب الحركات التي تقوم بها دون تفكير.",
    "name": "الاسم",
    "head shake": "هز الرأس",
    "Start": "ابدأ",
    "your head, last 6 s:": "رأسك في آخر 6 ثوانٍ:",
    "sideways": "جانبيًا",
    "forward / back": "أمامًا / خلفًا",
    "Do your \"{name}\" once after each beep.": "نفّذ «{name}» مرة واحدة بعد كل صافرة.",
    "Sit still between beeps, looking at the screen.": "ابقَ ثابتًا بين الصافرات وانظر إلى الشاشة.",
    "now": "الآن",
    "yes": "نعم",
    "no": "لا",
    "Teach it again": "علّمها من جديد",
    "Do your \"{name}\" after each beep.": "نفّذ «{name}» بعد كل صافرة.",
    "Between tries, sit still and look at the screen. It also counts any time it fires when you didn't.":
        "بين المحاولات، ابقَ ثابتًا وانظر إلى الشاشة. ويُحتسب أيضًا كل تشغيل يحدث دون أن تقوم بها.",
    "caught": "التُقطت",
    "fired by itself": "عملت وحدها",
    "Looks reliable.": "تبدو موثوقة.",
    "Usable, but it misses some or fired by itself. Teaching it again may help.":
        "صالحة للاستخدام، لكنها تفوّت بعض المحاولات أو تعمل وحدها. قد يفيد تعليمها من جديد.",
    "Not reliable enough to use: it missed too many or fired by itself. Try a bigger, more distinct movement.":
        "ليست موثوقة بما يكفي: فاتها الكثير أو عملت وحدها. جرّب حركة أكبر وأوضح.",
    "Next: pick what it does": "التالي: اختر وظيفتها",
    "What should \"{name}\" do?": "ماذا تفعل «{name}»؟",
    "You can change this any time on the gestures page, including recording a shortcut, opening an app or "
    "typing text.":
        "يمكنك تغيير ذلك في أي وقت من صفحة الإيماءات، بما في ذلك تسجيل اختصار أو فتح تطبيق أو كتابة نص.",
    "Save gesture": "حفظ الإيماءة",
    "Learned \"{name}\": it will {what}.": "تعلّم التطبيق «{name}»: وظيفتها {what}.",

    # ---------- combo ----------
    "Two gestures in a row make one more switch. Two deliberate moves rarely happen by accident, so combos are "
    "very reliable.":
        "إيماءتان متتاليتان تصنعان مفتاحًا إضافيًا. نادرًا ما تحدث حركتان مقصودتان بالصدفة، لذا فالإيماءات "
        "المركّبة موثوقة جدًا.",
    "first": "أولًا",
    "then": "ثم",
    "within": "خلال",
    "it does": "وظيفتها",
    "1.5 s": "1.5 ث", "2 s": "2 ث", "3 s": "3 ث",
    "Tip: if you only want the combo, set its two parts to \"off\" on the gestures page, so they don't also act "
    "alone.":
        "نصيحة: إن أردت الإيماءة المركّبة وحدها، فاجعل جزأيها «متوقف» في صفحة الإيماءات حتى لا يعمل كل منهما "
        "منفردًا.",
    "Save combo": "حفظ الإيماءة المركّبة",
    "Pick two different gestures.": "اختر إيماءتين مختلفتين.",
    "It does nothing yet: pick what it does under \"it does\" (or keep it off if you only use it in other apps "
    "through Send to apps).":
        "لا تفعل شيئًا بعد: اختر وظيفتها تحت «وظيفتها» (أو اتركها متوقفة إن كنت تستخدمها في برامج أخرى عبر "
        "الإرسال إلى البرامج).",
    "then, within {s}": "ثم خلال {s}",
    "New combo: {name}.": "إيماءة مركّبة جديدة: {name}.",

    # ---------- relax ----------
    "Calibrate relax  {s} s": "معايرة الاسترخاء  {s} ث",
    "Recalibrate relax  {s} s": "إعادة معايرة الاسترخاء  {s} ث",
    "Calibrating: about {a} s with eyes open looking at one spot, then {a} s with eyes closed and relaxed, with a "
    "few seconds to settle in between ({total} s in all). Two beeps tell you to open your eyes. After that, the "
    "number shows how relaxed you are (alpha brain waves).":
        "المعايرة: نحو {a} ثانية بعينين مفتوحتين تنظران إلى نقطة واحدة، ثم {a} ثانية بعينين مغمضتين "
        "واسترخاء، مع ثوانٍ قليلة بينهما ({total} ثانية في المجموع). صافرتان تعنيان أن تفتح عينيك. بعد ذلك "
        "يُظهر الرقم مدى استرخائك (موجات ألفا الدماغية).",
    "Close your eyes and relax for 3 s and the \"eyes closed\" gesture fires (pick what it does on the gestures "
    "page). Lights can follow this level: settings > lights.":
        "أغمض عينيك واسترخِ 3 ثوانٍ فتعمل إيماءة «إغماض العينين» (اختر وظيفتها في صفحة الإيماءات). ويمكن "
        "للأضواء أن تتبع هذا المستوى: الإعدادات > الإضاءة.",
    "the last 2 minutes": "آخر دقيقتين",
    "above this for 3 s = eyes closed": "فوق هذا الخط 3 ثوانٍ = إغماض العينين",
    "2 min ago": "قبل دقيقتين",
    "your relax level draws here as it comes in": "يُرسم مستوى استرخائك هنا أولًا بأول",
    "calibrate relax, then your level draws here": "عاير الاسترخاء، ثم يُرسم مستواك هنا",
    "your alpha rises {x}× with eyes closed": "ترتفع موجات ألفا لديك {x}× عند إغماض العينين",
    "your alpha rises {x}× with eyes closed  (small: check the band sits snugly behind your ears)":
        "ترتفع موجات ألفا لديك {x}× عند إغماض العينين  (ارتفاع صغير: تأكد أن الجهاز محكم خلف أذنيك)",
    "The last calibration didn't work ({x}×), so your earlier one is still in use. Check the band sits snugly "
    "behind your ears and try again.":
        "لم تنجح المعايرة الأخيرة ({x}×)، لذا ما زالت المعايرة السابقة مستخدمة. تأكد أن الجهاز محكم خلف "
        "أذنيك وحاول مجددًا.",
    "That calibration didn't work: your alpha didn't rise with eyes closed ({x}×). Check the band sits snugly "
    "behind your ears and press Calibrate again.":
        "لم تنجح المعايرة: لم ترتفع موجات ألفا عند إغماض العينين ({x}×). تأكد أن الجهاز محكم خلف أذنيك "
        "واضغط معايرة مجددًا.",
    "calibrating… follow the bar at the top · {n} s left in all": "جارٍ المعايرة… اتبع الشريط في الأعلى · بقي {n} ث",
    "press Calibrate to start": "اضغط معايرة للبدء",

    # ---------- heart ----------
    "Read from the light sensor on your forehead: blood flow changes how much light bounces back with every "
    "heartbeat. Sit still: moving or talking hides the pulse, and then it shows -- rather than guess. Needs a "
    "headset with a heart sensor (Muse S Athena, Muse 2, Muse S). Not a medical device.":
        "يُقرأ من حسّاس الضوء على جبهتك: يغيّر تدفق الدم كمية الضوء المرتدّة مع كل نبضة. ابقَ ثابتًا، فالحركة "
        "أو الكلام تخفي النبض، وعندها يظهر -- بدل التخمين. يحتاج جهازًا فيه حسّاس نبض، مثل Muse S Athena "
        "أو Muse 2 أو Muse S. ليس جهازًا طبيًا.",
    "beats per minute": "نبضة في الدقيقة",
    "this headset has no heart sensor": "هذا الجهاز لا يحتوي على حسّاس نبض",
    "looking for a clear pulse: sit still for 10 s": "جارٍ البحث عن نبض واضح: ابقَ ثابتًا 10 ثوانٍ",

    # ---------- keyboard ----------
    "Type Arabic or English into any app with your head and jaw.":
        "اكتب بالعربية أو الإنجليزية في أي تطبيق برأسك وفكّك.",
    "It types into the app in front: click into your chat or document first.":
        "تكتب في التطبيق الظاهر أمامك: انقر أولًا داخل المحادثة أو المستند.",
    "Open the keyboard": "فتح لوحة المفاتيح",
    "Opening…": "جارٍ الفتح…",
    "Keyboard open": "لوحة المفاتيح مفتوحة",
    "Bite its close key twice (or press Esc) to come back here.":
        "عضّ مرتين على مفتاح الإغلاق فيها (أو اضغط Esc) للعودة إلى هنا.",
    "tilt left / right": "إمالة يسارًا / يمينًا",
    "move along the row": "التنقل في الصف",
    "nod / look up": "خفض الرأس / رفعه",
    "down / up a row": "صف للأسفل / للأعلى",
    "bite": "عضّة",
    "type the key": "كتابة الحرف",
    "bite on the left only": "عضّة على اليسار فقط",
    "delete": "حذف",
    "bite on the right only": "عضّة على اليمين فقط",
    "space": "مسافة",
    "close key, bite twice": "مفتاح الإغلاق، عضّتان",
    "back to this app": "العودة إلى هذا التطبيق",

    # ---------- send to apps ----------
    "Live signals go to other programs over OSC (TouchDesigner, Unity, Unreal, Max, Pure Data, Processing, "
    "Resolume…). Point the other program's OSC input at this address and port.":
        "تُرسل الإشارات الحية إلى برامج أخرى عبر بروتوكول OSC، مثل برامج التصميم التفاعلي ومحركات الألعاب. "
        "وجّه مدخل OSC في البرنامج الآخر إلى هذا العنوان والمنفذ.",
    "sending": "الإرسال",
    "send to (address)": "الإرسال إلى (العنوان)",
    "port": "المنفذ",
    "Send a test": "إرسال تجريبي",
    "Sends  /nzeus/test 1  so you can check the other program hears it. While connected, each signal goes 10 "
    "times a second (about 50 messages a second).":
        "يرسل رسالة اختبار لتتأكد أن البرنامج الآخر يستقبلها. أثناء الاتصال تُرسل كل إشارة 10 مرات في الثانية "
        "(نحو 50 رسالة في الثانية).",
    "bite strength (a bite is about 4 and up)": "قوة العضّة (العضّة من 4 تقريبًا فما فوق)",
    "count, sent at each double bite": "عدّاد يُرسل مع كل عضّتين",
    "the gesture's name, sent when one happens (yours and combos too)":
        "اسم الإيماءة، يُرسل عند حدوثها (بما فيها إيماءاتك والمركّبة)",
    "0-1 relax level (after calibrating)": "مستوى الاسترخاء من 0 إلى 1 (بعد المعايرة)",
    "heart rate in bpm (when the pulse is clear)": "معدل النبض في الدقيقة (عندما يكون واضحًا)",
    "share of delta, theta, alpha, beta, gamma (add up to 1)": "نسبة دلتا وثيتا وألفا وبيتا وغاما (مجموعها 1)",
    "head tilt sideways and forward (in g: 1 = gravity)": "ميل الرأس جانبيًا وأماميًا (بوحدة الجاذبية g)",
    "battery %": "نسبة البطارية",
    "1, when you press Send a test": "1 عند الضغط على إرسال تجريبي",
    "messages a second · {n} sent": "رسالة في الثانية · أُرسلت {n}",
    "messages a second · {n} sent · {f} failed": "رسالة في الثانية · أُرسلت {n} · فشلت {f}",
    "turn sending on to stream": "فعّل الإرسال لبدء البث",

    # ---------- smart lights ----------
    "Your lights fade from red when you're alert to blue when you're relaxed. A gesture can also switch them "
    "on and off: pick \"lights on / off\" on the gestures page.":
        "تتدرّج أضواؤك من الأحمر عندما تكون متيقظًا إلى الأزرق عندما تسترخي. ويمكن لإيماءة أيضًا أن تشغّلها "
        "وتطفئها: اختر «تشغيل / إطفاء الأضواء» في صفحة الإيماءات.",
    "Follow my relax level": "تتبع مستوى استرخائي",
    "Look again": "بحث من جديد",
    "Found by themselves on your Wi-Fi: Govee (turn on LAN Control for each light in the Govee Home app), WiZ "
    "and LIFX.":
        "يُعثر عليها تلقائيًا في شبكتك اللاسلكية: أضواء Govee (فعّل خيار LAN Control لكل ضوء في تطبيق "
        "Govee Home) وأضواء WiZ و LIFX",
    "Press the round button on your Hue Bridge, then Pair within 30 s.":
        "اضغط الزر الدائري على جهاز Hue Bridge، ثم اضغط إقران خلال 30 ثانية",
    "bridge address (optional)": "عنوان الجهاز (اختياري)",
    "Pair": "إقران",
    "paired": "تم الإقران",
    "not paired": "غير مقترن",
    "Brings in every light it has, Matter lights too. Make a token in Home Assistant: your profile > Security "
    "> Long-lived access tokens.":
        "يضيف كل الأضواء المرتبطة به، ومنها أضواء Matter. أنشئ رمز دخول في Home Assistant من: الملف الشخصي "
        "ثم الأمان ثم رموز الدخول طويلة الأمد",
    "token": "رمز الدخول",
    "Looking for lights…": "جارٍ البحث عن الأضواء…",
    "No lights found yet. Check they're on the same Wi-Fi as this PC, or set up Hue or Home Assistant below.":
        "لم يُعثر على أضواء بعد. تأكد أنها على الشبكة اللاسلكية نفسها مع هذا الحاسوب، أو اضبط Hue أو "
        "Home Assistant في الأسفل",
    "pairing…": "جارٍ الإقران…",
    "Couldn't find a Hue Bridge. Type its address (the Hue app shows it under Settings > My Hue system) and "
    "Pair again.":
        "تعذّر العثور على جهاز Hue Bridge. اكتب عنوانه (يظهر في تطبيق Hue في الإعدادات) ثم اضغط إقران مجددًا.",
    "Press the round button on the bridge first, then Pair again.": "اضغط الزر الدائري على الجهاز أولًا، ثم إقران مجددًا.",
    "Couldn't pair: {why}": "تعذّر الإقران: {why}",
    "paired with the bridge at {ip}": "تم الإقران مع الجهاز على {ip}",
    "Paste a token first (see above).": "الصق رمز الدخول أولًا (انظر أعلاه).",
    "connected · 1 light": "متصل · ضوء واحد",
    "connected · {n} lights": "متصل · الأضواء: {n}",
    "looking for lights…": "جارٍ البحث عن الأضواء…",
    "lights in use": "الأضواء المستخدمة",
    "lights in use · {n} found": "الأضواء المستخدمة · وُجد {n}",
    "Home Assistant said the token is wrong": "رفض Home Assistant رمز الدخول",
    "Home Assistant answered with error {code}": "ردّ Home Assistant بالخطأ {code}",
    "couldn't reach Home Assistant at {url}": "تعذّر الوصول إلى Home Assistant على {url}",
    "couldn't reach the Hue Bridge at {ip}": "تعذّر الوصول إلى جهاز Hue Bridge على {ip}",
    "the Hue Bridge doesn't know this app any more: pair again": "جهاز Hue Bridge لم يعد يعرف هذا التطبيق: أعد الإقران",
    "no Govee lights found (turn on LAN Control in the Govee Home app)":
        "لم يُعثر على أضواء Govee (فعّل LAN Control في تطبيق Govee Home)",

    # ---------- help ----------
    "Put the headset on (snug, sensors on skin), turn it on, close its phone app. Pick it in settings (once) and "
    "press Connect. Bluetooth headsets are found by themselves.":
        "ارتدِ الجهاز (محكمًا والحسّاسات على الجلد)، وشغّله، وأغلق تطبيقه على الهاتف. اختره من الإعدادات "
        "(مرة واحدة) واضغط توصيل. أجهزة البلوتوث يُعثر عليها تلقائيًا.",
    "Open brain. Green dots = good contact. Close your eyes: alpha should rise.":
        "افتح صفحة الدماغ. النقاط الخضراء تعني تلامسًا جيدًا. أغمض عينيك: يجب أن ترتفع موجات ألفا.",
    "calibrate": "المعايرة",
    "Bite: 5 s, face relaxed (gestures page). Relax: 45 s, eyes open then closed (click relax on the brain tile). "
    "Both are saved for next time.":
        "العضّة: 5 ثوانٍ والوجه مسترخٍ (صفحة الإيماءات). الاسترخاء: 45 ثانية بعينين مفتوحتين ثم مغمضتين "
        "(انقر الاسترخاء في مربع الدماغ). تُحفظ كلتاهما للمرة القادمة.",
    "make it do things": "اجعله ينفّذ أوامرك",
    "On the gestures page pick what each gesture does: a media key, a shortcut you record, an app or website, "
    "text to type, or opening the hands-free keyboard. Teach your own head gestures and combine two into a combo. "
    "Closing your eyes for 3 s is a gesture too.":
        "في صفحة الإيماءات اختر وظيفة كل إيماءة: مفتاح وسائط، أو اختصار تسجّله، أو تطبيق أو موقع، أو نص "
        "يُكتب، أو فتح لوحة المفاتيح بلا يدين. علّم التطبيق إيماءات رأسك واجمع اثنتين في إيماءة مركّبة. "
        "وإغماض العينين 3 ثوانٍ إيماءة أيضًا.",
    "build with it": "ابنِ مشاريعك به",
    "Settings > Send to apps streams every signal to TouchDesigner, Unity, Max and more.":
        "من الإعدادات > الإرسال إلى البرامج تُبث كل الإشارات إلى برامج التصميم التفاعلي ومحركات الألعاب.",
    "good to know": "معلومات مفيدة",
    "Pause gestures (top right) stops every gesture; hands-free, set a gesture or combo to \"pause / resume "
    "gestures\". Mini bar keeps the live tiles on top of other windows. Keys: Esc = back · F = that click was "
    "wrong · M = a double bite was missed. Not a medical device.":
        "زر إيقاف الإيماءات (في الأعلى) يوقف كل الإيماءات، وبلا يدين اجعل إيماءةً وظيفتها «إيقاف / استئناف "
        "الإيماءات». الشريط المصغّر يُبقي المربعات الحية فوق النوافذ الأخرى. المفاتيح: Esc للرجوع، و F "
        "لنقرة خاطئة، و M لعضّتين لم تُلتقطا. ليس جهازًا طبيًا.",

    # ---------- what the app says (the line at the bottom and the log) ----------
    "Gestures on.": "الإيماءات مفعّلة.",
    "Gestures paused: nothing fires until you resume.": "الإيماءات متوقفة: لن يعمل شيء حتى تستأنفها.",
    "Removed {name}.": "حُذفت {name}.",
    "Searching for a {name} for 8 s (turn it on; close its phone app)...":
        "جارٍ البحث عن {name} لمدة 8 ثوانٍ (شغّله وأغلق تطبيقه على الهاتف)…",
    "Bluetooth search failed: {why}": "فشل البحث عبر البلوتوث: {why}",
    "None found. Is it on, unplugged from USB, and not connected to the phone app?":
        "لم يُعثر على شيء. هل الجهاز يعمل، وغير موصول بكابل USB، وغير متصل بتطبيق الهاتف؟",
    "Found it: {address}.": "عُثر عليه: {address}.",
    "Found it: {address}. Now press Connect.": "عُثر عليه: {address}. اضغط الآن توصيل.",
    "Found it: {address} ({n} found, picked the closest).": "عُثر عليه: {address} (وُجد {n}، واختير الأقرب).",
    "Found it: {address} ({n} found, picked the closest). Now press Connect.":
        "عُثر عليه: {address} (وُجد {n}، واختير الأقرب). اضغط الآن توصيل.",
    "Opening the hands-free keyboard.": "جارٍ فتح لوحة المفاتيح بلا يدين.",
    "Keyboard closed: connecting to the headset again.": "أُغلقت لوحة المفاتيح: جارٍ الاتصال بالجهاز من جديد.",
    "The port must be a number, like 9000.": "يجب أن يكون المنفذ رقمًا، مثل 9000.",
    "Turn sending on first, then press Send a test.": "فعّل الإرسال أولًا، ثم اضغط إرسال تجريبي.",
    "Sent /nzeus/test 1 to {target}.": "أُرسلت رسالة الاختبار /nzeus/test إلى {target}.",
    "Couldn't save the calibration: {why}": "تعذّر حفظ المعايرة: {why}",
    "Found 1 light.": "عُثر على ضوء واحد.",
    "Found {n} lights.": "عُثر على أضواء عددها {n}.",
    "No lights found.": "لم يُعثر على أضواء.",
    "{brand}: {why}": "{brand}: {why}",
    "{g} will now: {what}": "{g} وظيفتها الآن: {what}",
    "Can't use that: {why}": "لا يمكن استخدام ذلك: {why}",
    "Sending live signals to {target} over OSC (/nzeus/...).": "جارٍ إرسال الإشارات الحية إلى {target} عبر OSC.",
    "Can't send to {target}: {why}": "تعذّر الإرسال إلى {target}: {why}",
    "Noted: that click was a mistake.": "سُجّل: تلك النقرة كانت خطأ.",
    "Noted: a double bite was missed.": "سُجّل: لم تُلتقط عضّتان.",
    "Connecting to {name} ...": "جارٍ الاتصال بـ {name}…",
    "Connecting to {name} ({address}) ...": "جارٍ الاتصال بـ {name} ({address})…",
    "Sensors: {names}": "الحسّاسات: {names}",
    "Sensors: {names}  (no motion sensor)": "الحسّاسات: {names}  (دون حسّاس حركة)",
    "Connected. Recording to {folder}": "تم الاتصال. يجري التسجيل في {folder}",
    "Kept your calibration from earlier (recalibrate any time).": "احتُفظ بمعايرتك السابقة (يمكنك إعادة المعايرة متى شئت).",
    "Next: calibrate the bite (gestures page) and relax (click relax on the brain tile).":
        "التالي: عاير العضّة (صفحة الإيماءات) والاسترخاء (انقر الاسترخاء في مربع الدماغ).",
    "Connection problem: {why}": "مشكلة في الاتصال: {why}",
    "Session saved.": "حُفظت الجلسة.",
    "Disconnected.": "قُطع الاتصال.",
    "Battery low ({n} %): charge the headset soon.": "البطارية منخفضة ({n}%): اشحن الجهاز قريبًا.",
    "Battery almost empty ({n} %): it will switch off any minute. Charge it now.":
        "البطارية شبه فارغة ({n}%): سينطفئ الجهاز في أي لحظة. اشحنه الآن.",
    "Relax your face and jaw": "أرخِ وجهك وفكّك",
    "Eyes OPEN, look at one spot": "افتح عينيك وانظر إلى نقطة واحدة",
    "Eyes CLOSED, relax (2 beeps = open)": "أغمض عينيك واسترخِ (صافرتان = افتحهما)",
    "{s} s": "{s} ث",
    "Now bite down once to test it.": "الآن عضّ مرة واحدة لاختبارها.",
    "Bite calibrated.": "تمت معايرة العضّة.",
    "Bite calibrated ✓": "تمت معايرة العضّة ✓",
    "No bite seen. Bite a bit harder, or calibrate again.": "لم تُرصد عضّة. عضّ بقوة أكبر قليلًا، أو أعد المعايرة.",
    "Relax calibration didn't work: your alpha didn't rise with eyes closed ({x}×). Check the band sits snugly "
    "behind your ears, keep your eyes closed until the two beeps, and try again.":
        "لم تنجح معايرة الاسترخاء: لم ترتفع موجات ألفا عند إغماض العينين ({x}×). تأكد أن الجهاز محكم خلف "
        "أذنيك، وأبقِ عينيك مغمضتين حتى الصافرتين، ثم حاول مجددًا.",
    "Your earlier calibration is still in use.": "ما زالت معايرتك السابقة مستخدمة.",
    "Simulated headset: its made-up signal can't close its eyes, so this calibration is kept anyway for trying "
    "the app.":
        "جهاز محاكاة: إشارته المصطنعة لا تستطيع إغماض العينين، لذا احتُفظ بهذه المعايرة لتجربة التطبيق.",
    "Relax meter ready: your alpha rises {x}× with eyes closed.": "مقياس الاسترخاء جاهز: ترتفع موجات ألفا لديك {x}× عند إغماض العينين.",
    "Relax meter ready: your alpha rises {x}× with eyes closed (small - check the band sits snugly behind your "
    "ears).":
        "مقياس الاسترخاء جاهز: ترتفع موجات ألفا لديك {x}× عند إغماض العينين (ارتفاع صغير: تأكد أن الجهاز محكم "
        "خلف أذنيك).",
    "Bite calibration cancelled.": "أُلغيت معايرة العضّة.",
    "Bite calibration cancelled; the earlier one is still in use.": "أُلغيت معايرة العضّة، وما زالت السابقة مستخدمة.",
    "Relax calibration cancelled.": "أُلغيت معايرة الاسترخاء.",
    "Relax calibration cancelled; the earlier one is still in use.": "أُلغيت معايرة الاسترخاء، وما زالت السابقة مستخدمة.",
    "{g} → gestures on.": "{g} ← الإيماءات مفعّلة.",
    "{g} → gestures paused: only this gesture works until you do it again.":
        "{g} ← الإيماءات متوقفة: لا تعمل إلا هذه الإيماءة حتى تكرّرها.",
    "{g} → {result}": "{g} ← {result}",
    "Only {n} movements were seen; do the gesture clearly after each beep.":
        "لم تُرصد إلا {n} حركات، فنفّذ الإيماءة بوضوح بعد كل صافرة.",
    "Your tries were too different from each other. Do it the same way each time, in one smooth movement.":
        "محاولاتك مختلفة كثيرًا عن بعضها. نفّذها بالطريقة نفسها في كل مرة، بحركة واحدة سلسة.",
    "Your tries were too different from each other. Do it the same way each time, in one smooth movement (a "
    "held tilt is two movements: use the built-in tilt).":
        "محاولاتك مختلفة كثيرًا عن بعضها. نفّذها بالطريقة نفسها في كل مرة، بحركة واحدة سلسة (الإمالة "
        "المستمرة حركتان: استخدم الإمالة المدمجة).",
    "serial number (optional)": "الرقم التسلسلي (اختياري)",
    "the bridge didn't answer as expected": "لم يردّ الجهاز كما هو متوقع",
    "{name} needs its dongle's COM port (like COM3): see Device Manager > Ports":
        "يحتاج {name} إلى منفذ COM الخاص بمحوّله (مثل COM3): انظر إدارة الأجهزة > المنافذ",
    "{name} needs its device ID in the address box": "يحتاج {name} إلى معرّف الجهاز في خانة العنوان",
    "{name} needs its Bluetooth address: press Find (headset on) or type it in":
        "يحتاج {name} إلى عنوان البلوتوث: اضغط بحث (والجهاز يعمل) أو اكتبه",
}

# words that mark a message as a problem (shown in amber), in both languages
PROBLEM_WORDS = ("can't", "couldn't", "didn't work", "not available", "failed", "must be", "problem",
                 "lost", "turn sending on first", "charge it",
                 "تعذّر", "لا يمكن", "لم تنجح", "فشل", "يجب", "مشكلة", "انقطع", "فعّل الإرسال أولًا", "اشحن")
