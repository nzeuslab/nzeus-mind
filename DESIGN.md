---
name: NZEUS Mind
description: One black wall of live tiles that turns an EEG headset into switches and live signals.
colors:
  void-black: "#000000"
  field-ink: "#0d1117"
  tile-graphite: "#161b22"
  tile-raised: "#202833"
  hairline: "#30363d"
  signal-white: "#ffffff"
  dim-slate: "#9aa4ae"
  live-cyan: "#22d3ee"
  live-cyan-bright: "#67e8f9"
  heart-red: "#b91c1c"
  contact-green: "#3fb950"
  calibrate-amber: "#f0a020"
  alarm-red: "#f85149"
  wave-violet: "#a78bfa"
  relax-alert: "#ff0000"
  relax-settling: "#be00d2"
  relax-calm: "#0028ff"
  relax-tile-low: "#c800a0"
  relax-tile-mid: "#8c00d2"
  pulse-faint: "#e9a3a3"
  cyan-glow: "#0e3a44"
typography:
  display:
    fontFamily: "Segoe UI Variable Display Light, Segoe UI Light, Segoe UI"
    fontSize: "76px"
    fontWeight: 300
  headline:
    fontFamily: "Segoe UI Variable Display Light, Segoe UI Light, Segoe UI"
    fontSize: "64px"
    fontWeight: 300
  numeral:
    fontFamily: "Segoe UI Variable Display Light, Segoe UI Light, Segoe UI"
    fontSize: "150px"
    fontWeight: 300
  tile-value:
    fontFamily: "Segoe UI Variable Display Light, Segoe UI Light, Segoe UI"
    fontSize: "46px"
    fontWeight: 300
  title:
    fontFamily: "Segoe UI Variable Display Light, Segoe UI Light, Segoe UI"
    fontSize: "34px"
    fontWeight: 300
  title-sm:
    fontFamily: "Segoe UI Variable Display Light, Segoe UI Light, Segoe UI"
    fontSize: "28px"
    fontWeight: 300
  banner:
    fontFamily: "Segoe UI Variable Text Semibold, Segoe UI Semibold, Segoe UI"
    fontSize: "20px"
    fontWeight: 600
  tile-name:
    fontFamily: "Segoe UI Variable Display Light, Segoe UI Light, Segoe UI"
    fontSize: "34px"
    fontWeight: 300
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, Arial"
    fontSize: "16px"
    fontWeight: 400
  label:
    fontFamily: "Segoe UI Variable Text, Segoe UI, Arial"
    fontSize: "15px"
    fontWeight: 400
  button:
    fontFamily: "Segoe UI Variable Text Semibold, Segoe UI Semibold, Segoe UI"
    fontSize: "15px"
    fontWeight: 600
  caption:
    fontFamily: "Segoe UI Variable Text, Segoe UI, Arial"
    fontSize: "13px"
    fontWeight: 400
  mono:
    fontFamily: "Consolas"
    fontSize: "15px"
    fontWeight: 400
rounded:
  none: "0px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  gap: "10px"
  md: "16px"
  lg: "24px"
  gutter: "44px"
