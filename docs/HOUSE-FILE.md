# Making the 3D picture of your house

The House page shows your own house in 3D. That picture is one file, and an AI can make it from photos.
You only do this once.

1. **Take photos in daylight**: the front, straight on; the front from the left and from the right; each side
   that has lights; and one from as high up as you can, or a satellite picture. Get the whole roof in.
2. **Give the photos and the prompt below to an AI** that can read pictures and make files, such as Claude.
   Blur your house number first if you don't want to share it.
3. **Check it.** Ask the AI to show you a picture of the result, and tell it what is wrong ("the garage peak is
   lower than the front door peak").
4. **Load it**: in the app open **House**, then **Load your 3D house**, and pick the file. You can do this from
   your phone. There is nothing to copy to the SD card: the app keeps the file with your settings, and updates
   never touch it. (By hand: save it as `house_model.json` in the folder that holds `govee_config.json`,
   `/var/lib/govee-lights` on a Raspberry Pi, and restart the app.)
5. **Fix the eave lines** if they are a little off: House, then **Add, split or remove eave lines**. Then draw your lights.

The file stays on your own Pi. It holds pictures of your house, so don't post it.

## The prompt

> Make a 3D model of my house from these photos, as one JSON file for my roof lights app. Work out the shape
> from the photos first (widths, roof slopes, how far each part comes forward), then write a script that builds
> the file, draw the result from the front, left, right and above, compare it with the photos, and fix it.
>
> Units: 1 unit is 15 inches. x goes right as seen from the street, y goes up with the ground at 0, z goes away
> from the street. Put the middle of the front near x = 0, z = 0.
>
> The JSON object has these keys:
>
> - `faces`: a list of flat pieces `{"p": [[x,y,z], ...], "c": name}` with 3 to 50 corners each, in order round
>   the edge, at most 5000 pieces. `c` is one of `wall`, `stone`, `roof`, `trim` (fascia boards, gutters, window
>   frames), `soffit` (the underside of the overhang), `course` (brick bands and sills), `shutter`, `lip` (the
>   dark edge of the shingles), or `photo`. A `photo` piece also has `"uv": [[u,v], ...]`, one per corner: its
>   place on `photo`, from 0 to 1, with v = 0 at the top. Use `lit` in the same way for windows that glow at night.
> - `photo`: a JPEG or PNG data URI of the front of the house, straightened, for doors, windows and brickwork.
> - `tiles`: `{"wall": data URI, "stone": ..., "roof": ..., "soffit": ...}`, square pictures that repeat without a
>   seam, each covering 8 units (10 feet).
> - `edges`: every straight run of eave or gable edge where a light could hang, all the way round the house,
>   `[[x,y,z], [x,y,z]]`. Runs that meet share exactly the same corner. Put each line along the front bottom edge
>   of the fascia or gutter, 0.1 unit outside it, never behind it or inside the roof.
> - `lines`: where the lights most likely run, each a list of points along `edges`.
> - `peaks`: `[{"name": "Garage", "at": [x,y,z]}, ...]`, the top of each gable, with plain names.
>
> Model only the house and its roof: no ground, garden, drive or street. Roofs that cross must be cut where they
> meet, so no piece pokes through another. Give the roof its real overhang, with a fascia board and a soffit.
> Keep the whole file under 8 MB, and leave out the house number and anything else that says where the house is.

## A tiny example

```json
{"faces": [{"p": [[-8,0,0],[8,0,0],[8,7,0],[-8,7,0]], "c": "wall"},
           {"p": [[-9,7,-1],[9,7,-1],[9,12,8],[-9,12,8]], "c": "roof"}],
 "photo": null, "tiles": {},
 "edges": [[[-9.1,6.9,-1.1],[9.1,6.9,-1.1]]],
 "lines": [[[-9.1,6.9,-1.1],[9.1,6.9,-1.1]]],
 "peaks": [{"name": "Front", "at": [0,12,8]}]}
```
