# Countdown

A pushed page from the [next-level plan](https://claude.ai/artifact/4jSjHKwAHPiNQh6iZPLCXv), drawn on the PC, so it costs the clock no script memory. Turn it on with the `countdown` section of the Hub config. It shipped together with Sky Tonight, which was removed on 2026-12-23.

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
| Pushed payloads | 1,510 bytes, under 2,048 |
| Lit pixels surviving brightness 1 | 60% to 100% for every icon |
| Identical consecutive frames | none |

## Preview

`python new_pages_preview.py --out <folder>` writes an animated sheet of every state at true 32 x 8 on the 120 ms beat.