components:
  tile:
    backgroundColor: "{colors.tile-graphite}"
    textColor: "{colors.signal-white}"
    typography: "{typography.tile-value}"
    rounded: "{rounded.none}"
    padding: "0 16px 12px 16px"
  tile-flash:
    backgroundColor: "{colors.live-cyan}"
    textColor: "{colors.void-black}"
  tile-heart-live:
    backgroundColor: "{colors.heart-red}"
    textColor: "{colors.signal-white}"
  tile-brain:
    backgroundColor: "{colors.field-ink}"
    textColor: "{colors.signal-white}"
  button-primary:
    backgroundColor: "{colors.live-cyan}"
    textColor: "{colors.void-black}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.live-cyan-bright}"
  button-primary-disabled:
    backgroundColor: "{colors.tile-graphite}"
    textColor: "{colors.dim-slate}"
  button-secondary:
    backgroundColor: "{colors.tile-raised}"
    textColor: "{colors.signal-white}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    height: "40px"
  button-secondary-hover:
    backgroundColor: "{colors.hairline}"
  button-outline:
    backgroundColor: "{colors.void-black}"
    textColor: "{colors.live-cyan}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    height: "46px"
    width: "250px"
  button-outline-hover:
    backgroundColor: "{colors.tile-graphite}"
  option-menu:
    backgroundColor: "{colors.tile-graphite}"
    textColor: "{colors.signal-white}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    height: "40px"
  input:
    backgroundColor: "{colors.field-ink}"
    textColor: "{colors.signal-white}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    height: "40px"
  back-control:
    backgroundColor: "{colors.void-black}"
    textColor: "{colors.dim-slate}"
    typography: "{typography.tile-name}"
    width: "170px"
    height: "48px"
  back-control-hover:
    backgroundColor: "{colors.tile-graphite}"
  calibration-banner:
    backgroundColor: "{colors.calibrate-amber}"
    textColor: "{colors.void-black}"
    typography: "{typography.banner}"
    rounded: "{rounded.none}"
    height: "52px"
  panel:
    backgroundColor: "{colors.tile-graphite}"
    textColor: "{colors.signal-white}"
    rounded: "{rounded.none}"
    padding: "16px"
  step-current:
    backgroundColor: "{colors.live-cyan}"
    textColor: "{colors.void-black}"
    typography: "{typography.body}"
    height: "48px"
  step-upcoming:
    backgroundColor: "{colors.tile-graphite}"
    textColor: "{colors.dim-slate}"
    height: "48px"
  step-done:
    backgroundColor: "{colors.tile-graphite}"
    textColor: "{colors.contact-green}"
    height: "48px"
---

# Design System: NZEUS Mind

Platform: a native Windows desktop app (Python, customtkinter on Tk), not web. Every value here is in the units the code uses: hex colours, and sizes in pixels at 100 % Windows scaling. Font sizes are the numbers passed to the app's `font()` helper; customtkinter widgets draw them as pixel heights and multiply by the Windows scale (a 46 renders 69 px tall at 150 %). Text drawn on a Tk canvas (brain view labels, band names) takes the same number as Tk points. Widths, heights and paddings are also multiplied by the Windows scale.

## Overview

**Creative North Star: "The Live Wall"**

One black wall of flat tiles, one tile per signal, each showing its live number and opening its own page. The wall is the whole interface: the visitor sees every signal at once, sees the next step written on the tiles themselves ("calibrate", "after you connect"), and clicks a tile to change what it does. It is a Windows tile grammar spoken in the NZEUS identity: pure black ground, graphite tiles, and one cyan that means "live". It must read across a room and on a phone screen in a filmed reel, so numbers are huge and light, and everything else is quiet.

Density is low and deliberate. A tile holds three things at most: a big light value, a lowercase name, and a dim hint line. Pages behind the tiles follow one frame: a "tiles" back control, a giant two-colour lowercase title, then the content on black. Explanations are short, dim, and wrap at 640 px.

Colour is earned. A tile stays graphite until its signal is live: the relax corner takes the relax colour only after calibration (and shows "--" until the signal is in), and the heart, the heart page panel and the mini bar heart turn deep red only while a clear pulse is read. The rejected default is the grey settings form with meters stacked in cards; there are no borders, bevels, gradients or shadows anywhere.

**Key Characteristics:**
- Pure black ground with flat graphite tiles separated by a 10 px black gap.
- One live colour, cyan: live values, the selected step, keyboard focus, the primary action and the second word of each title.
- Giant light-weight lowercase numbers and titles over small regular text.
- Square corners on every surface and control.
- Tiles state the next step until they are set up, and show "--" rather than a guessed number.
- The signature move: a tile floods cyan for about 0.6 s when its gesture fires.

## Colors

A black-and-graphite instrument with one electric cyan, a small set of status lamps, and signal colours that only appear when a signal is real.

