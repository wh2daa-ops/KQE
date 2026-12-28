# Looks

A look is a set of decisions repeated across every shot. Name them before touching a wheel:

1. **Contrast**: soft or hard, and where does the black sit?
2. **Palette**: which two or three hues does the film live in, and which are pushed out?
3. **Skin**: protected and natural, or part of the look?
4. **Split**: what colour are shadows against highlights?
5. **Saturation**: how much, and does colour get darker or brighter as it gets stronger?
6. **Texture**: grain, halation, softness.

Build it on a balanced hero shot, in one or two nodes at group or timeline level. Then test it on a bright, a dark and a face shot. If it needs a different version for each, it's too extreme.

## Recipes

Bases from `lut.py`. The numbers are in `scripts/looks.json`; change them with `--set`.

| Look | For | Finish it in Resolve |
|---|---|---|
| `natural` | Documentary, corporate, interviews | Careful skin, light vignette |
| `film-print` | Drama, short film | 35mm grain, slight halation |
| `teal-orange` | Action, trailers, promos | Keep teal out of blacks and teeth, hold skin near the line |
| `bleach-bypass` | War, thriller, sport | Harder grain, watch blocked shadows |
| `golden-hour` | Weddings, travel, romance | Keep dresses white: Lum vs Sat on highlights |
| `cold-thriller` | Crime, horror | Dark background windows, one warm practical |
| `clean-commercial` | Product, beauty, food | Exact brand colour with ColorSlice, clean whites |
| `faded-indie` | Music video, lifestyle, memory | Grain, soft halation |
| `night` | Day for night | See light.md; needs windows and a sky key |
| `monochrome` | Black and white | RGB Mixer in monochrome to choose which hues go bright |

## Teal and orange without the cliché

It works because skin sits opposite teal, so faces separate from backgrounds. It fails when everything gets tinted.

- Move existing blues and greens **toward** teal with Hue vs Hue or ColorSlice. Don't paint teal over neutrals.
- Put the cool tint in the shadows above black. Keep the lowest blacks and the whites neutral.
- Leave skin alone. If the split tone touches it, add a layer node with a skin key on top.
- Set it at a level you like, then take it back by a third.

## Film emulation

What makes it read as film, in order of effect:

1. **Shoulder and toe.** Highlights ease into white. Blacks have weight and stop slightly above zero.
2. **Dense colour.** Saturated colours get darker, not brighter. ColorSlice Density, or Subtractive Sat in Film Look Creator.
3. **Hue drift.** Greens lean to olive, blues to cyan, and highlights lose colour.
4. **Halation.** Red-orange glow around hard highlights, small radius, barely visible.
5. **Grain.** Strongest in the midtones, size matched to the gauge: 35mm fine, 16mm clear, 8mm coarse. Judge it at delivery resolution, because compression eats fine grain.
6. **Gate weave and dust.** Only for period or flashback. Otherwise it's a costume.

Routes: Film Look Creator (Studio; tick 3D LUT Compatible to export the colour part), the built-in Kodak 2383 or Fujifilm 3513 print LUTs (they want Cineon Log in; see color-management.md), or `lut.py --look film-print`.

None of these is an exact copy of a stock. Say "inspired by" unless it was profiled from real film.

## By project type

- **Short film, drama**: one look per location or story thread, held back enough that performances lead. Let it change when the story does.
- **Music video**: go further. Set one rule per setup and break it on purpose.
- **Promo, trailer**: higher contrast, dense blacks, a palette that reads on a phone. Match shots from different scenes harder than you would in the film.
- **Commercial**: product colour is a legal and brand matter. Match it to a physical sample or brand value, then build the look around it.
- **Wedding**: flattering skin, white dresses with detail, consistent across a day of changing light. Mild looks age better.
- **Documentary**: honest and invisible. Archive can look like archive. Match interviews to each other.
- **Social and YouTube**: bright midtones, clear faces, moderate contrast. Most viewers have a phone in a bright room. Check at phone size.
- **Sport and event**: true team colours, fast and consistent, one base grade per camera.

## Copy a reference

1. Get a clean still, not a compressed screenshot of a screenshot. Import it to the Gallery and wipe against your shot.
2. Run `scopes.py` on it. Note the black level, white level, shadow lean and how strong the colour is.
3. Separate what's graded from what was photographed. Blue walls, amber lamps and smoke are production design. If your shot lacks them, say so.
4. Match in this order: black and white levels, contrast shape, balance, shadow and highlight tint, individual hues, saturation, texture.
5. Stop at the feeling. An exact match on a different scene is usually wrong.

`match.py` fits levels and balance between frames with similar content. It can't pull a look from an unrelated film frame, because it will force your scene to the average colours of theirs.
