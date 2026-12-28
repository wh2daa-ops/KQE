# Delivery

Ask for the written spec. If there is one, it overrides everything here.

## Formats

| Target | Gamut | Curve | Reference white |
|---|---|---|---|
| HD and UHD SDR broadcast, streaming | Rec.709 | Gamma 2.4 | 100 nits, dim room |
| Web, YouTube, social | Rec.709 | Graded at 2.4 in a dim room, or 2.2 in a normal one | 100-200 nits |
| HDR10, Dolby Vision | P3-D65 inside Rec.2020 | PQ (ST 2084) | 203 nits diffuse white, highlights to 1000+ |
| HDR broadcast | Rec.2020 | HLG | 203 nits on a 1000-nit display |
| Cinema DCP | P3, delivered as X'Y'Z' | Gamma 2.6 | 48 nits (14 fL), dark room |

## Codecs

- **Master**: ProRes 422 HQ or 4444, or DNxHR HQX or 444. 10-bit at least. Always keep one, and make every other file from it.
- **YouTube and Vimeo**: upload ProRes or a high-bitrate H.265 10-bit. Upscaling HD to 4K gets a better encode on YouTube and protects grain.
- **Instagram, TikTok, Reels**: 1080x1920 H.264 at a high bitrate. They recompress hard, so avoid heavy grain and very dark scenes. Keep faces and text out of the top and bottom interface areas.
- **Data levels**: Auto. Video for normal deliverables. Change it only when the spec asks for full.

## HDR

- You need a real HDR reference display to grade it. Without one, deliver SDR and say why.
- Work in DWG/Intermediate and change the output to PQ. Grade HDR first, then trim to SDR.
- Useful PQ signal levels: 18% grey is about 26 nits (38%), diffuse white 203 nits (58%), 1000 nits (75%).
- Keep faces and white walls close to where they'd sit in SDR. HDR is for the sun, lamps, metal and fire. If everything is bright, nothing is.
- Watch for flicker and strobing in highlights, and for bright windows pulling the eye off a face. They're far stronger in HDR.
- HDR10 needs MaxCLL and MaxFALL from an analysis of the final render.
- **Dolby Vision**: analyse each shot, then trim the SDR version. Resolve makes the automatic analysis available to everyone. Manual trims need a Dolby licence. Netflix's guidelines call for a P3-D65 PQ display with at least 1000 nits and 0.005 nit blacks. Check the current spec before starting.

## Cinema

- Grade on a calibrated projector or P3 display, in a dark room. A Rec.709 grade can be converted, but look at it in a cinema before the premiere: mid-tones feel darker and shadows open up.
- 24 fps, 2K (1998x1080 flat, 2048x858 scope) or 4K. The JPEG 2000 limit is 250 Mbit/s.
- Always play the finished DCP in a real theatre. Check the first reel, subtitles, sound sync and a dark scene.

## Final check

Render, then watch the **file**, not the timeline:

- [ ] Plays from first to last frame with no dropped, black or flash frames
- [ ] No offline media, missing effects or watermarks
- [ ] Noise reduction and any other switched-off node is back on
- [ ] Windows and tracks hold for the whole shot, including handles in dissolves
- [ ] No banding in skies and fades, no buzzing key edges
- [ ] Skin steady from shot to shot
- [ ] Levels legal for the spec, no illegal colour in broadcast
- [ ] Titles and logos still their proper colour. Put them after the look, not under it
- [ ] Right resolution, frame rate, codec, colour tags, audio layout and length
- [ ] Seen on a phone, a TV and a laptop, or on whatever the audience uses
- [ ] Flashing sequences tested for photosensitivity if it's for broadcast

Archive the project, LUTs, stills and master together.
