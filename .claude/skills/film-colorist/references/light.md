# Light

Colorists shape light that already exists. Read it before touching it.

## Read the frame

- **Key**: where the main light comes from. Look at nose shadows and the catchlight in the eyes.
- **Quality**: hard light has sharp shadow edges, soft light has gradual ones. A grade can't turn one into the other. It can change how strong it feels.
- **Ratio**: how much darker the shadow side of the face is than the lit side.
- **Motivation**: what in the scene is supposed to be making the light. Adjustments should agree with it.
- **Separation**: does the subject stand apart from the background by brightness, colour or sharpness?

| Key to shadow side | Stops apart | Feels like |
|---|---|---|
| 1:1 to 2:1 | 0-1 | Comedy, beauty, corporate, daytime TV |
| 4:1 | 2 | Drama, interviews with shape |
| 8:1 | 3 | Thriller, noir, night |
| 16:1 and up | 4+ | Horror, silhouette |

To raise the ratio, darken the shadow side with a soft window rather than brightening the lit side. The face keeps its exposure and gains shape.

## Lead the eye

The eye goes to the brightest, sharpest, most saturated, highest-contrast place, and to faces. Look at the shot with half-closed eyes. If you notice something other than the subject, turn that thing down before turning the subject up.

A practical order for one shot:

1. Bring the background down 0.2-0.5 stop with an inverted soft window around the subject.
2. Lift the face 0.1-0.3 stop with a tracked oval, very soft.
3. Knock down bright distractions at the frame edges.
4. Lower the saturation of the loudest colour that isn't the subject.

If a viewer could point to a window's edge, it's too strong or too hard. Toggle the node while the clip plays, never on a paused frame.

## Window craft

- Softness should be large, often as wide as the shape itself.
- Shape it like light: a beam, a pool, a falloff from a window. Ovals centred on heads look like ovals.
- Track everything that moves. Check the first, middle and last frame.
- Change exposure, not gamma, inside the window so it behaves like light.
- An overall vignette should be offset toward the subject, not centred on the frame.

## Relight and depth (Studio)

**Relight** estimates surfaces and lets you add a virtual light. Use it to extend a source that is already in the scene. Keep it low, match the direction of the real key, and check hair and hands for errors. **Depth Map** makes a mask from distance, good for haze or darkening a background. Both can flicker, so watch the full shot.

Free version: soft tracked windows, plus a gradient window for falloff.

## Day for night

Works only if the footage allows it: overcast or backlit, little or no sky, no hard front sun.

1. Exposure down 1.5-2.5 stops on Global.
2. Balance cool, but only partly. Heavy blue looks cheap. Aim for desaturated with a blue lean.
3. Saturation down 30-50%. Eyes see little colour in the dark, and reds go first.
4. Roll the highlights off so nothing except a lamp or the moon passes about 60.
5. Key or window the sky and bring it down further.
6. Keep a readable edge on the subject: a rim or a slightly lifted face.
7. Add warm practicals with a tracked window if a lamp or window is in shot. Contrast against warm light is what sells the night.

`lut.py --look night` gives steps 1-4 as a base.

## Weather and time of day

- **Overcast to sunny**: warm the highlights, cool the shadows, raise contrast. You can't add hard shadows, so don't go far.
- **Sunny to overcast**: lower contrast, pull highlights down, reduce saturation, cool slightly.
- **Golden hour across a long shoot**: grade every shot toward the middle of the period, not toward the first or last one.
