# Nodes and tools

## A tree that works on most jobs

Give each node one job and a label. When a client says "less warm", there should be exactly one node to touch.

```
CLIP LEVEL
1 NR      noise reduction, off until render
2 EXP     exposure
3 BAL     white balance
4 CON     contrast and saturation
5 SKIN  ┐
6 WIN   ├ parallel: secondaries that all see the same clean image
7 SKY   ┘
8 TRIM    small per-shot match fixes

GROUP POST-CLIP or TIMELINE
9 LOOK    the scene's look (LUT, Film Look Creator, curves)
10 GRAIN  texture
11 CST OUT  DWG/Intermediate to Rec.709 Gamma 2.4
```

With node-managed colour, add CST IN: in the group pre-clip if every clip in the group is the same camera, or as the first clip node. With RCM, leave out both CST nodes.

Order matters in three places. Noise reduction goes early so later nodes don't amplify noise. Keys come from a balanced image before heavy desaturation, because a key pulled from thin colour is a bad key. The output transform goes last.

**Small job** (vlog, social): EXP+BAL, CON, SKIN, LOOK. Four nodes is fine.

## Node types

- **Serial** (Alt/Option+S): each node works on the previous result. The default.
- **Parallel** (Alt/Option+P): all branches see the same input and mix equally. Use it for several secondaries.
- **Layer** (Alt/Option+L): the lowest input wins where they overlap, and it has blend modes. Use it when skin must sit on top of a strong look.
- **Outside** (Alt/Option+O): the inverse of the previous node's key. Treat the subject in one, everything else in the other.
- **Shared node**: one node used across many clips. Change it once and every clip updates.
- **Compound node**: folds a group of nodes into one.

Turn selected nodes off and on with Ctrl/Cmd+D, and all nodes with Alt/Option+D.

## Levels of a grade

Group Pre-Clip, then Clip, then Group Post-Clip, then Timeline. Conversions and camera fixes go in pre-clip. Matching goes in clip. The scene look goes in post-clip. Film-wide grain, the output transform and a final trim go in timeline.

## Which tool

| Job | Use | Why |
|---|---|---|
| Exposure in stops | HDR wheels, Global | Colour-space aware, behaves like a camera |
| White balance | Offset, HDR Global, or raw Kelvin | Moves the whole range together |
| Overall contrast | Contrast and Pivot | Predictable, pivot holds the midtone |
| Only very bright or dark areas | HDR zones | Adjustable range and falloff |
| Contrast shape | Custom curves | Precise toe and shoulder |
| One colour everywhere | ColorSlice, or Hue vs Hue/Sat | No matte, so no buzzing edges |
| Rich, dense colour | ColorSlice Density and Saturation | Subtractive: colour deepens as it saturates |
| Muted areas only | Color Boost | Affects low saturation first |
| Squeeze a range of hues | Color Warper | Moves hue and saturation together |
| Cap saturation | Sat vs Sat | Tames only the loudest colours |
| Clean highlights or blacks | Lum vs Sat | Removes colour by brightness |
| One object | Qualifier plus window, tracked | The window hides what the key gets wrong |
| A person | Magic Mask (Studio) | Avoids roto |
| Channel damage, odd lights | RGB Mixer | Rebuilds one channel from the others |
| Local contrast | Midtone Detail or Contrast Pop (Studio) | Small amounts, never on faces |

Reach for global tools first, then hue tools, then windows, then keys, then AI masks. Each step down costs more time and breaks more easily.

## Clean qualifiers

Pick with the eyedropper, turn on Highlight to see the matte, widen the ranges until solid, then add softness. Clean Black and Clean White remove specks. A little blur hides edges. Limit it with a window. If it takes more than two minutes, try ColorSlice or a window instead.

## Free against Studio

Studio only, among the tools in this skill: noise reduction, Film Look Creator, Film Grain, Halation, Relight, Depth Map, Face Refinement, Magic Mask, Contrast Pop, Dehaze, False Color, Deflicker, the Gamut Mapping effect, DCTL, and external scripting.

| Studio tool | Free route |
|---|---|
| Film Look Creator | Film Looks LUT with a CST to Cineon, or `lut.py --look film-print` |
| Film Grain | A scanned grain clip above the timeline in Overlay or Soft Light |
| Halation | A layer node: key the highlights, blur, tint red-orange, Screen, low key output |
| Magic Mask | Window plus qualifier, tracked |
| Noise reduction | Lower shadow saturation, hold blacks down, fine grain |

Blackmagic moves features between versions. If a tool isn't where you say, ask which version they run.

## What scripting can do

Resolve's API can set a LUT or CDL on an existing node, make versions, apply a saved .drx still, copy grades, manage groups, and export stills. It **can't** add nodes or move wheels, curves, windows or qualifiers. So give those as steps for the person, or have them build a template tree once and save it as a .drx still to apply everywhere.

A CDL is applied in the node's own space. One computed by `match.py` belongs in a node where the image is DWG/Intermediate: after CST IN, or in an RCM project with that timeline space. Put it anywhere else and the match will be wrong.
