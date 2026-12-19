# Moon 3.1

Proposed next version of the Moon scene, built on the December 17 beta
(`codex/pixel-motion`), where the clock runs Moon 3.0. It answers the Moon row
of the next-level plan and the Dec 17 review note: "Four Moon visits repeated
GIBB 59%. The large disc slid away and briefly returned."

**Not installed.** The preview needs approval before anything goes to the clock.

## What changes

| | Moon 3.0 | Moon 3.1 |
| --- | --- | --- |
| Visit shape | Scene, disc slides off, name + percent card, disc slides back | Scene, then the disc moves aside and stays beside the card until the visit ends |
| Card | `GIBB 59%` (short phase words) | Arrow (up while waxing, down while waning) + `59%`; `NEW`, `FULL` or `ECL` at those moments |
| Row 7 | Nothing | Lit-fraction rail in the moon's own colours: fill, pearl leader, dark tint track. A glint runs right while waxing and left while waning |
| Meteors | Fixed 2 of 11 visits | Same, but near a real shower peak (one day either side) 7 of 11 visits open with one: Quadrantids Jan 3, Lyrids Apr 22, Eta Aquariids May 6, Perseids Aug 12, Orionids Oct 21, Leonids Nov 17, Geminids Dec 14 |
| Sky | Hard switch of tint at 4, 7, 10, 18 and 21 h | Eases into the next tint over the last hour; the 21 h night tint is a deeper blue, seen from 20:00 until Nightkeeper's 21:30 blackout |

The opening 3.8 seconds are frame-for-frame identical to 3.0 (tested), and so
are the astronomy, the disc shading and the visit spacing (`should_show`).

## Preview

```
python moon_v31_preview.py --out figures/moon-v31
```

Four rows, 3.0 on the left and 3.1 on the right, sampled every 120 ms over one
11-second visit: waxing and waning gibbous at 19:00, a thin crescent at 20:45
(deepening sky) and a full moon on January 3 (shower meteor). Phases are
illustrative; the font is the project's model.

## Memory and draw load (offline model)

Upstream Berry VM (`berry.js`, sha256 `8c59a4a6…`), the same harness as
`resident_pair_profile.py` plus `month()`/`day()`, 5,000 frames at 40 ms:

| | Minified bytes | Fresh heap | Warm heap | Peak calls / frame | Mean calls / frame |
| --- | --- | --- | --- | --- | --- |
| Moon 3.0 | 10,538 | 21,661 | 21,853 | 76 | 35.4 |
| Moon 3.1 | 10,461 | 21,891 | 21,891 | 76 | 46.3 |

About +230 B fresh and +38 B warm, against ~4.6 KB of room under the 75%
ceiling on Dec 17 (69,113 of 98,304 B). The peak draw-call frame (the opening)
is unchanged; the held card costs more calls than 3.0's text-only card but
stays below the peak. Only the panel's boot log and a timing build are
evidence; this model is not.

## Installing (when approved)

Rollback source: `weather/moon-panel-v3.0.ax`. The upload needs ~36.6 KB of
contiguous block (3.5 x 10,461), so it is the usual delete, reboot, PUT, reboot
with `script_swap.py`, then `rotation_policy.py --apply`. Update
`panel_snapshot.REPOSITORY_SOURCES` to `moon-panel-v3.1.ax` in the same change.
On the panel, check frame rate during the held card, the arrow at desk
distance, and the rail at brightness 1.

## Not in this version

- Moonrise time and days to the next full moon belong to the macropad's detail
  key, which can compute them on the PC at no clock memory.
- Real local sunset for the time-of-day palette is a cross-app item in the plan.

## Moon 3.2: eclipse moods

Built on 3.1 (approved and on the clock since 2026-12-18); rollback is
`moon-panel-v3.1.ax`. Outside an eclipse it draws exactly like 3.1 (tested).

- **Blood moon** (total lunar eclipse): sky, disc and card turn red; card says `BLOOD`.
- **Partial or penumbral lunar eclipse:** a milder red; card says `LUNAR`.
- **Solar eclipse:** the sky darkens, the disc becomes a black silhouette inside a pale corona; card says `SOLAR`.

Detection carries the Moon's latitude argument to the nearest full or new moon
and checks how close it is to a node. Over 2026-2027 it flags exactly the nine
real eclipses and no other dates. It means "an eclipse happens somewhere on
Earth", not that it is visible from home. Offline memory model: 23,115 B fresh,
+1,224 B over 3.1; same draw calls.
