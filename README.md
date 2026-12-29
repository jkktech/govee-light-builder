# Govee Light Builder

An app for controlling Govee permanent outdoor lights from your own computer. You draw your house in 3D and put each
light where it hangs, and the effects follow your actual peaks and eaves. It runs on a small computer at home and talks
to the lights over your own network, so the eave lights don't need a Govee account or Govee's cloud.

![The house turning while a rainbow runs along the eaves and peaks](docs/img/hero.gif)

[See it](#see-it) · [What's new](CHANGELOG.md) · [Install on Proxmox](#install-and-update-proxmox) · [Install on a Raspberry Pi](#install-and-update-raspberry-pi) · [First run](#first-run-setup) · [Troubleshooting](#troubleshooting)

## See it

These were all recorded in the app, on a rendered house.

### Trying a look first

Whatever you pick plays in the picture first, with a PREVIEW badge on it. The real lights keep doing what they were
doing until you tap **Push to LIVE**. **Clear** throws the preview away.

![Tapping two looks, each playing in the picture, then Push to LIVE](docs/img/switch-looks.gif)

### Effects on the roofline

The picture at the top of the app shows what every light is doing right now, and you can drag it to turn the house.
Fireworks go off across the gables and candy stripes travel along the eaves. There is also rain that runs down from the
peaks.

| Candy cane | Fireworks |
|---|---|
| ![Red and white stripes moving along the roofline](docs/img/effect-candy.gif) | ![Fireworks bursting across the roofline](docs/img/effect-fireworks.gif) |

### Placing the lights

Tap the roof edge where the lights start, then where they end, and the app fills in the ones between. After that you
fix single lights by dragging, adding or deleting them until the picture matches the house. If you had to take a few
out, **Space this eave evenly** closes the gaps. You can also mark the control box and any power injectors, and add
porch bulbs.

![Tapping a light, then spacing every light on that eave evenly](docs/img/space-evenly.gif)

### Picking a look, or making one

The ready-made looks preview on your own house. In Create you stack effects and choose which part of the house each one
plays on. Colours, speed and timing change while you watch.

| Browse | Create |
|---|---|
| ![The Play page: what's on, and the ready-made looks](docs/img/looks.png) | ![The effect editor, choosing where an effect plays](docs/img/create.png) |

You can also colour the bulbs by hand, then see them on the house:

![Painting the bulbs by hand, then the house lit in those colours](docs/img/paint.gif)

### The schedule

The lights can come on at sunset and go off at a time you set. The calendar holds holiday looks, countdowns and shows.
If you turn it on, the lights also react to real snow and rain, or to your team scoring.

![The schedule and its calendar](docs/img/schedule.png)

### Sharing a look

Press **Share this look** in Create, then **Send it**. You don't need an account. An approved look reaches everyone with
their next update. It is tagged Community and has your app's made-up name under it, something like *BearPillow*. The app
sends the look and nothing about your house. [Sharing looks](#sharing-looks) has the details.

## About

This started from [breathecounseling/GoveeLightsController](https://github.com/breathecounseling/GoveeLightsController)
(MIT, see [LICENSE](LICENSE)), cut down to the eave lights. The hologram fans, WLED, FM radio, the visitor page and
music sync are gone, and so are the words, numbers and pictures on the roof peak. The untouched original is commit
`71b4019`.

Per-bulb effects use undocumented LAN commands, so a Govee firmware update could change or block them. **Stop** switches
the lights off. *Release to Govee app* in the power menu hands them back to Govee.

## Install and update (Proxmox)

Run [`deploy/proxmox-lxc.sh`](deploy/proxmox-lxc.sh) on the Proxmox host as root. Its options are listed at the top of
the file.

* To update by hand: `pct exec <CTID> -- govee-lights-update`
* To read the logs: `pct exec <CTID> -- journalctl -u govee-lights -f`

## Install and update (Raspberry Pi)

Copy [`deploy/raspberry-pi.sh`](deploy/raspberry-pi.sh) to the Pi and run `sudo bash raspberry-pi.sh`. Its options are at
the top. To update by hand, run `sudo govee-lights-update`.

## Updates

Both installs update themselves overnight, between 3:30 and 4:30 am. More → Updates has a button to check right away and
a switch to turn the nightly ones off. If a new version doesn't start, the old one is put back and the bad one is skipped
until something newer comes out. The app has no rights over the system: its button leaves a note, and systemd does
the update.

Settings, the house map and saved looks live in `/var/lib/govee-lights` on the Pi or in the container, and updates never
touch them. The app only needs Python 3.10 or newer.

Before the first run, turn on LAN Control for each light box in the Govee app (device → settings), and keep the
container on the same network and subnet as the lights. The app uses UDP 4002 for the lights' replies and TCP 8080 for
the web page.

## First-run setup

The first time you open the app it asks for three things:

1. Your light boxes. *Search* finds the ones that have LAN Control on, or you can add one by IP address. Name each box
   (*Roof*, *Gable*, *Porch*), enter its number of bulbs, and put the boxes in the order they run along the house. Count
   the bulbs yourself, because the number in the Govee app can be wrong. *Blink* makes a box flash so you can tell them
   apart. Each box is a straight line at this point; the real shape comes later.
2. Where the house is. Use your phone's location (this needs an `https://` or `localhost` page, and the position is
   rounded to about 1 km), pick a nearby city, or type the latitude and longitude. It stays on your computer and is only
   used for sunset times and the sky colours. Tick the box if you want the lights on at sunset and off at 11 pm.
3. A team to follow, if you want one. It is used for game-day celebrations and the holiday calendar's game-day look.

You can run this again from More → App. Your settings are in one file, `govee_config.json`, in the state folder above.

## My house (3D)

You can do this before a light box is connected. Every look then plays on the lights you placed, and you can make looks,
playlists and a schedule. Only the real lights have to wait, so *Push to LIVE* says *Connect a light box* instead. When you
set the box up, your lights move to it and nothing has to be redone.

Open House in the menu and press **Draw a line of lights**. Tap the roof edge where the first light is, then where they
end. The page puts a light every 20 inches along the edge, over peaks and round corners.

If the roof edges in the house file are off, press **Mark the eaves with dots**. Tap each corner and peak in order, and a
straight line joins them. Press **Start a new line** when the lights go on to another roof.

Then fix single lights. Tap one to delete it or to add another before or after it, or drag it to where it really hangs.
Only that light moves, and **Undo** takes back any change. Two lights beside a point count as a peak, and one at a turn
counts as a corner. If the app guessed wrong, change it with the buttons under the light. **Shine it on the real house**
lights that bulb white.

**Space this eave evenly** shows up when you tap a light. It gives every light on that straight stretch the same gap.
The first and last don't move, so put those in place first.

**Show these colours on my real lights** makes the house match the picture: red at each peak, green at each corner and
cyan at the control box. Go outside and look for the light that's in the wrong spot.

**Save to my lights** makes every effect follow that shape. It also adds *Peak lights*, *Corners*, *Gable slopes*,
*Flat eaves* and *Sides* to the parts a look can play on. To undo a save, go to More → Place the lights → *Map the bulbs
with your camera* → *Undo last*.

**Add, split or remove eave lines** shows every eave as a line, whether or not it has lights. You can drag a corner or a
whole line, and add or delete lines. Any lights on a line move with it.

**Add a porch light** puts single Govee bulbs (an H6008 in a lantern, say) on the picture and into every look. It asks
every device on your Wi-Fi first. A bulb answers if LAN Control is on for it, which you set in the Govee Home app under
the bulb's gear. It is then driven directly like the eave lights, with no Govee account. Some older bulbs don't have that
switch. For those the last resort is Govee's cloud with your Govee API key, which only allows a few colour changes a
minute. Porch lights have their own colour in *Colour each part*.

The house itself is one file made from photos, and you load it with *Load your 3D house*. An AI can make it from your
photos; [docs/HOUSE-FILE.md](docs/HOUSE-FILE.md) has the prompt and the steps. The file stays in your state folder, not
in this repo. The page shows the part of the house that has lights on it and fades out the rest.

## Mapping your house

Effects use each bulb's position, which is how ripples, sweeps, fire and snow follow the roofline. After setup each box
is still a straight line. Besides drawing it in My house, there are two ways to get the real shape, both under More →
Place the lights.

*Map the bulbs with your camera*: the lights blink a code while you film them from the street for about 30 seconds, and
the phone works out where every bulb is. Nothing is uploaded. Undo puts the previous shape back.

*Map from the street (no camera)* is for a house with a tree in the way. You light one bulb, step it along, and tap which
corner it's on. A few tape measurements or taps on a daytime photo settle the gables. It shows how sure it is of each
part before you use it, and keeps whatever the camera already mapped. See [docs/MAPPING.md](docs/MAPPING.md).

Zones are named parts of the house, for example *Porch* = bulbs 0-40 of *Roof*. An effect can play on a run or a zone. A
layout file can set zones, hidden bulbs and shapes in one go. See
[`layouts/examples/gable-house.json`](layouts/examples/gable-house.json) for the format, and import your own with
`python -m goveelights layout import <file>`. Don't import the example itself, since it describes one particular gable
house.

A layout made for other boxes is mapped onto yours by run name, then by order. It never adds boxes that weren't found on
your network. A box whose bulb count differs from the file keeps its own shape and hidden bulbs. Zones are skipped if
they are for runs you don't have, or are named like one of your runs.

To preview a look on a layout file without lights:
`python3 tools/preview.py sleigh-grand-tour --layout layouts/examples/gable-house.json`.

## Match the runs (colour and brightness balance)

Runs of different ages or batches can show the same "warm white" or "red" a little differently, and a long run can be
dimmer at its far end. To even them out, open More → Match the runs:

1. Tap a colour (warm white, cool white, red, green, blue or gold). Every run shows it at once, over whatever is playing.
   If the lights were off, they switch on for the test.
2. Look from the street. If a run looks off, tap **A bit warmer**, **cooler**, **brighter** or **dimmer**, and it changes
   straight away. A run can't go brighter than its bulbs, so "a bit brighter" on one that is already at full makes
   the other runs a little dimmer instead. The app tells you when that happens, and never takes the others below 60% this
   way.
3. **Fine-tune** has sliders for brightness, red, green, blue and mid-tones. It also has **Far end**: if the far end of a
   run looks dimmer than the start, slide it up a little and the start dims gently to match.
4. **Stop the test** brings back what was playing, or switches the lights off again if they were off. The test also ends
   by itself after 3 minutes without the app open, when you leave the More tab, or when a show or celebration starts. It
   won't start while a show is playing.

**Make it look its best**, the big button at the top of the card, walks you through the same test from the street in five
steps. Each step puts a test colour on every run and gives each run the two buttons that step needs:

1. *Colours right?* (gold). If a run looks pink or pale, use **Colours look wrong?** below.
2. *Same brightness* (warm white). Runs whose bulbs face the street usually look brighter than ones that point down or
   away. Bring the brightest run down instead of the others up.
3. *Same white* (cool white). Tap **A bit warmer** or **cooler** until the whites match.
4. *Soft colours* (a half-bright white). **Looks washed out** and **Looks too dark** set that run's mid-tones, which is
   its own gamma on top of the global one.
5. *Dim end* (a slow fade to off and back). **Flickers when dim** raises that run's dim floor. Below the floor a bulb is
   either off or at the floor and holds steady, so you don't see the alternating levels of "Smooth dim fades" that some
   boxes show as flicker at the very bottom. Each tap also trims the faintest glow (below half the floor goes off), so stop
   as soon as the fade is steady. The floor goes up to 16 of 255.

The settings are kept per run in the config, as `"calibration": {"brightness", "gain": [r, g, b], "gamma", "fade",
"floor"}` under the box (`floor` only when set). They apply to every look and show at the very last step before a frame
is sent, after the global brightness and late-night dimming. A run you never touched sends exactly what it did before.
**Reset all runs** puts everything back. An older `"trim"` setting is read as the gain.

### Colours look wrong? (colour order)

If reds and oranges look pink and blue looks green or cyan (imagine a Broncos game in pink and cyan instead of orange and
blue), the box is most likely reading red, green and blue in a different order than the app sends them. That is wiring,
so it is fixed per run: More → Match the runs → **Colours look wrong?** There is a link to it on the Bulb check card
too.

1. Every run shows one plain test colour. Go outside, look at each run, and tap **Red**, **Green**, **Blue** or
   **Other / off** for what you see on the house, not on the phone.
2. Tap **Next: the second colour** and do the same. Two answers are enough for the app to know the order, since the third
   colour follows. **Check with a third colour first** is optional. If a run's answers don't add up, the app leaves that
   run alone and says so.
3. **Fix it and show me** saves it and shows orange and blue stripes on every run. Switch between **Before** and
   **After** to see the difference from the street. **Undo** puts the old orders back, and **Done** gives the house back
   to what was playing.

While this test has the lights, the show carries on underneath, as it does in the Bulb check. It comes back when you tap
either Done, leave the app, switch the lights off, stop, pick something, or go 4 minutes without a tap. The test won't
start while a show is playing. Lights that were off, or on only for a celebration, switch on for the test and off again
after it.

Only one test runs at a time. This one won't start during a Bulb check, and the Bulb check and Match the runs' colours
wait until it is done. Starting it ends a Match test.

If you had already nudged a run in Match the runs ("A bit warmer" and so on) and its order then changes, the result says
so. Those nudges were set while the colours were mixed up and now act on the other colour, so check that run again in
Match the runs, or reset it there.

If you already know your wiring, open **Colour order of each run** in the same card and pick it. R-G-B is normal, R-B-G
has green and blue swapped, G-R-B red and green, and B-G-R red and blue. It is stored per box as `"color_order"` (RGB,
RBG, GRB, GBR, BRG or BGR) and applied at the very last step of everything sent to that box: the show's frames, the Govee
cloud's colours, and the test colours in the Add a light box card and diagnostics. A box without it sends exactly what it
always did. **Reset all runs** doesn't change it, because it is wiring. On an added run, *Take it out* puts it back as it
was before the run was added, and *Change* keeps it.

You can edit palettes too, under More → Palettes or in a look's colours in Create. But if reds are pink everywhere, the
palette is almost never the reason. It is the colour order, or bulbs with a strong blue, and for those "A bit warmer" on
that run helps. Run the test first.

## Presets on your house

The built-in looks were designed on a house with runs and zones called *Peak* (a zigzag up the front gable), *Eaves*,
*Accent*, *Porch*, *Lower roofline*, *Whole front gable* and so on. When a look uses a name your house doesn't have, it
plays on a stand-in, and Create shows you which part that is. The app tries these in order:

1. your own alias for it, from `"target_aliases"` in `govee_config.json`;
2. a run or zone with the same role: *peak* (names with peak, gable, apex, tree, zigzag), *roofline* (roof, eave, gutter,
   front), *porch* (porch, garage, door, entry) or *accent* (accent, window, trim);
3. the whole house, or `"*"` in your aliases.

```json
"target_aliases": {"Peak": "Gable", "porch": "Front door", "Accent": ["Garage", "Shed"], "*": "all"}
```

## Making your own look

Create opens the look that is playing, and **Open a look…** picks another. A look is a stack of effects, where the top one
goes over the ones below; drag them to change the order. Each effect has tabs for what it is, its colours, where it plays, its settings and its timing.

Under Where, tap the drawing or choose from the list: the whole house, or a part such as the peak lights or the garage.
**Make your own part** lets you tap or drag along any bulbs and give them a name, and it then sits in the list with the
others. If you rename one, the looks that use it follow. Your parts belong to the bulbs, so check them if you later add or
delete lights in My house. **Edit this list** shows
every part with a small picture, where you can rename, change or delete any of them, the ready-made ones too, and bring the
ready-made ones back.

Effects that move can run along the lights, left to right or bottom to top, and the opposite way for each.

To send a look across the house at any angle, press **Draw which way the lights go** under Quick changes. Draw a line over
the house, then drag it the way the lights should move. Lights change when the line reaches them, so two peaks side by side
act as one picture and not as separate strings. In a look where nothing travels, a sweep of light goes that way instead.

Quick changes such as *Calmer*, *Livelier* and *More sparkle* change the whole look at once. **See what each one does**
plays each of them next to yours. Below them are sliders for the brightness and the speed of the whole look.

To colour bulbs by hand, tap **Add another effect**, then **Paint bulbs myself**. Pick a colour and tap or drag over the
bulbs. The ones you leave alone show the effect below.

If you save a ready-made look, it becomes your version, and you can put the original back later. **Save as new** keeps
both. The 🗑 on a card deletes a look, and deleted ready-made looks can be put back from the end of the list on Play.

## Sharing looks

In Create, open a look you saved and press **Share this look**. **Send it** works without an account. *Or send it through
GitHub* does the same with your GitHub account.

The look goes out with its title, tags, effects and colours, and the name this install was given. Nothing about your
house, your lights or your network is sent. If the look uses a part that only your house has a name for, that name is left
out.

Your sharing name is two words picked from the computer's network id. You can see it under More → Community looks. Nobody
can change theirs, which keeps rude names out. The same page has **See the looks waiting for approval**, which plays each
one on your own house.

If you own the repo, put the label `approved` on the issue and the look is checked and added by itself. Close the issue
to turn it down. [docs/MAILBOX.md](docs/MAILBOX.md) explains how to set up a mailbox for your own copy.

## Shows, playlists and the schedule

A playlist rotates looks with crossfades. A show is a list of cues with transitions between them (wipe, rise, iris,
flash and others), and a showtime starts one automatically.

The schedule turns the lights on at sunset or a set time, and off at a set time. Rules can go by date, holiday
(`thanksgiving+1`, `easter`...) or weekday, and there is late-night dimming and a morning window. Without a location the
lights come on at the fixed on time.

Late-night dimming fades the lights down at a time you choose, and they stay there until they go off. **How dim** is 5 to
100% of their brightness. **Fade over** is 0 to 120 minutes in single steps, and 0 drops straight there. A value saved
some other way, like 180 minutes, is shown and kept until you move the slider. **Try it now for 10 seconds** shows that
level on the house and then puts everything back, even if you close the page. Tap it again to stop early.

With *Fade out before off*, the last 5 to 60 minutes of the evening dim slowly from full to off.

The holiday calendar adds a ready-made year in one tap, after your own rules. It has Valentine's, St Patrick's, Easter,
July 4th, Halloween, Thanksgiving, Christmas, New Year, January winter scenes, and NFL Sundays in the fall for the team
you follow.

What's on, at the top of Play, shows what is playing, what comes next, and the next two nights. The Schedule page has the
same plan plus a checklist with one-tap fixes.

Weather adds snow, rain, lightning or wind to whatever is playing when it happens outside. It is off until you switch it
on, under Schedule → Shows & extras.

## Game day

This is under Schedule → Shows & extras → Game day. It is off until you switch it on and add a team, or name one in the
first-run setup. While your team plays, the app reads the score from ESPN's public scoreboard. When they score or win,
the lights play a short celebration in the team's colours and then go back to what they were doing. **Delay to match TV**
holds the celebration back so the house doesn't spoil the play. It is 30 seconds unless you change it.

**Check my teams** goes through every team you added without waiting for a game. It checks that ESPN knows the team, shows
its colours and next game, and lets you try each celebration in those colours.

You can also make looks that follow your team. In Create → Colours, use **Team 1** and **Team 2** in place of a colour, or
pick **My team** under Teams for both at once. They take the colours of the team you added. If you added several, it is
whoever is playing now, then whoever plays today, then the first in the list. When a celebration uses the look, it plays
in the colours of the team that scored.

## Remote access

On home Wi-Fi the app needs no login. To use it away from home, set a password under More → Security and put the app
behind Cloudflare Tunnel + Access or Tailscale. [REMOTE.md](REMOTE.md) and [SECURITY.md](SECURITY.md) explain how. Run it
on a small always-on box at home if you can, because a laptop you take with you can't run the show. Never forward a router
port to it.

The page installs like an app: Safari → Share → Add to Home Screen, or Chrome → Install app. The icons come from
`tools/make_icons.py`.

## Troubleshooting

**No boxes found.** Check that LAN Control is on for each box in the Govee app; it can take a minute after you switch it
on. The computer has to be on the same network as the lights, so a guest network won't work, and neither will a different
subnet behind a mesh or second router. Allow UDP 4002 in the firewall. With several network adapters (VPN, Hyper-V,
Docker), start with `--bind-ip <this computer's LAN address>`. You can also add a box by IP address.

**A box is found but nothing lights up.** Open More → Devices → *Open diagnostics* and tap *Check* on the box. "Ignores
commands" means it answers discovery but not control, which has been seen on an H705E with older firmware. Power-cycle the
box and try *Enable realtime* twice, and please report the model and firmware. More → *Add a light box* has a phone
checklist (LAN Control switch, firmware, Wi-Fi, power-cycle) and a one-tap *Is it answering now?* The last resort there is
a slow output through Govee's cloud: [docs/FOURTH_RUN.md](docs/FOURTH_RUN.md).

**A few bulbs are dark, stuck or the wrong colour.** More → *Bulb check* walks a run with a bright marker and a colour
test. It remembers the bulbs you mark dark so chases run past them. Re-hung bulbs can be re-mapped on their own:
[docs/BULB_CHECK.md](docs/BULB_CHECK.md).

**The page never loads.** Check the service (`systemctl status govee-lights` in the container). Some routers keep Wi-Fi
devices from seeing each other (AP or client isolation); turn that off for your home network.

**Sunset times are hours off.** The computer's time zone must be the house's time zone. The checklist on the Schedule page
warns when they don't match.

**Effects stutter.** Lower the frame rate under More → Output (20 fps is a good default) and keep the computer on a wired
or strong Wi-Fi connection. More → *Output health* says which part is struggling. It shows the frame timing of the whole
house: a frame is due every 50 ms at 20 fps, and you can see how even they are and how far apart the boxes get them. Each
box also has a line of its own, like "Peak: smooth" or "Accent: missed 3 of the last 12 status checks. Wi-Fi signal weak
at that corner?" Govee boxes don't report their Wi-Fi signal or lost frames, so the app watches how quickly each box
answers the self-heal loop's status checks, every 20 s while live.

*Copy diagnostics report* on that page gives you a plain-text summary for a message or a bug report (`GET /api/report`).
IPs and MACs are cut to their last part, and it leaves out your location, password, remote address and keys.

**The Govee app shows the lights as busy.** The app holds the lights while it is live. Use *Release to Govee app* in the
power menu, or quit the app, and the Govee app has them again.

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
colour* or *Something else*. The app records that, and you find the count with the walker
instead: step until the bulb falls off the end, and the last lit index is count - 1.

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
Third-party parts are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), and
[SECURITY.md](SECURITY.md) has the security notes.
