"""Sharing a look with everyone who has the app.

The Share button sends the look to a mailbox (MAILBOX, deploy/cloudflare-mailbox.js), which files it as a GitHub
issue; without one, or if it is down, it opens GitHub with the issue filled in (issue_url). When the repo's owner puts the
"approved" label on it, .github/workflows/community-look.yml runs this file, which checks the look again and adds
it to presets/. The next update brings it to everyone, tagged "Community".

What is written in an issue comes from anyone, so clean() keeps only what a look can have."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlencode

from . import modulation
from .controller import slug
from .effects import EFFECTS
from .fx import FX
from .house import ZONES
from .layout import ROLES, role_of
from .live import UA, fetch_json
from .palettes import BUILTIN, TEAM, TEAM_TOKENS
from .scene import LIFE_KEYS, Scene

REPO = "jkktech/govee-light-builder"
MAILBOX = os.environ.get("GOVEE_MAILBOX", "https://lights.jkktechinc.com/")      # docs/MAILBOX.md; "": people share through GitHub
TAG = "Community"
MAX_JSON = 20000
_NAME = ("Abacus Acorn Airplane Almond Alpaca Amber Anchor Antler Apple Apricot Apron Aquarium Armadillo Arrow Artichoke "
         "Aspen Atlas Aurora Avocado Backpack Badger Bagel Bakery Balloon Bamboo Banjo Barn Barrel Basil Basket Bathtub "
         "Beacon Bear Bee Bell Bench Bicycle Birch Bison Blanket Blizzard Blossom Blueberry Boat Bobcat Bonfire Book "
         "Bookshelf Boot Bottle Boulder Bowtie Brick Bridge Broccoli Brook Broom Bucket Buffalo Burrito Butterfly Button "
         "Cabin Cactus Calendar Camel Camera Camper Canary Candle Canoe Canyon Caramel Caravan Cardinal Caribou Carousel "
         "Carrot Castle Cedar Cello Chair Cheetah Chestnut Chimney Chipmunk Cinnamon Clarinet Clipboard Clock Cloud Clover "
         "Cobbler Coconut Coffee Comet Compass Cookie Copper Coral Corn Cottage Cottonwood Coyote Crane Crayon Creek Cricket "
         "Crystal Curtain Cushion Cypress Daisy Dandelion Desert Dogwood Dolphin Doorbell Dragon Dragonfly Drum Duckling Dune "
         "Eagle Easel Elephant Elk Elm Ember Emerald Engine Envelope Evergreen Falcon Feather Fence Fern Ferry Finch Firefly "
         "Fireplace Flamingo Flannel Flashlight Flute Forest Fountain Fox Garden Garlic Gazebo Gecko Ginger Giraffe Glacier "
         "Gondola Goose Granite Grape Grasshopper Guitar Hammock Hamster Harbor Harp Harvest Hazel Hedgehog Helicopter Helmet "
         "Heron Hickory Honey Horizon Hummingbird Iceberg Igloo Iguana Island Ivy Jaguar Jasmine Jellyfish Jigsaw Jukebox "
         "Juniper Kangaroo Kayak Kettle Kite Koala Ladder Ladybug Lagoon Lake Lamp Lantern Lavender Leaf Lemon Lemonade "
         "Leopard Library Lighthouse Lilac Lily Llama Lynx Magnet Magnolia Mailbox Mango Maple Marble Marigold Marmot "
         "Marshmallow Meadow Meteor Mirror Mitten Moon Moose Mosaic Moss Mountain Mustard Napkin Narwhal Nebula Notebook "
         "Oasis Oatmeal Ocean Octopus Olive Onion Orchard Orchid Origami Ostrich Otter Oven Owl Paddle Pagoda Paintbrush Palm "
         "Pancake Panda Panther Papaya Paper Parade Parrot Pasta Peanut Pebble Pelican Pencil Penguin Pepper Petunia Piano "
         "Pigeon Pillow Pine Pineapple Pinecone Pinwheel Pizza Planet Platypus Pond Popcorn Poppy Porch Potato Prairie "
         "Pretzel Puffin Pumpkin Puzzle Quail Quartz Quilt Rabbit Raccoon Radio Raft Railroad Rainbow Raven Reindeer Ribbon "
         "River Robin Robot Rocket Rooftop Rooster Rosemary Ruby Sage Sailboat Salamander Sandcastle Sandwich Sapphire "
         "Satellite Scarf Scooter Seagull Seahorse Seashell Shovel Skateboard Skylark Sled Snowball Snowflake Snowman Sofa "
         "Sparkler Sparrow Spinach Spoon Spruce Squirrel Stapler Star Starfish Stream Submarine Suitcase Sunflower Sunrise "
         "Sunset Swan Sweater Table Taco Tambourine Tangerine Teacup Teapot Telescope Thimble Thistle Thunder Tiger Toaster "
         "Tomato Topaz Tortoise Toucan Tractor Train Treehouse Tricycle Trumpet Tuba Tugboat Tulip Tundra Turtle Umbrella "
         "Unicorn Valley Vanilla Velvet Village Violin Volcano Waffle Wagon Walrus Waterfall Watermelon Wheelbarrow Whistle "
         "Willow Windmill Window Wizard Wolf Wombat Wren Yak Yarn Yogurt Zebra Zeppelin Zucchini").split()
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_BLOCK = re.compile(r"```json\s*(\{.*?\})\s*```", re.S)
_PARTS = {z.lower() for z in ZONES.values()} | set(ROLES) | {"all"}      # names every house has


def _words(s, most: int) -> str:
    """Plain words: letters, digits and simple punctuation."""
    s = "".join(c for c in str(s) if unicodedata.category(c)[0] in "LN" or c in " -'&+,.!():")
    return re.sub(r"\s+", " ", s).strip()[:most].strip()


def _name(s) -> str:
    """s when it is one of our names (BearPillow), else "": nobody types these, so nothing rude or a link gets in."""
    m = re.fullmatch(r"([A-Z][a-z]+)([A-Z][a-z]+)", str(s or ""))
    return m[0] if m and m[1] in _NAME and m[2] in _NAME else ""


def nickname(cfg) -> str:
    """This install's name on the looks it shares, picked from this computer's hardware (network) id, so installing
    again gives the same one. Kept in the settings: a new network card doesn't change it. Many ids share
    each name, so the id can't be worked out from it."""
    if not _name(cfg.data.get("share_name")):
        n = int(hashlib.sha256(f"house-lights {uuid.getnode()}".encode()).hexdigest(), 16)
        first = _NAME[n % len(_NAME)]
        rest = [w for w in _NAME if w != first]
        cfg.data["share_name"] = first + rest[n // len(_NAME) % len(rest)]
        cfg.save()
    return cfg.data["share_name"]


def _part(name) -> bool:
    return isinstance(name, str) and (name.strip().lower() in _PARTS or role_of(name) is not None)


def _color(v) -> bool:
    return isinstance(v, str) and (bool(_HEX.match(v)) or v in TEAM_TOKENS)


def _params(fx, params) -> dict:
    out = {}
    for p in fx.params:
        v = (params or {}).get(p.name)
        num = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
        if (p.kind in ("number", "int") and num or p.kind == "bool" and isinstance(v, bool)
                or p.kind == "choice" and v in (p.options or []) or p.kind == "color" and _color(v)
                or p.kind == "colors" and isinstance(v, list) and 0 < len(v) <= 16 and all(map(_color, v))
                or p.kind == "text" and isinstance(v, str) and re.fullmatch(r"\d\d:\d\d", v)):       # a time; nothing you typed
            out[p.name] = v
        elif p.kind == "route" and isinstance(v, list):
            out[p.name] = [x for x in v if _part(x)][:24]
    out.pop("unsafe_ok", None)                       # nobody gets a fast strobe they didn't switch on
    return out


def _mod(mod) -> dict:
    keep = {"source", "shape", *modulation.NUMBERS, *modulation.FLAGS}
    return {k: {a: b for a, b in v.items() if a in keep} for k, v in (mod or {}).items() if isinstance(v, dict)}


def clean(d: dict, palettes: dict | None = None) -> tuple[dict, list[str]]:
    """(the look as it is shared, what was changed, in plain words). ValueError when it can't be shared."""
    Scene.from_dict(d, palettes)                     # not a look at all: says why
    notes, layers = [], []
    for L in d.get("layers") or []:
        fx = EFFECTS[L["effect"]]
        if any(p.kind == "pixels" for p in fx.params):
            raise ValueError("bulbs you painted one by one only fit your own house, so this look can't be shared")
        params, pal = _params(fx, L.get("params")), L.get("palette") or ""
        if pal and pal != TEAM and (pal not in BUILTIN or pal in (palettes or {})):      # your own: its colours go along instead
            from .scene import apply_palette
            cols = [c for c in (palettes or {}).get(pal) or [] if _color(c)][:16]
            if cols:
                apply_palette(fx, params, cols)
            pal = ""
        tg = L.get("target") or "all"
        names = tg if isinstance(tg, list) else [tg]
        known = [n for n in names if _part(n)]
        if len(known) < len(names):
            notes.append("A part of the house that only you have was left out, so an effect may play on more of the house.")
        out = {"effect": L["effect"], "params": params, "blend": L.get("blend") or "normal", "opacity": L.get("opacity", 1.0),
               "target": known if len(known) > 1 else known[0] if known else "all", "enabled": bool(L.get("enabled", True))}
        if _mod(L.get("mod")):
            out["mod"] = _mod(L["mod"])
        if L.get("fx"):
            out["fx"] = [{"type": u["type"], "params": _params(FX[u["type"]], u.get("params")), "mod": _mod(u.get("mod")),
                          "enabled": bool(u.get("enabled", True))} for u in L["fx"][:12]]
        if pal:
            out["palette"] = pal
        if isinstance(L.get("life"), dict):
            out["life"] = {k: v for k, v in L["life"].items() if k in LIFE_KEYS}
        layers.append(out)
    if not layers:
        raise ValueError("this look has no effects in it yet")
    tags = dict.fromkeys(t for t in (_words(t, 20) for t in d.get("tags") or []) if t and t.lower() not in ("community", "featured", "mine"))
    out = {"name": _words(d.get("name") or "", 50) or "Shared look", "brightness": d.get("brightness", 1.0), "layers": layers,
           "tags": [*list(tags)[:5], TAG]}
    if d.get("length_s") is not None:
        out["length_s"] = d["length_s"]
    Scene.from_dict(out)
    if len(json.dumps(out)) > MAX_JSON:
        raise ValueError("this look is too big to share")
    return out, list(dict.fromkeys(notes))


def body(look: dict, by: str) -> str:
    """The issue's text: what it is in words, then the look itself."""
    what = ", ".join(EFFECTS[L["effect"]].label for L in look["layers"])
    return (f"A look shared from the app.\n\n**Name:** {look['name']}\n**From:** {by}\n**Tags:** {', '.join(look['tags'])}\n**Effects:** {what}\n\n"
            f"```json\n{json.dumps(look, separators=(',', ':'), ensure_ascii=False)}\n```\n")


def issue_url(look: dict, by: str) -> str:
    return f"https://github.com/{REPO}/issues/new?" + urlencode({"title": f"Shared look: {look['name']}", "body": body(look, by)})


def send(look: dict, by: str) -> None:
    """Drop a look in the mailbox. ValueError, in plain words, when it isn't taken."""
    req = urllib.request.Request(MAILBOX, json.dumps({"look": look, "by": by}).encode(),
                                 {**UA, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            ok = json.load(r).get("ok")
    except urllib.error.HTTPError as e:
        try:
            why = str(json.load(e)["error"])[:200]
        except (ValueError, KeyError, TypeError):
            why = f"the mailbox answered {e.code}"
        raise ValueError(why) from e
    except (OSError, ValueError, AttributeError) as e:
        raise ValueError("couldn't reach the mailbox: send it through GitHub instead") from e
    if not ok:
        raise ValueError("the mailbox didn't take it: send it through GitHub instead")


def look_in(text: str) -> dict:
    """The look in an issue's text, checked."""
    m = _BLOCK.search(text or "")
    if not m or len(m.group(1)) > MAX_JSON:
        raise ValueError("there is no look in this issue")
    return clean(json.loads(m.group(1)))[0]


def sender(text) -> str:
    """The app's name for who shared the look in an issue, "" when there is none (or somebody typed their own)."""
    m = re.search(r"\*\*From:\*\* (\S+)", str(text or ""))
    return _name(m[1]) if m else ""


def add(text: str, folder: Path) -> Path:
    """Add the look in an issue's text to the ready-made ones."""
    look = look_in(text)
    if sender(text):
        look["by"] = sender(text)
    base = f"community-{slug(look['name'])}"[:56].rstrip("-")
    path, k = folder / f"{base}.json", 2
    while path.exists():
        path, k = folder / f"{base}-{k}.json", k + 1
    path.write_text(json.dumps(look, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def waiting() -> list[dict]:
    """The looks people sent that nobody has approved or turned down yet, newest first: to see before approving."""
    out = []
    for i in fetch_json(f"https://api.github.com/repos/{REPO}/issues?state=open&per_page=50"):
        if "pull_request" in i or not str(i.get("title")).startswith("Shared look:"):
            continue
        row = {"url": f"https://github.com/{REPO}/issues/{int(i['number'])}", "by": sender(i.get("body")),
               "date": str(i.get("created_at") or ""), "approved": any(q.get("name") == "approved" for q in i.get("labels") or [])}
        try:
            look = look_in(i.get("body"))
            row.update(scene=look, name=look["name"], tags=look["tags"], effects=[EFFECTS[L["effect"]].label for L in look["layers"]],
                       strobe=any("strobe" in L["effect"] for L in look["layers"]))
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            row.update(scene=None, name=_words(str(i["title"])[12:], 50), error=str(e))
        out.append(row)
    return out


if __name__ == "__main__":                            # the GitHub workflow: the event's file
    event = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(add(event["issue"]["body"], Path(__file__).resolve().parent.parent / "presets").name)