### Primary
- **Live Cyan** (live-cyan): the one live/selected colour. Primary buttons, the active teach step, a "now" try box, band bars on the brain page (on the home tile they are cyan-glow with a 2 px cyan top edge, so the wall's cyan stays "press this" / "fired") and the first brain wave, a gesture name that just fired, keyboard focus rings, switch tracks, OSC addresses, and the second word of every page title ("nzeus **mind**", "send to **apps**"). Text on cyan is always black.
- **Bright Cyan** (live-cyan-bright): hover state of a primary button only.

### Secondary
- **Heart Red** (heart-red): the small drawn heart in the status line (it beats at the measured rate) while a clear pulse is read, hairline grey with "-- bpm" before that, hidden on headsets without a heart sensor; the pulse panel on the heart page; the mini bar's heart tile. White text on it. (Heart was a wall tile until 2026-11-27: a big red tile mostly said "--", so it moved up top and the keyboard tile took its place, 3 wide.)

### Tertiary
- **Relax Alert / Relax Settling / Relax Calm** (relax-alert, relax-settling, relax-calm): the three stops the relax score blends between (0 = alert red, 0.5 = purple, 1 = calm blue). They are what the Govee lights show. Never used for anything but the relax level.
- **Relax Tile Low / Mid** (relax-tile-low, relax-tile-mid): on screen the relax tile, mini tile and page bar blend magenta, violet, then relax-calm blue, so a low score never shows pure red next to the heart tile (two red tiles read as two hearts). White text on them.
- **Pulse Faint** (pulse-faint): the pulse line on the heart page while the beat isn't clear yet; it turns white once there is a bpm.
- **Cyan Glow** (cyan-glow): the soft ring round the head dot on the gestures page; a shade of the live colour, not a second accent.
- **Wave Violet** (wave-violet): the second brain-wave lane and the forward/back line of the head trace. Waves cycle cyan, violet, white, slate: never green, amber or red, which mean contact quality on the sensor dots right beside them. Band names under the bars are caption size (13, drawn 15) on the home tile too.

### Status
- **Contact Green** (contact-green): connected dot, a steady sensor, a caught try ("yes" box), a finished teach step, a reliable verdict.
- **Calibrate Amber** (calibrate-amber): the calibration banner and progress bar, connecting/calibrating dot, a busy sensor, battery at 15 %, "do this first" notes.
- **Alarm Red** (alarm-red): noisy or flat sensor, battery at 5 %, a bite crossing the line, "fired by itself" above 1, unreliable verdict text.

### Neutral
- **Void Black** (void-black): the window ground and every page background; also the text colour on cyan, amber and green fills.
- **Field Ink** (field-ink): drawing areas and inputs: the brain tile and its canvases, the head view, the bite meter, text fields.
- **Tile Graphite** (tile-graphite): a resting tile, panels on pages, the empty part of a bar, disabled buttons, unselected steps and try boxes.
- **Tile Raised** (tile-raised): secondary buttons and the arrow block of an option menu.
- **Hairline** (hairline): input borders, hover of a secondary button, canvas crosshairs and the zero line of a trace.
- **Signal White** (signal-white): values, names, titles and body text that must be read.
- **Dim Slate** (dim-slate): hints, explanations, field labels, placeholders, disabled text. 7:1 on black, 6:1 on a tile.

### Named Rules
**The One Live Colour Rule.** Cyan means live, selected, focused, or "press this first". It is never decoration, and no second accent colour joins it.

**The Earned Colour Rule.** A tile is graphite until its signal is real. Relax colour appears after calibration; heart red appears only while connected with a heart sensor. A coloured tile is a promise that the number on it is live.

**The Black-On-Light Rule.** Text on cyan, amber or green is black (void-black); text on heart red and on graphite is white or dim slate.

## Typography

**Display Font:** Segoe UI Variable Display Light (with Segoe UI Light, then Segoe UI)
**Body Font:** Segoe UI Variable Text (with Segoe UI, then Arial)
**Emphasis Font:** Segoe UI Variable Text Semibold (with Segoe UI Semibold)
**Mono Font:** Consolas (OSC addresses and the log)

**Character:** The Windows system face in two voices: a thin, oversized light cut for anything you glance at, and the regular text cut for anything you read. The weight is chosen by family name (the helper picks whichever exists on Windows 11 or 10), so weights are named, not numeric, in the code.

### Hierarchy
- **Display** (light, 76): the app name "nzeus mind" on the tile wall, white + cyan.
- **Headline** (light, 64): page titles, lowercase, white words then a cyan word.
- **Numeral** (light, 150; 130 on the relax page): the one big live number on the heart and relax pages.
- **Tile value** (light, 46): the live value or next step on each tile ("44%", "calibrate bite", "start here").
- **Title** (light, 34): the instruction at each teach step ("Do your "double nod" after each beep."). Stat blocks in the teach test use 54 light.
- **Title small** (light, 28; 26 for help step titles in cyan): gesture names in the gestures list, and plain-language notices.
- **Banner** (semibold, 20): the calibration instruction across the top.
- **Tile name** (light, 34): the lowercase name at the bottom of each tile ("brain", "gestures", "hands-free keyboard"). The "tiles" back label is regular 17.
- **Body** (regular, 16): explanations and switch labels. Dim slate, wrapped at 640 px.
- **Label** (regular, 15): field labels, menu text, secondary button text, gesture-list group headers ("built in", "yours" in semibold dim).
- **Button** (semibold, 15): primary button text.
- **Caption** (regular, 13, drawn at 15): the dim hint line on a tile, hints under gesture names, meter readouts.

### Named Rules
**The Light Giant Rule.** Anything read at a glance (titles, tile values, live numbers) is set huge in the light cut. Everything read closely is 15 to 19 in the regular cut (after the Readable Floor). Nothing sits in between in bold.

**The Lowercase Wall Rule.** The app name, page titles, tile names and tile hints are lowercase. Sentences of instruction keep normal sentence case.

**The Two-Colour Title Rule.** A page title is white then cyan; the cyan word names the place ("hands-free **keyboard**", "teach a **head gesture**"). A one-word title is all cyan.

## Layout

The window opens at 1320 x 900, or smaller to fit the screen (92 % of its width, 86 % of its height), and can grow to at most 1600 x 1040: maximising on an ultrawide stops there, so tiles never stretch into strips. On a screen too small for 1320 x 900 every text size scales down with the window (never below 75 %).

**The Readable Floor.** Every size of 17 or less is drawn 2 pt larger than the number written in the code (a caption written as 13 shows at 15), so nothing that must be read is small.

**The tile wall.** A 6-column, 2-row grid of uniform cells with a 10 px gap, inside a 44 px left gutter (34 px right). Rows and columns stretch with the window. Placement: brain 3 x 2 (left), gestures 3 x 1 (top right), hands-free keyboard 3 x 1 (bottom right). Relax lives in the brain tile's corner, heart rate in the status line.

**The header.** The app name top-left; under it the status line: dot, connection, headset, battery, an amber "gestures paused" while paused, the small heart + bpm, and Connect / Disconnect at the end in a slot of fixed height (it hides while the brain tile's big Connect shows). The header never changes height when you connect. Under that, one row: the setup step strip on the left (until all 4 steps are done) and the tools on the right: Pause gestures (only while connected, or while paused), Mini bar, Settings.

**Tile anatomy.** The live content fills the top of the tile (waves and bars, gesture cards, the keyboard picture); the name and hint are stacked bottom-left, 16 px from the left edge and 12 px from the bottom.

**Pages.** One frame for every page: the back control at top-left (34 px in, 18 px down), the headline 44 px in, then the body 48 px in with 32 px below. Explanation text wraps at 640 px. Content stacks with 14 to 24 px between groups.

**Rhythm.** 4 and 8 px inside control rows, 10 px between tiles and try boxes, 16 px inside panels and tiles, 18 to 24 px between groups, 44 to 48 px page gutters. The calibration banner pushes every page down by its 52 px height while it shows.

## Elevation & Depth

Flat. There are no shadows, borders, bevels or gradients. Depth is four tones of near-black stepped upward: void black (ground) → field ink (wells you draw or type in) → tile graphite (tiles and panels) → tile raised (secondary controls). The only lines are hairline input borders and canvas guides.

### Named Rules
**The Flat Wall Rule.** Surfaces are flat at rest and stay flat in every state. State shows as a change of fill or a 2 px cyan outline, never as lift.

## Shapes

Square. Every tile, panel, button, menu, field, banner, step and try box has 0 px corners. The only round forms are signal marks and the switch: the status dot (12 px), sensor dots, the head-position dot with its halo, and the switch track (52 x 26) and knob. Lines in the live views are 2 px (1.6 px in the small brain tile). The back control's arrow is drawn, not a glyph.

### Named Rules
**The Square Corner Rule.** Controls and surfaces have square corners. Circles are reserved for things that are a point of signal (dots) and for the switch.

## Components

### Tiles
Flat, bottom-anchored, and alive.
- **Shape:** square (0 px), graphite fill, no visible border at rest (a 2 px border drawn in the tile's own fill).
- **Content:** tile value (light 46, white), tile name (light 34, white: every tile says what it is in big letters; owner 2026-11-27), hint (13, drawn 15, dim slate; white on a coloured tile). Tiles carry live content, not only a word: the keyboard tile draws the top 3 rows of the real keyboard (English, the key the highlight starts on a lighter grey, not cyan; just its title under it, no hint line), the gestures tile is a 3 x 2 grid of cards, one per built-in gesture (+ one for yours): a solid figure like road-sign pictograms (nzeus_mind/pictograms.py: a filled head and shoulders drawn 4x and shrunk, eyes and mouth cut out; head + neck lean for tilts, eyes down / up + arrow for nod / look up, clenched teeth + x2 for the bite, closed lids for eyes closed; one colour per state; never emoji), the name, and what it does (bright cyan while connected, white while not); a gesture set to off is a sunken field-ink card with a dim picture and "off" (one word for "does nothing" everywhere: cards, drop-downs, "last:" line); the card floods cyan for 0.6 s when it fires, and blinks grey (line fill, white text) when an "off" gesture is seen, because nothing happened; a gesture set to "pause / resume gestures" says what it will do next ("pause all", or "resume" while paused) and is the one card that stays lit while paused, and the status line adds an amber "gestures paused"; under the tile name: "last: nod -> beep · just now" (paused: "paused · eyes closed to resume"). 
- **No filler:** a hint says something the tile doesn't (a time, a step, an example). "click here" and lines that repeat the name are cut.
- **Hover / Focus:** a 2 px cyan outline. Keyboard focus keeps it even when the mouse leaves. Tab reaches every tile, plus the relax corner on the brain tile and the heart in the status line (they open their pages too); Enter or Space opens its page. A tile rings only when it has the focus itself, not when something inside it does.
- **Setup state:** until its signal is ready, the value is the next step ("calibrate", "calibrate bite") or empty, and the hint says why ("after you connect", "click here · 45 s").
- **Signal colour:** relax takes its blended colour after calibration; heart is deep red only while connected with a heart sensor; brain is a field-ink well holding live waves, band bars and sensor dots. While disconnected the brain tile holds a large "Connect the headset" primary button (260 x 56), the only Connect on screen: the header Connect hides and setup step 1 stays graphite. If the last try failed or the headset dropped, the reason sits right under that button in amber 16 ("Couldn't connect. Is it on and charged, with its phone app closed?") with a "Change headset" button that opens Settings.

### Signature: the Flood
When a gesture fires, its tile fills cyan for about 0.6 s and its text turns black, then returns to its own colour. It is the only motion in the app and it means "that just happened". Hover outlines sit on top of it. Applies to the gestures tile today; any new tile with a discrete event should flood the same way.

### Buttons
- **Shape:** square (0 px), 40 px high (46 to 56 for page-level actions), no border.
- **Primary:** cyan fill, black semibold 15 text; hover bright cyan. One per area: Connect, Calibrate, Start, Save, Open the keyboard.
- **Secondary:** tile-raised fill, white regular 15 text; hover hairline. Find, Wrong click (F), Missed (M), cancel, remove.
- **Outline:** black fill, 2 px cyan border, cyan 16 text, 250 x 46. For starting a side flow ("teach a head gesture", "make a combo"). Hover and focus fill graphite.
- **Focus:** a 2 px cyan ring (outline buttons show focus as the graphite fill). Enter and Space press the focused button.
- **Disabled:** graphite fill with dim slate text, so it never looks pressable.

### Inputs / Fields
- **Text field:** field-ink fill, hairline border, square, 40 px high, white 15 text, dim placeholder.
- **Option menu:** graphite fill with a tile-raised arrow block on the right, square, 40 px high, white 15 text; the dropdown list is graphite with tile-raised hover. Focus turns the arrow block cyan. Enter or Space opens it.
- **Switch:** 52 x 26 track, cyan when on, label in body 16 white. Focus turns the label cyan. Enter or Space toggles it.
- **Disabled:** controls in the header grey out while connected (headset and address are locked during a session).

### Navigation
- **Back control:** a drawn left arrow plus where it leads ("tiles", or "gestures" from the teach and combo pages) in dim 17, a 170 x 48 target at the top-left of every page. Hover fills graphite; keyboard focus shows a 2 px cyan ring. Esc does the same from anywhere.
- **Tile wall as home:** there is no menu or tab bar; tiles are the navigation. (A sidebar layout was built and compared on 2026-11-27 and removed: it read as a generic dashboard.)
- **Setup strip:** under the status line until all four are done, then hidden: "set up" in dim 15, then 4 buttons fitted to their text ("1  connect" ... "4  calibrate relax"). Done: black fill, green text with "· done". Next: cyan with black text. Later: graphite with dim text. Each opens the page where you do it.
- **Pause gestures:** a secondary button top right, beside Mini bar, shown while connected (or while paused, so you can always resume). While paused it is amber with black text ("Resume gestures") and the gestures tile says "paused". The gestures page switch is the same setting.
- **Remove** (your taught gestures and combos) asks once: the first press turns it amber "Sure?" for 4 s, a second press removes.

### The 3-tile wall (2026-11-27)
The owner asked to simplify again: the wall is brain (3x2), gestures (3x1) and hands-free keyboard (3x1).
- **Relax** is a corner of the brain tile (it is the alpha wave): a 26 px colour square in the relax tile colour + "relax 62%" in light 34; click = relax page. Its big colour tile is gone; the colour square keeps it on camera.
- **Eyes closed** is a gesture in the list (relax level above 70 % for 3 s fires once, below 40 % re-arms).
- **Settings** (secondary button with a drawn Pillow gear, never an emoji) is a tile wall like home, filling the page (owner 2026-11-28: no big empty black areas): 6 columns x 2 rows. Top: headset (3 wide: picker, address, Find; its state "connected · 87%" / "not connected" big) and start (3 wide: the connect-by-itself switch; "on" / "off" big). Bottom: lights (2 wide, switch + on/off), send to apps (2 wide tile you open; "on · 9000" / "off"), log (1) and how to use (1). Tiles you use in place hold their control top-left; their state is a light 46 value above the name, white when on, dim when off. Those pages' back arrows lead to settings.
- The header: Connect / Disconnect at the end of the status line; Pause gestures, Mini bar, Settings in the tools row; the status line shows the chosen headset while not connected.
- **Keyboard tile:** the picture of the English keys; under its name, only while the keyboard is open: "open now · bite close twice on it to come back here". The keyboard has a close key (bottom row, two bites like Send) so a hands-free user can leave it; NZEUS Mind reconnects by itself. Beside close sits a **center** key (توسيط): one bite and the way the head sits right now becomes "straight" in both directions, for when the dot drifts. Calibration asks you to look at the keys, and learns "straight" only from a still moment at its end; a head held still and off to the side for 8 s re-centres sideways by itself.

### Mini Bar
A separate always-on-top window (860 x 112) at the top right of the screen, black ground, 8 px gaps: a 2-wide gestures tile, a relax tile and a heart tile in the same tile grammar (light 30 value, a 14 line under it saying what it is), then Pause and Open stacked on the right. The gestures tile floods cyan when a gesture fires and reads "nod" over "→ play / pause · just now". Opening it minimises the main window; Open, its X, Esc or clicking a mini tile bring the main window back.

### Hands-free keyboard window
The keyboard (type_hands_free.py, its own pygame window) uses the same tokens: black ground, field-ink message box, flat graphite keys with no outlines (suggestions on field ink), the highlighted key cyan with black text, a typed key blinks white, Send / close asking "Sure?" are amber with black text. Segoe UI throughout (light for the big toasts), all labels lowercase ("suggestions", "your head", "your bite"), "nzeus" white + "mind" cyan top-left. The help line is plain words: "bite = type · left only = delete · right only = space". "Headband lost" is a flat amber panel with black text. The bottom row has a close key (two bites) so a hands-free user can always leave.

### Hands-free start
Everything a hands-free user needs after a helper's one-time setup: Settings > "Connect by itself when the app starts", bite and relax calibration saved for each headset (calibration file next to the settings), and a gesture action "open the keyboard" (card text "keyboard").

### Messages line
What the app says (it used to reach only the log) shows along the bottom of every page, 48 px in, body 15: dim for news ("Sent /nzeus/test 1 to 127.0.0.1:9000."), amber for problems ("Lights not available…", "Relax calibration didn't work…"), for 6 s (10 s for problems), then it clears. The line keeps its height when empty, so pages never jump.

### Nothing that does nothing, silently
- A relax calibration where alpha doesn't rise with eyes closed (under x1.0) fails: the earlier calibration stays in use, step 4 stays not done, and the relax page says so in amber with the fit tip. (The simulated headset keeps it, and says why.)
- A combo set to "off" can be saved (it still goes to other apps), but the page says in amber that it does nothing yet.
- Scrolling lists follow the keyboard focus: Tab to a row below the fold scrolls it into view.

### Round 7 details (2026-11-28)
- **Status line:** its words sit in a box of fixed width (760, scaled), with "gestures paused" right after them, so the heart and Connect / Disconnect never move when the words change.
- **Brain tile on the wall:** band bars are slate (dim) with a 3 px cyan live edge and the share under each ("beta 42%"); the sensor dots are also said in words ("contact good", amber "2 sensors: press on").
- **Relax graph:** the line is the relax colour lightened 35 % toward white (reads on field ink); the "above this for 3 s" label sits on its own field-ink patch, drawn over the line.
- **Bite calibration (owner 2026-11-28):** the calibrate button itself shows each step: amber "Relax your face and jaw 4 s" (with an amber progress bar), then amber "Now bite down once" while the live bar shows the bite, then green "Calibrated ✓" for 4 s (or amber "No bite seen: try again" after 10 s). Biting twice to test is not taken as a double-bite gesture. Disabled buttons are hairline-grey filled (visible on black and on tiles).
- **Gestures page left column:** a fixed width (430, scaled). A live number changing width used to resize the column and shake the whole page.
- **Hands-free keyboard start:** its window opens at once with "connecting the headband…" and a sliding cyan light; a failed connect says so in amber for 6 s. The app's keyboard page is two short lines; its button reads "Opening…", then "Keyboard open" (disabled) with how to come back.
- **Words:** "never" for a gesture that hasn't fired; multipliers as "1.3×"; app messages like "nod → beep", never shouted.
- **Hands-free keyboard in Arabic:** every word on it follows the keyboard's language (hint, labels, help lines, counts, headband lost), right-aligned in the Arabic font; numbers are drawn as their own piece beside the words.

### Gestures page
- Left column (impeccable verdict 2026-11-28, owner agreed): two readings, two graphite panels, 10 px apart like wall tiles: "bite strength" (meter, calibrate, F / M) and "your head now", whose view grows to fill the height. Below them, on black, the page's actions: the "gestures on" switch (it turns off every gesture, the list too, so it is not inside a reading's panel), then "teach a head gesture" and "make a combo" (cyan outline buttons, full column width). The column runs the full height and ends level with the list box; Tab goes switch, teach, combo.
- The list box is never shorter than the visible area, so both columns end on the same line at any window size.
- Every action menu is grouped, "off" first, with a line between groups: off | play / pause, next, previous, mute | lights, beep | pause / resume gestures, open the keyboard | record a shortcut…, open an app or website…, type text…
- A gesture's menu always shows what it really does, even when the action was changed somewhere else.
- The list is ONE flat graphite box (owner 2026-11-28: "why not one bounding box"), no border, holding both sections ("built in", "yours"). Every row shares the box's columns, so they line up: the gesture's solid figure (64 px; white when it does something, slate when off) | light 28 name over its dim hint | the action menu (270 wide, field-ink, one shade darker than the box) and "never" / "14 s ago" | Remove on your own rows. While a record / open / type editor replaces the menu, "never" steps aside for it.

### Pages fill the window (owner 2026-11-28)
No page leaves a big empty black area. The pattern: explanations and controls in a left column (text wrapped at 430 px), and the page's live or visual thing filling the right.
- **Relax:** the big number, bar, button and text left; right: "the last 2 minutes" graph on field ink, the line in the relax colours, a dashed line at 70 % labelled "above this for 3 s = eyes closed".
- **Heart:** the number and text left; the pulse wave fills the right (graphite until a clear pulse, then heart red).
- **Hands-free keyboard page:** text and Open the keyboard left; right, six how-to cards with the solid figures (tilt = move, nod / look up = row, bite = type, left only = delete, right only = space, close key bite twice = back). The "bite" figure is the teeth without the x2.
- **Combo:** the form, then a big preview filling the rest: three cards, first gesture -> then gesture (within N s) -> what it does.
- **How to use:** six tiles in a 3 x 2 grid: the 5 steps (cyan number, light title, dim text) and "good to know".
- **Teach:** the live head trace ("your head, last 6 s") fills the space under each step, from step 1, so you can try the movement first.
- Cards on a canvas share one drawer (graphite card, white figure, light title, dim or bright-cyan line).

### Send to apps page
Two columns that fill the page. Left (430 px text): what it is, the sending switch with address and port, then one giant light number (130): messages a second right now ("off" dim when not sending) with "messages a second · 1234 sent" under it, and "Send a test" (sends /nzeus/test 1). Right: the message table on a graphite panel, its rows sharing the full height. No instructions that need Python.

### Calibration Banner
A full-width amber bar, 52 px high, black semibold 20 text, shown above whatever page is open while the user is asked to do something ("Eyes CLOSED, relax (2 beeps = open)"). A "Cancel (Esc)" secondary button sits at its right end; Esc cancels too. Cancelling keeps the calibration you had before. The matching progress bar on the relax page is amber on graphite, 30 px high.

### Step Strip and Try Boxes (teach flow)
- **Step strip:** four equal graphite cells, 48 px high, numbered lowercase steps in body 16. Current step: cyan with black text. Done: green text. Upcoming: dim slate.
- **Try boxes:** 64 x 64 graphite squares with a light 24 number. "now" is cyan with black text; "yes" is green with black text; "no" is filled heart red with white text.
- **Stat blocks:** 220 x 110 graphite squares with a light 54 number and a dim 15 label under them.

### Panels and Lists
- **Panel:** a graphite block with 16 px inside padding and a dim 15 label at the top (bite strength, your head now, the OSC table).
- **Gesture list:** rows of a light 28 name with a dim 13 hint, an action menu (360 wide), and a "last fired" readout in dim 15 that turns cyan, with the name, for 3 s after it fires. Group headers in semibold dim 15.

## Do's and Don'ts

### Do:
- **Do** keep the wall to the three tiles; a new signal gets its own page (or a corner of a tile, like relax) and earns a wall tile only if people glance at it all the time.
- **Do** keep a tile graphite (#161b22) until its signal is live, and write the next step on it while it waits.
- **Do** show "--" or "no sensor" instead of a number the headset can't back.
- **Do** use cyan for the live value, the selected item, the primary action, and keyboard focus, with black text on it.
- **Do** give every control a keyboard path: Tab reaches it, Enter or Space uses it, and focus shows in cyan (2 px ring on tiles, buttons and the back control; cyan arrow block on menus; cyan label on switches).
- **Do** grey disabled buttons to graphite with dim slate text.
- **Do** flood a tile cyan for about 0.6 s when its event fires; that is the app's one motion.
- **Do** keep targets large: 40 px minimum control height (Connect / Disconnect, Remove, Cancel and Change headset included), 170 x 48 for the back control, 64 px try boxes.
- **Do** open every page with the "tiles" back control and a two-colour lowercase light title.

### Don't:
- **Don't** add borders, bevels, gradients or shadows to tiles, panels or buttons.
- **Don't** round the corners of tiles, panels, buttons, menus or fields; circles are only for signal dots and the switch.
- **Don't** use cyan as decoration, and don't add a second accent colour beside it.
- **Don't** colour the heart red before there is a clear pulse, or the relax tile before calibration.
- **Don't** put white text on cyan, amber or green.
- **Don't** set titles or tile values in bold; size and the light cut carry them.
- **Don't** stack meters in bordered cards or build a grey settings form; a new setting lives on its own page or in Settings.
- **Don't** show focus by hover alone; keyboard focus must be visible without a mouse.
