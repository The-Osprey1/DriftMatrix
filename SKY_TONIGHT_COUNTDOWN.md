# Sky Tonight and Countdown

Two new pushed pages from the [next-level plan](https://claude.ai/artifact/4jSjHKwAHPiNQh6iZPLCXv). Both are drawn on the PC, cost the clock no script memory, and ship switched off (`sky_tonight` and `countdown` sections of the Hub config). Neither has been on the clock yet.

## Sky Tonight (`sky_tonight.py`, app `skytonight`)

After civil twilight and before the 21:30 blackout, the page names one thing worth looking up at and where it is: `SATURN SOUTH`, `JUPITER EAST`, `GEMINIDS PEAK`. The rail shows how high it stands (0 to 90 degrees) or, for a meteor shower, how strong it is. With several subjects up, the page moves to the next one every five minutes, brightest first. It re-pushes only when the text or the rail changes, plus a 240 s keep-alive.

- **Planets** come from Paul Schlyter's low-precision orbital elements, computed locally with no network. Against PyEphem over 400 random moments from 2024 to 2029, the worst position error was 0.16 degrees (Saturn). Over three years of evenings, the "is it worth showing" decision agreed with PyEphem in 11,363 of 11,370 cases.
- **Shown** when at least 10 degrees up and brighter than magnitude 1.5. Saturn is always bright enough, since the formula leaves out its rings.
- **Showers**: Quadrantids, Lyrids, Eta Aquariids, Perseids, Orionids, Leonids and Geminids, from the night before their usual peak to the night after.
- **Icons**: Jupiter with its red spot turning, Saturn with a glint along the ring, Mars with a polar cap and drifting markings, Venus with a breathing glow, Mercury over the sunset, and meteors falling.
- **Text** is firmware-rendered and scrolls when it does not fit. Planet names such as JUPITER are wider than the 23 px lane in the house font, so this page cannot follow the calm-glance rule of never scrolling. Check the scroll on the clock.

## Countdown (`countdown.py`, app `countdown`)

Shows the nearest date that is inside its window: `7 DAYS`, `1 DAY`, `TODAY`. The number is PEARL and the word takes the day's colour. The rail fills as the day approaches. Built-in holidays (New Year, Valentine's Day, Independence Day, Halloween, Christmas) can be turned off with `"holidays": false`. Your own dates go in `events`:

```json
"countdown": {"enabled": true, "holidays": true,
              "events": [{"name": "Trip", "date": "2027-02-06", "theme": "plane"},
                         {"name": "Mom", "date": "03-14", "theme": "cake", "show_days": 21}]}
```

`MM-DD` repeats every year and `YYYY-MM-DD` happens once. Themes are `tree`, `fireworks`, `heart`, `pumpkin`, `cake`, `plane` and `gift`. Windows run from 1 to 99 days (30 by default), because the lane holds two digits.

## Budgets

| Check | Result |
| --- | --- |
| Icon GIFs | 225 to 822 bytes, all under 1,024 |
| Pushed payloads | Countdown 1,510 bytes, Sky Tonight under 1,000, all under 2,048 |
| Lit pixels surviving brightness 1 | 60% to 100% for every icon |
| Identical consecutive frames | none |

## Preview

`python new_pages_preview.py --out <folder>` writes an animated sheet of every state at true 32 x 8 on the 120 ms beat. Sky Tonight's text is approximated with the house font.
