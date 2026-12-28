# Matching and workflow

## Match a scene

1. Choose the **hero**: usually the widest or most-used angle with a clear face. Finish its primary grade.
2. Grab a still. Wipe or split-screen each shot against it.
3. Match in order: overall brightness, black level, contrast, balance, saturation, then skin.
4. Compare the **same object** in both shots: the same wall, shirt or face. Averages across different framings mislead, because a close-up with more skin should have a warmer average.
5. Watch the cut play, twice. Matching is judged in motion. If nothing jumps, stop.

`match.py` works out the levels and balance as a CDL. Give it `--box` around a shared object when framings differ. Resolve's own Shot Match does something similar. Both are a first pass.

When a reverse angle faces a window, it shouldn't match exactly. It should look like the same room.

## Match cameras

- Convert each to DWG/Intermediate with its **own** correct input transform. That does most of it.
- Match exposure and balance on a grey card or shared object, then contrast, then hue by hue with ColorSlice or Hue vs Hue. Reds and greens differ most between brands.
- Match the better camera **down** to the weaker one if the weaker one can't keep up. Its clipped highlights set the limit.
- Match sharpness and noise too. A clean camera next to a noisy one gives the cut away. A shared grain layer hides it.
- A chart in the first take makes this quick. Resolve's Color Match reads common charts, and gets the balance close but still needs an eye.

## Run a project

**Before grading**
- Picture is locked. Colour on a moving edit gets paid for twice.
- Get the camera originals, an XML/AAF/EDL, and a reference movie from the edit. Conform, then check every cut against the reference.
- Look at speed changes, resizes, stabilisation and VFX shots. They break most often.
- Agree on references, deliverables and who approves.
- Room dim, neutral wall, screen warmed up and calibrated. On an uncalibrated laptop, trust scopes more than eyes and say that it's a limit.

**Grading**
1. Set colour management and save a node template.
2. Grade three to five key shots from across the film. Get the look approved on those before doing the rest.
3. Base pass: exposure, balance and contrast on every shot. Keep moving.
4. Match pass, scene by scene.
5. Look and secondaries.
6. Watch it all without stopping, taking notes. Fix, then watch again on the target device.

**Editing choices that help the grade**: keep the lighting direction consistent across a cut where possible, put mismatched takes either side of a cutaway, and don't bake looks into the offline. Take temporary LUTs off before handover.

**Versions**: use local versions for alternatives (A warm, B cool). Never delete the version the client liked.

## Notes from clients

Turn feelings into moves, and confirm with a before/after:

| They say | Try |
|---|---|
| "More cinematic" | Lower background, softer highlights, more contrast in the midtones, a tighter palette |
| "It's too dark" | Lift the face first. Check their screen and room before changing the grade |
| "Make it pop" | Subject contrast and separation, then a little Color Boost |
| "Too yellow" | Check skin and whites; usually highlights, not the whole frame |
| "Like that film" | Ask which scene, then take that frame apart (see looks.md) |
| "Something's off" | Usually skin, or one shot that doesn't match its neighbours |

Offer two clear choices, not six.
