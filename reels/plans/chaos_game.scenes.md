# Randomness draws a fractal (chaos game)

## Overview
- **Topic**: The chaos game: random corner, jump halfway, repeat
- **Hook**: Three dots and a rule a child can follow, shown in the first frame
- **Target Audience**: Anyone; no math needed, no narration
- **Estimated Length**: 29.5 s, 9:16, 60 fps
- **Key Insight**: A random process plus a simple rule produces exact order; change one rule and a different order appears
- **Pattern**: Build up → payoff, then wrong → right (4 corners fail, one extra rule fixes it)

## Narrative Arc
Watch the rule play out slowly, then let it run at speed until a perfect Sierpinski triangle appears.
The same trick on a square only makes noise. One extra rule, "never the same corner twice", and a new fractal appears.

## Scene 1: The rule (0.0–4.2 s, act A, dark field)
Three corners, a moving point, eight slow steps. Each step highlights its corner and plays its note.
Title: "Pick a random corner. / Jump halfway. Repeat."

## Scene 2: Let it run (4.2–15.0 s, act A)
Rate ramps exponentially to about 400k points. Counter in tabular figures. At 12.5 s the title turns to
"Randomness / drew this." with a chord on the turn. Hold 2.5 s on the finished triangle.

## Scene 3: Four corners (15.0–19.6 s, act B, mid field, hard cut)
"Now try / 4 corners." The square fills with uniform noise. At 18.2 s: "Just noise." with a dull thud.

## Scene 4: One more rule (19.6–29.5 s, act C, light field, hard cut)
"One more rule: / never the same corner twice." A few slow steps show the last corner crossed out, then
it ramps to about 600k points and a new fractal forms. End at 27 s: "Same dice. / New rule." with a resolving chord.

## Color Palette
- Act A: field #0C0D12, ink #ECECF0, accent amber #FFB547 (the points)
- Act B: field #343A48, ink #ECECF0, points in ink (no accent: nothing to celebrate)
- Act C: field #F2EEE6, ink #14161C, accent #D6781A (current point and the forbidden-corner mark)
- Lightness steps from dark to mid to light, so every cut is a visible turn

## Implementation
reels/scenes/chaos_game.py renders points as a 2x density histogram that is downsampled (anti-aliased).
No bloom or shake postprocess (raw=True).
