# Primary correction

## Read the scopes

- **Waveform**: brightness from left to right across the frame. Use it for exposure and contrast.
- **Parade**: the same for red, green and blue apart. Things that should be neutral line up in all three.
- **Vectorscope**: hue as angle, saturation as distance from the centre. Turn on the skin tone indicator. Skin of any complexion falls near that line in neutral light.
- **Histogram**: a quick check for clipping.

Rough landing points for a normally lit SDR scene, on a 0-100 scale. The scene's mood overrides all of them.

| Element | Level |
|---|---|
| Deep black with texture | 2-6 |
| Deep skin, lit side | 25-45 |
| Medium skin, lit side | 40-60 |
| Light skin, lit side | 55-70 |
| 18% grey | about 40 |
| White shirt or paper | 70-88 |
| Lamps, sun glints | 90-100 |

If everything is squeezed between 10 and 60, suspect unconverted log.

## Exposure

Do it first and photographically. **HDR wheels > Global > Exposure** works like stops. **Offset** in a log space is nearly the same thing. Avoid correcting exposure with Gamma: it lifts the middle, leaves the ends behind, and looks foggy.

Set the subject, not the average. Expose the face, then deal with the window behind it.

## White balance

1. Find something that should be neutral: a grey card, white wall, asphalt, eye whites, a steel sink.
2. Correct with **Offset** or the HDR Global wheel, watching that object in the parade. For raw clips, change Kelvin in the Camera Raw tab instead.
3. If shadows and highlights lean in different directions, there were two light sources. Fix the overall balance for the face, then use Shadow/Dark and Light zone wheels for the rest.
4. Green or magenta left over is Tint. It's common with cheap LEDs and fluorescents.

Decide how much to remove. Sunset, tungsten and candlelight should keep some warmth. Fully neutral firelight looks wrong.

Mixed light on a face (window on one side, lamp on the other) won't balance globally. Balance for the key light, then use a soft window or a hue qualifier to cool or warm the other side halfway.

## Contrast

- **Contrast with Pivot** is the main control. The pivot is the tone that stays put. For DaVinci Intermediate, middle grey is **0.336**, so start there. A lower pivot brightens as contrast rises and a higher one darkens. The default S-curve setting eases the ends so they don't clip.
- **Custom curve** for shape: a gentle S, with the toe controlling the weight of the blacks and the shoulder the softness of the highlights.
- **Log wheels** and the **HDR zones** move narrow ranges. Use them when only the shadows or only the highlights are wrong.
- **Lift/Gamma/Gain** ranges overlap heavily. They're made for display-space images, so they feel coarse in a log space.

## Highlights

- Hot window or sky: HDR **Light** or **Highlight** zone down, or pull the curve's shoulder. If it goes grey, the source is clipped. Leave it bright and soft.
- Highlights look like plastic: lower highlight saturation with Lum vs Sat. Real highlights lose colour as they reach white.
- Clipped raw: turn on **Highlight Recovery** in Camera Raw. It rebuilds from channels that survived, and it can tint the edges.
- Leave 100 for the few things that deserve it. If a wall sits at 95, the lamp has nowhere to go.

## Shadows

- Blacks look milky: check colour management and data levels first, then pull the toe down.
- Shadows are blocked up: HDR **Shadow** and **Dark** zones up. Stop when noise shows.
- Tinted blacks usually read as a mistake. Neutralise the lowest few percent with Lum vs Sat, or keep the tint slightly above black where it reads as a choice.
- Lifted blacks are a style. Lift the output curve's bottom point, and keep contrast in the midtones so the picture doesn't turn to fog.

## Skin

1. Get exposure and balance right first. Most skin problems leave with them.
2. Check hue: put a window over the cheek or forehead with highlight on, and look at the vectorscope. Aim near the line. A few degrees toward red looks healthy; yellow-green looks ill.
3. Fix with **Hue vs Hue** at the skin hue, a shift of a few degrees, or the **ColorSlice** Skin vector.
4. Blotchy skin: compress the range of hues with the **Color Warper**, pulling the red and yellow edges gently toward the middle.
5. Too much retouching: lower Midtone Detail at -10 to -25 inside a skin key, never on the whole frame. Keep pores.

Redness in cheeks, ears and noses is normal. Reduce it, don't erase it. Deeper skin needs reflected highlights and rich saturation, so don't lift it until it goes ashen. A scene with several people can show several correct skin tones.

## Noise

Use noise reduction in the first node after the input transform, or before it, so later moves don't amplify the noise. Temporal first (2-3 frames, thresholds 5-15, luma and chroma linked), then a little spatial on chroma only. Studio only. In the free version: reduce shadow saturation, keep blacks a touch lower, and add fine grain to hide what's left. Turn the node off while grading; it's heavy.

## Symptom to fix

| It looks | Usually | Fix |
|---|---|---|
| Flat, grey, low colour | Log without a conversion | Set the input colour space or add a CST |
| Burnt and oversaturated | Converted twice | Remove the extra LUT, CST or RCM |
| Muddy | Underexposed, gamma lifted | Raise exposure, reset gamma, rebuild contrast around the pivot |
| Green | Fluorescent or LED spill | Tint toward magenta on Offset, check skin |
| Orange indoors | Tungsten light with daylight balance | Cool with Offset or raw Kelvin, leave some warmth |
| Face too dark, sky fine | Backlight | Tracked soft window on the face, up 0.3-0.8 stop, sky down a little |
| Harsh, digital | Hard highlight clip, too much sharpening | Soften the shoulder, lower highlight saturation, sharpening to zero, light grain |
| Neon or LEDs as flat blobs | Colour outside the output gamut | Saturation gamut mapping in the output CST, or lower that hue's saturation |
| Bands in the sky | 8-bit source or heavy keying | Smaller moves, soften the key, fine grain, 10-bit export |
| Flicker | Lights against shutter, or auto exposure | Deflicker (Studio), or keyframe exposure |
| Key edges buzz | Qualifier too tight | Widen the softness, raise denoise and blur radius, or use a window or ColorSlice |
| "Not cinematic" | Often no contrast plan: everything evenly bright | Shape the light first (see light.md), then add a look |
