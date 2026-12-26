# Govee Light Builder

**Your own control app for Govee permanent outdoor lights.** Draw your house in 3D, put every light where it
really hangs, and play effects that follow your peaks, corners and eaves. It runs on a small computer at home
and talks to the lights over your own network: no Govee account, no cloud.

![The house turning while a rainbow runs along the eaves and peaks](docs/img/hero.gif)

[See it](#see-it) · [What's new](CHANGELOG.md) · [Install on Proxmox](#install-and-update-proxmox) · [Install on a Raspberry Pi](#install-and-update-raspberry-pi) · [First run](#first-run-setup) · [Troubleshooting](#troubleshooting)

## See it

*Every picture and clip is the app itself, playing on a rendered house.*

### Switch looks, then push them to the house

Everything you pick, build or try plays in the picture first, marked **PREVIEW**. Nothing changes outside until you
tap **▶ Push to LIVE**. **✕ Clear** throws it away.

![Tapping two looks, each playing in the picture, then Push to LIVE](docs/img/switch-looks.gif)

### Live effects that know your roofline

Fireworks burst across the gables, candy stripes travel along the eaves, rain runs down from the peaks. The picture at
the top of the app shows what every light is doing, and you can turn the house with a finger.

| Candy cane | Fireworks |
|---|---|
| ![Red and white stripes moving along the roofline](docs/img/effect-candy.gif) | ![Fireworks bursting across the roofline](docs/img/effect-fireworks.gif) |

### Draw your house, place every light

Tap a roof edge where the lights start and where they end, and the app spaces them for you. Then drag, add or delete
single lights until it matches the real thing. Took a few out? **Space this eave evenly** gives the rest the same gap.
Mark the control box and the power injectors, and add porch bulbs to the same picture.

![Tapping a light, then spacing every light on that eave evenly](docs/img/space-evenly.gif)

### Pick a look or build your own

Ready-made looks show a preview on your own house. In **Create**, stack effects, choose which part of the
house each one plays on, and change colours, speed and timing while you watch.

| Browse | Create |
|---|---|
| ![The Play page: what's on, and the ready-made looks](docs/img/looks.png) | ![The effect editor, choosing where an effect plays](docs/img/create.png) |

Or paint the bulbs yourself:

![Dragging over the bulbs to paint them red, green and gold](docs/img/paint.gif)

### Let it run itself

On at sunset, off when you say. A calendar with holiday looks, countdowns and shows, real snow and rain from the
weather, and celebrations when your team scores.

![The schedule and its calendar](docs/img/schedule.png)

### Share what you make

**Create → Share this look → Send it.** No account needed. Once it is approved, everyone gets it with their next
update, tagged **Community**, with your app's made-up name (like *BearPillow*) under it. Only the look is sent, nothing
about your house. More under [Sharing looks](#sharing-looks).

## About

Started from [breathecounseling/GoveeLightsController](https://github.com/breathecounseling/GoveeLightsController)
(MIT, see [LICENSE](LICENSE)) and cut down to the eave lights. Removed: hologram fans, WLED,
FM radio, the visitor page, music sync, and words, numbers and pictures on the roof peak.
The untouched original is commit `71b4019`.

Per-bulb effects use **undocumented LAN commands**; a Govee firmware update could change or
block them. **Stop** switches the lights off; *Release to Govee app* in the power menu hands them back.

## Install and update (Proxmox)

* **Install:** run [`deploy/proxmox-lxc.sh`](deploy/proxmox-lxc.sh) on the Proxmox host as root.
  Its options are listed at the top of the file.
* **Update by hand:** `pct exec <CTID> -- govee-lights-update`
* **Logs:** `pct exec <CTID> -- journalctl -u govee-lights -f`

## Install and update (Raspberry Pi)

* **Install:** copy [`deploy/raspberry-pi.sh`](deploy/raspberry-pi.sh) to the Pi and run
  `sudo bash raspberry-pi.sh`. Its options are at the top.
* **By hand:** `sudo govee-lights-update`

## Updates

Both installs update themselves overnight, between 3:30 and 4:30 am. In the app, **More → Updates** has a button
to check right away and a switch to turn the nightly ones off. A version that doesn't start is taken back out and
skipped until a newer one comes. The app itself has no rights over the system: the button only leaves a note that
systemd acts on.

Settings, the house map and saved looks live in `/var/lib/govee-lights` on the Pi or in the container;
updates never touch them. The app needs Python 3.10+ and nothing else.

Before the first run, turn on **LAN Control** for each light box in the Govee app (device →
settings), and keep the container on the same network and subnet as the lights. It uses UDP
4002 (the lights' replies) and TCP 8080 (the web page).

## First-run setup

The first time you open the app it walks you through:

1. **Find your light boxes:** *Search* finds boxes that have LAN Control on (or add one by
   IP address). Name each one (e.g. *Roof*, *Gable*, *Porch*), enter its number of bulbs
   (count them: the number in the Govee app can be wrong) and put them in the order they run along the house. *Blink*
   makes a box flash so you can tell them apart. Each box becomes a straight line in the
   app; map the real shape later (below).
2. **Where is the house:** *Use this phone's location* (needs an `https://` or `localhost`
   page; the position is rounded to about 1 km), pick a nearby city, or type latitude and
   longitude. Used only for sunset times and the sky colours, on your computer. Tick the box
   to switch on at sunset and off at 11 pm.
3. **Follow a team (optional):** for game-day celebrations and the holiday calendar's
   game-day look.

Run it again any time from **More → App**. Everything lives in one file,
`govee_config.json`, in the state folder above.

## My house (3D)

**House** in the menu. **Draw a line of lights**: tap the roof edge where the first light is, then where they
end; the page puts a light every 20 inches along the edge, over peaks and round corners. Then fix single
lights: tap one to **delete** it or **add one before or after** it, or drag it to where it really hangs. Only
that light moves. **Undo** takes back any change. Two lights beside a point count as a peak and one at a turn
as a corner; the buttons under a light change that. **Shine it on the real house** lights that bulb white.

**Space this eave evenly**, under a light you tapped, gives every light on that straight stretch the same gap. The first
and the last stay where they are, so put those in place first.

**Show these colours on my real lights** lights the house the way the picture does: red at each peak, green at each
corner, cyan at the control box. Look outside to see which light is off.

**Save to my lights** makes every effect follow that shape and adds *Peak lights*, *Corners*, *Gable
slopes*, *Flat eaves* and *Sides* as parts a look can play on. Undoing a save is under More → Place the lights → *Map the bulbs
with your camera* → *Undo last*.

**Add, split or remove eave lines** shows every eave as a line, with or without lights: drag a corner or a whole line, or add
and delete lines. Lights on a line move with it.

**Add a porch light** puts single Govee bulbs (an H6008 in a lantern, say) on the picture and into every look.
It first asks every device on your Wi-Fi. A bulb answers once **LAN Control** is on for it (Govee Home app: the bulb,
the gear); then it is driven directly, like the eave lights, with no Govee account. Some older bulbs don't have that
switch. The last resort is Govee's cloud with your Govee API key: a few colour changes a minute. In *Colour each part* they have a colour of their own.

The house itself is one file, made from photos and loaded with *Load your 3D house*. An AI can make it from
your photos: [docs/HOUSE-FILE.md](docs/HOUSE-FILE.md) has the prompt and the steps. It is kept in the state
folder, not in this repo, so every install has its own. The page shows as much of the house as has lights on
it and fades out the rest.

## Mapping your house

Effects know where every bulb is, so ripples, sweeps, fire and snow follow the
roofline. After setup each box is a straight line. To get the real shape:

* **Camera mapping** (More → Place the lights → *Map the bulbs with your camera*): the lights blink a code,
  you film them for about 30 seconds from the street, and the phone works out where every
  bulb is. Nothing is uploaded. Undo restores the previous shape.
* **Map from the street** (More → Place the lights → *Map from the street (no camera)*): for a house with a
  tree in the way. Light one bulb, step it along, tap which corner it's on; a few tape
  measurements or taps on a daytime photo settle the gables. It shows how sure it is of
  each part before you use it, and keeps whatever the camera already mapped. See
  [docs/MAPPING.md](docs/MAPPING.md).
* **Zones** are named parts of the house (for example *Porch* = bulbs 0-40 of *Roof*).
  Layers can target a run or a zone. A layout file can set zones, hidden bulbs and shapes
  in one go: see [`layouts/examples/gable-house.json`](layouts/examples/gable-house.json)
  for the format, and import your own file with `python -m goveelights layout import <file>`.
  The example is a reference for one particular gable house, not something to import onto
  a different one. A layout made for other boxes is mapped onto yours by run name, then by
  order; it never adds boxes that weren't found on your network, a box whose bulb count
  differs from the file keeps its own shape and hidden bulbs, and zones for runs you don't
  have (or named like one of your runs) are skipped.
* Preview any preset on a layout file without lights:
  `python3 tools/preview.py sleigh-grand-tour --layout layouts/examples/gable-house.json`.

## Match the runs (colour and brightness balance)

Runs of different ages or batches can show the same "warm white" or "red" a little
differently, and a long run can be dimmer at its far end. More → **Match the runs**:

1. Tap a colour (warm white, cool white, red, green, blue, gold). Every run shows it at
   once, over whatever is playing. If the lights were off, they switch on for the test.
2. Look from the street. On any run that looks off, tap **A bit warmer / cooler /
   brighter / dimmer**. Each tap shows on the lights straight away. "A bit brighter" on a
   run that is already at full makes the other runs a little dimmer instead (a run can't
   go brighter than its bulbs). The app tells you when that happens, and it never takes the
   other runs below 60% this way.
3. **Fine-tune** has sliders for brightness, red, green, blue, mid-tones, and **Far end**:
   if the far end of a run looks dimmer than the start, slide it up a little. The start
   of the run then dims gently to match the far end.
4. **Stop the test**. What was playing comes back (and lights that were off go off
   again). The test also ends by itself after 3 minutes without the app open, when you
   leave the More tab, or when a show or celebration starts. It won't start while a show
   is playing.

**Make it look its best** (the big button at the top of the card) walks the same test
from the street in five steps, each with a test colour on every run and the two buttons
that step needs on each run:

1. *Colours right?* (gold): a run that looks pink or pale goes through **Colours look
   wrong?** below.
2. *Same brightness* (warm white): runs whose bulbs face the street usually look
   brighter than ones that point down or away; bring the brightest run down rather than
   the others up.
3. *Same white* (cool white): **A bit warmer / cooler** until the whites match.
4. *Soft colours* (a half-bright white): **Looks washed out / Looks too dark** sets that
   run's mid-tones (its own gamma on top of the global one).
5. *Dim end* (a slow fade to off and back): **Flickers when dim** raises that run's *dim
   floor*: below it a bulb is either off or at the floor, steady, never the alternating
   levels of "Smooth dim fades" that some boxes show as flicker at the very bottom.
   Each tap also trims the faintest glow (below half the floor goes off), so stop as soon
   as the fade is steady; the floor goes up to 16 of 255.

The settings are kept per run in the config (`"calibration": {"brightness", "gain":
[r, g, b], "gamma", "fade", "floor"}` under the box; `floor` only when set) and apply to every look and show at
the very last step before the frame is sent, after the global brightness and late-night
dimming. A run you never touched sends exactly what it did before. **Reset all runs**
puts everything back. An older `"trim"` setting is read as the gain.

### Colours look wrong? (colour order)

If reds look **pink**, orange looks pink and blue looks green or cyan (a Broncos game in
pink and cyan instead of orange and blue), the box is most likely reading red, green and
blue in a different order than the app sends them. That is wiring, not taste, so it is
fixed per run: More → *Match the runs* → **Colours look wrong?** (also linked from the
Bulb check card).

1. Every run shows one plain test colour. Answer from the house, not the phone: look at
   each run outside and tap **Red**, **Green**, **Blue** or **Other / off**.
2. **Next: the second colour**, same question. From the two answers the app knows the
   order (the third colour follows); **Check with a third colour first** is an optional
   check, and an answer that doesn't add up leaves that run alone and says so.
3. **Fix it and show me** saves it and shows orange and blue stripes on every run. Switch
   **Before / After** to see the difference from the street. **Undo** puts the old orders
   back; **Done** gives the house back to what was playing.

It takes over the lights the way the Bulb check does: the show carries on underneath and
comes back when you tap Done (either one), leave the app, switch the lights off, stop,
pick something, or after 4 minutes without a tap, and it won't start while a show is
playing. Lights that were off (or on only for a celebration) switch on for the test and
off again after it. One test at a time: it won't start during a Bulb check, and the Bulb
check and Match the runs' colours wait until it is done (starting it ends a Match test).

If a run whose order changed had colour nudges from Match the runs ("A bit warmer" and so
on), the result says so: those nudges were set while its colours were mixed up and now act
on the other colour, so check that run in Match the runs again (or reset it there).

Know your wiring already? Open **Colour order of each run** in the same card and pick it
(R-G-B is normal; R-B-G is green and blue swapped, G-R-B red and green, B-G-R red and
blue). It is stored per box as `"color_order"` (RGB, RBG, GRB, GBR, BRG or BGR) and applied
at the very last step of everything sent to that box: the show's frames, the Govee cloud's
colours, and the test colours in the Add a light box card and diagnostics. A box without
it sends exactly what it always did. **Reset all runs** does not change it (wiring, not
taste); *Take it out* on an added run puts it back as it was before the run was added, and
*Change* keeps it.

Palettes are editable too (More → **Palettes**, and the colours of a preset in Create),
but pink reds *everywhere* are almost never the palette: it is the colour order, or bulbs
whose blue is strong (then "A bit warmer" for that run helps). Run the test first.

## Presets on your house

The built-in presets were designed on a house with runs and zones called *Peak* (a zigzag
up the front gable), *Eaves*, *Accent*, *Porch*, *Lower roofline*, *Whole front gable* and
so on. On your house, a layer aimed at a name you don't have plays on a stand-in, and
Create shows that part instead:

1. your own alias for it, from `"target_aliases"` in `govee_config.json`;
2. otherwise a run or zone of the same role: *peak* (names with peak, gable, apex, tree,
   zigzag), *roofline* (roof, eave, gutter, front), *porch* (porch, garage, door, entry),
   *accent* (accent, window, trim);
3. otherwise the whole house (or `"*"` in your aliases).

```json
"target_aliases": {"Peak": "Gable", "porch": "Front door", "Accent": ["Garage", "Shed"], "*": "all"}
```

## Making your own look

**Create** opens the look that is playing; **Open a look…** picks another. A look is a stack of effects: the top one goes
over the ones below. For each one, choose the **Effect**, its **Colours**, **Where** it plays, and **Adjust** and **Timing**.

* **Quick changes** (*Calmer*, *Livelier*, *More sparkle*…) change the whole look at once. **See what each one does**
  plays each one next to yours.
* **Paint bulbs myself**, under *Add another effect*: pick a colour, then tap or drag over the bulbs. The ones you don't
  paint show the effect below.
* **Save** a ready-made look and it becomes your version; the original can be put back. **Save as new** keeps both.
* **🗑** on a card deletes a look. Deleted ready-made looks can be put back from the end of the list on Play.

## Sharing looks

**Create → Share this look**, on a look you saved. **Send it** needs no account; *Or send it through GitHub* does the
same with yours. What goes along: the look's name, tags, effects and colours, and the name this install was given. Nothing
about your house, your lights or your network. Parts with a name only your house has are left out.

* **Your name** is two words picked from the computer's network id, like *BearPillow*. It is under More → **Community
  looks**. It can't be changed, so nobody can put something rude there.
* **See the looks waiting for approval**, on the same page, plays each one on your own house.
* **For the owner of the repo:** put the label `approved` on the issue and the look is checked and added by itself.
  Close the issue to turn it down. Setting up a mailbox for your own copy: [docs/MAILBOX.md](docs/MAILBOX.md).

## Shows, playlists and the schedule

* **Playlists** rotate presets with crossfades. **Shows** are cue lists with transitions
  (wipe, rise, iris, flash...); **showtimes** start them automatically.
* **Schedule**, in the menu: on at sunset (or a time), off at a time, with rules by
  date, holiday (`thanksgiving+1`, `easter`...) or weekday, late-night dimming and a morning
  window. Without a location the lights come on at the fixed on time.
* **Late-night dimming:** from a time, the lights fade down to **How dim** (5-100% of their
  brightness) over **Fade over** (0-120 minutes, in single steps; 0 drops straight there; a
  value saved some other way, like 180 minutes, is shown and kept as it is until you move
  the slider) and stay there
  until they go off. **Try it now for 10 seconds** shows that level on the house, then puts
  it back exactly as it was (by itself, even if you close the page; tap it again to stop
  early).
* **Fade out before off:** the last 5 to 60 minutes of the evening can slowly dim from full to off
  instead of switching off at once.
* **Holiday calendar:** one tap adds a ready-made year (Valentine's, St Patrick's,
  Easter, July 4th, Halloween, Thanksgiving, Christmas, New Year, January winter scenes,
  and NFL Sundays in the fall for the team you follow), after your own rules.
* **What's on** (top of Play): what is playing, what comes next, and the next two nights. The Schedule page has the same
  plan with a checklist and one-tap fixes.
* **Weather** (Schedule → Shows & extras): adds snow, rain, lightning or wind to whatever is playing when it happens
  outside. Off until you switch it on.

## Game day

Schedule → Shows & extras → **Game day**. Off until you switch it on and add a team (or name one in the
first-run setup). While the team plays, the app reads the score from ESPN's public
scoreboard; when your team scores or wins, the lights play a short celebration in the team's
colours and then go back to what they were doing. **Delay to match TV** (30 seconds unless
you change it) holds the celebration back so the house doesn't spoil the play. **Check my
teams** goes through every team you added: ESPN knows it, its colours, its next game, and each
celebration to try in that team's own colours, without a game.

**Looks that follow your team.** In Create → Colours, use **Team 1** and **Team 2** in place of a
colour, or pick **My team** under Teams for both at once. They are the colours of the team you
added; with more than one, whoever is playing now, then whoever plays today, then the first in the
list. A celebration that uses the look plays in the colours of the team that scored.

## Remote access

On home Wi-Fi the app needs no login. To use it away from home, set a password
(More → Security) and put it behind Cloudflare Tunnel + Access or Tailscale, ideally on
a small always-on box at home (a laptop you take with you can't run the show): see
[REMOTE.md](REMOTE.md) and [SECURITY.md](SECURITY.md). Never forward a router port to it.
The page installs like an app (Safari → Share → Add to Home Screen, or Chrome → Install
app); the icons come from `tools/make_icons.py`.

## Troubleshooting

**No boxes found.** Check *LAN Control* is on for each box in the Govee app (it can take a
minute after switching it on), and that the computer is on the same network (not a guest
network, and not a different subnet behind a mesh or second router). Allow UDP 4002 in the
firewall. With several network adapters (VPN, Hyper-V, Docker), start with
`--bind-ip <this computer's LAN address>`. You can also add a box by IP address.

**A box is found but nothing lights up.** Open diagnostics (More → Devices → *Open diagnostics*),
tap *Check* on the box: "ignores commands" means it answers discovery but not control
(seen on an H705E with older firmware). Power-cycle the box and try *Enable realtime*
twice. Please report the model and firmware. More → *Add a light box* has a phone checklist
(LAN Control switch, firmware, Wi-Fi, power-cycle), a one-tap *Is it answering now?* and,
as a last resort, a slow Govee-cloud output: [docs/FOURTH_RUN.md](docs/FOURTH_RUN.md).

**A few bulbs are dark, stuck or the wrong colour.** More → *Bulb check* walks a run with a
bright marker and a colour test, and keeps the bulbs you mark dark so chases run
past them; re-hung bulbs can be re-mapped on their own: [docs/BULB_CHECK.md](docs/BULB_CHECK.md).

**The page never loads.** Check the service (`systemctl status govee-lights` in the container).
Some routers isolate Wi-Fi clients (AP/client isolation); turn that off for your home network.

**Sunset times are hours off.** The computer's time zone must be the house's time zone;
the Tonight checklist warns when they don't match.

**Effects stutter.** Lower the frame rate (More → Output; 20 fps is a good default) and
keep the computer on a wired or strong Wi-Fi connection. More → **Output health** says
which part is struggling: the frame timing of the whole house (a frame every 50 ms at
20 fps, how even, how far apart the boxes get it) and one line per box ("Peak: smooth",
"Accent: missed 3 of the last 12 status checks. Wi-Fi signal weak at that corner?").
Govee boxes don't report their Wi-Fi signal or lost frames, so the app watches how quickly
each box answers the self-heal loop's status checks (every 20 s while live).
**Copy diagnostics report** there gives a plain-text summary for a message or a bug
report (`GET /api/report`), with IPs and MACs cut to their last part and no location,
password, remote address or keys.

**The Govee app shows the lights as busy.** The app holds the lights while it is live.
Use *Release to Govee app* in the power menu, or quit the app, and the Govee app has them again.

## Diagnostics (More → Devices → Open diagnostics, or `python -m goveelights diag`)

| Tab | What to do | What it tells us |
|---|---|---|
| Devices | Scan, then **Identify** each box (it blinks off/on 3x) and rename it (e.g. "Front"). | Which box is which run; IP/MAC/SKU/firmware |
| 1 Razer | Enable realtime, tap a colour. Record *whole run changed / partly / nothing*. Also try the gradient check and query status. | Whether per-pixel realtime works on H705E/H805A |
| 2 Count | Guided bisection: each test sends n copies of a colour; answer *lit* or *went dark*. ~8 answers. | Bulb count, readable from anywhere along the run, plus what oversize frames do |
| 3 Walk & map | One lit bulb; -10/-1/+1/+10/jump. Check it's a single bulb, then walk the house and **Mark** landmarks (corners, peaks, end). | 1-bulb-per-colour confirmation, index 0 location, roofline map |
| 4 FPS | Chase at 5/10/15/20/30 fps; rate each *smooth / stutter / freezes*. The page shows the actual send rate and the worst gap. | Max stable fps |
| 5 Timeout | Send one frame, then silence; tap *It reverted now* when the lights go back. Try keepalive. | Whether a keepalive is needed, and how often |
| 6 White | Compare RGB white, warm RGB, official colorwc 2700 K, and a speculative RGBW frame. | Whether the W diode is reachable in realtime |
| Report | Free-text notes, then **Copy** the JSON report (paste it into a model report or bug report). | Everything above, for a bug report or model report |

The count test relies on behaviour seen on an H706B (frames with more colours than bulbs
are rejected and the run goes dark). If your boxes do something else, tap *Stayed old
colour* or *Something else*. That gets recorded, and you then find the count with the
walker instead (step until the bulb falls off the end: last lit index = count - 1).

If razer does nothing, try the **Finger Sketch (ptReal)** fallback at the bottom of the
Razer tab and note what happens.

## For changes to the code

```
python3 tools/fake_govee.py --counts 96,108        # simulated boxes on 127.0.0.2/.3
python3 -m goveelights                             # then "Add by IP" 127.0.0.2
python3 tools/preview.py candy-cane --layout layouts/examples/gable-house.json
python3 -m unittest discover -s tests
```

Effects are in `goveelights/effects.py` and `goveelights/effects_ext/`, built-in looks in
`presets/*.json` (yours go in `user_presets/` in the state folder), the Govee packets in
`protocol.py`, the render loop in `engine.py`, and the web page in `web/app.html`.
Third-party parts: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Security notes:
[SECURITY.md](SECURITY.md).
