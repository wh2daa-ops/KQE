# Colour management

Get this right and half the grade is done. Get it wrong and no amount of wheel work saves it.

## Three spaces, always

1. **Input**: what the camera recorded (S-Gamut3.Cine / S-Log3).
2. **Working**: where you grade. DaVinci Wide Gamut / DaVinci Intermediate (DWG/DI) is the sensible default. It holds every current camera, and controls behave the same whatever the source.
3. **Output**: what the screen expects (Rec.709 / Gamma 2.4).

Every clip gets converted in once and out once. "Washed out" is usually a missing conversion. "Crunchy and radioactive" is usually two of them.

## Two ways to set it up

### Project-managed (RCM)
Project Settings > Color Management:

- Color science: **DaVinci YRGB Color Managed**
- Simplest: leave Automatic Color Management on and choose SDR or HDR and the output
- More control: turn it off and choose the **DaVinci Wide Gamut** preset. Choose Custom to see every setting
- Output Color Space: Rec.709 Gamma 2.4, or the delivery format
- Raw clips are identified for you. For everything else, right-click the clip in the Media Pool > Input Color Space

Good for documentaries, mixed cameras and quick jobs. **Don't change the timeline colour space after grading starts.** Every grade is built on its math. The output space is safe to change.

### Node-managed (CST)
Color science: DaVinci YRGB. Use the Color Space Transform effect in nodes:

- **First node**: camera gamut and gamma in, DaVinci Wide Gamut / DaVinci Intermediate out. Tone mapping None, gamut mapping None.
- **Last node**: DWG / Intermediate in, Rec.709 / Gamma 2.4 out. Tone mapping DaVinci. If bright saturated colours break, turn on the saturation option under Gamut Mapping Method.

Set the project's timeline colour space to DWG / Intermediate as well, so colour-space-aware tools such as the HDR wheels read the image correctly. Many feature colorists prefer this layout because every step is visible and can be moved. Put the output transform in the group post-clip or timeline level so one node covers everything.

Pick one method. Running RCM and CST nodes together converts twice.

### ACES
Use it when the production, VFX vendor or studio asks for it. ACEScct is the usual grading curve. Clips need the right Input Transform. If bright LEDs or neon turn into flat patches, turn on the ACES reference gamut compression.

## Where log puts things

Signal level in percent, for a correctly exposed grey card (18%) and white card (90%). Black is the level at zero light.

| Curve | Black | 18% grey | 90% white |
|---|---|---|---|
| Sony S-Log3 | 9 | 41 | 58 |
| ARRI LogC3 (EI 800) | 9 | 39 | 56 |
| ARRI LogC4 | 9 | 28 | 42 |
| Panasonic V-Log | 13 | 42 | 59 |
| Canon Log 2 | 9 | 40 | 56 |
| Canon Log 3 | 13 | 34 | 56 |
| RED Log3G10 | 9 | 33 | 48 |
| Blackmagic Film Gen 5 | 9 | 38 | 52 |
| Apple Log | 15 | 49 | 68 |
| Nikon N-Log | 12 | 36 | 59 |
| Fujifilm F-Log2 | 9 | 39 | 56 |
| DJI D-Log | 9 | 40 | 57 |
| DaVinci Intermediate | 0 | 34 | 50 |

Computed from the published curves, full-range. If someone's grey card sits far from this, you know how many stops off they were. Many shooters expose S-Log3 one to two stops over to clean up the shadows. That's normal: pull exposure down after the input conversion.

## Common traps

- **S-Gamut3 or S-Gamut3.Cine.** Cameras offer both. The wrong one shifts reds and skin. Check the clip metadata.
- **LogC3 or LogC4.** ALEXA 35 introduced LogC4. The ALEXAs before it, including the Mini and LF, use LogC3. The wrong one looks a stop or more out.
- **D-Log or D-Log M.** They're different curves. DJI hasn't published D-Log M's formula, so use the DJI option in Resolve or DJI's own LUT.
- **HLG and phone HDR.** Tag as Rec.2100 HLG (or Rec.2020 HLG). It isn't log.
- **8-bit log.** It bands and breaks in skies when pushed. Keep moves small and add fine grain at the end.
- **Data levels.** If the whole picture looks milky or crushed by the same amount, check Clip Attributes > Data Levels (Video against Full) before touching contrast.

## Where LUTs go

- **Technical LUT** (log to Rec.709): replaces the output transform. Never stack it on top of one. Grade before it, because LUTs clip whatever falls outside their range.
- **Creative LUT**: ask what it expects as input. Most bought LUTs want Rec.709 or one camera's log. Convert to that with a CST before the LUT and convert back after.
- **Resolve's Film Looks** (Kodak 2383, Fujifilm 3513): input is **Cineon Film Log**, output is Rec.709 Gamma 2.4 or DCI-P3 Gamma 2.6. In a node-managed DWG tree: CST from DWG/Intermediate to Rec.709 / Cineon Film Log, then the LUT, and **no** output transform after it. D55, D60 and D65 change the white; D65 is neutral on a normal monitor.
- Too strong? Lower the LUT node's Key Output Gain. This blends properly only when the LUT's input and output are the same space. For a log-to-Rec.709 LUT, soften the contrast before it instead.

## Gamma shift: "my export looks different"

Resolve's viewer, QuickTime, browsers and TVs don't all read Rec.709 tags the same way. Work through this in order:

1. Compare on a second device, or bring the export back into Resolve. If it matches there, the file is fine and the player is the difference.
2. Mac: turn on **Use Mac Display Color Profile for viewers** (Preferences > System > General) so the viewer goes through ColorSync.
3. For web delivery from a Mac, try the output or gamma tag **Rec.709-A**, which is meant for matching QuickTime playback. Leave broadcast masters as Rec.709 Gamma 2.4.
4. If blacks are lifted or crushed on every device, it's a data levels problem. Export with levels on Auto.

Don't "fix" it by grading the picture darker. That bakes in an error for everyone whose player was right.
