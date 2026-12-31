# How to talk to the display

The display looks after itself: time, weather, tides, warnings, quakes, the
Moon and the Sun need no other computer. This is how anything else on the home
network, such as the companion on a PC, a button or a home automation system,
tells it more.

Everything is plain web requests to `http://driftmatrix.local` (or the address
the display shows when the knob is pressed during start-up).

## The key

Every request except `GET /` and `GET /hello` needs the display's key:

```
Authorization: Bearer 6FQ2-9KTM-XW4B
```

The key is made on the device at first start, shown once at the end of setup,
and can be replaced in the settings. A wrong or missing key gets `401` and
changes nothing. Whoever is on the display's own setup network needs no key:
its password is only on the screen. There, `/hello` adds `"setup":true` and, in
`trouble`, why the last attempt to join failed.

The display never sends headers that let other web sites read or drive it. It
answers only to its own name and its own address, and gives anything else
`403`.

## Requests

| Request | What it does |
| --- | --- |
| `GET /` | The settings page |
| `GET /hello` | `{"name":"driftmatrix","version":"2.0.0","api":1}`, no key needed |
| `GET /networks` | The Wi-Fi networks in reach: `[{"ssid":"Home","signal":-55,"locked":true}]` |
| `POST /signal` | One signal, or a list of up to 16. `204` when all were understood |
| `POST /gesture` | `{"do":"turn","steps":1}`, `{"do":"press"}` or `{"do":"hold"}` |
| `GET /state` | How the display is doing (below) |
| `GET /history` | One row a minute for the last seven days (below) |
| `POST /test` | `{"show":"panels","minutes":5}`: a test picture instead of the world (below) |
| `GET /screen` | The picture right now: 128 x 32 x 3 bytes, red green blue, row by row |
| `GET /settings` | All settings. Secrets are never sent back, only whether they are set |
| `PUT /settings` | Changes the settings you send, keeps the rest, and answers with all of them |
| `POST /update` | A new firmware image. Kept only if it starts and reaches the network |
| `POST /restart` | Starts again |

Errors are `{"error":"a sentence a person can act on"}` with a `4xx` status. A
request body over 4,096 bytes gets `413` (firmware images excepted). A list of
signals is all or nothing: one bad entry gets `400` and none is applied.

## Signals

A signal is a fact with a type. It says what is true, never how to draw it.
Facts go stale by themselves, so a sender that stops leaves nothing behind. The
one exception is a `note`, which stays until somebody takes it down.

| Type | Fields | Believed for |
| --- | --- | --- |
| `message` | `from`, `text`, `colour` `"#7CE0FF"` | shown once, after a running focus dive |
| `media` | `playing`, `title`, `artist`, `position` and `length` in seconds, `colours` (two) | until the song would end |
| `event` | `title`, and `starts` (Unix seconds) or `minutes` from now | until 5 minutes in |
| `focus` | `minutes`, `rest`, or `stop: true` | its length |
| `note` | `text` | until cleared |
| `alert` | `level` `advice`, `warning`, `danger` or `none`, `text`, `until` or `minutes` | until then |
| `quake` | `magnitude`, `away`, `place` | 10 minutes |
| `computer` | `cpu`, `gpu`, `memory` in percent, `gpu_temp` | 90 seconds |
| `weather` | `temp`, `sky`, `cloud`, `rain`, `wind`, `temps` and `rains` for 24 hours | 90 minutes |
| `tide` | `level` -1 to 1, `rising`, `next`, `next_high` | 45 minutes |
| `air` | `index` | 3 hours |
| `countdown` | `name`, `on` `"2027-06-12"` | through the day |
| `clear` | `what`: one of the types above | |

```
curl -H "Authorization: Bearer $KEY" http://driftmatrix.local/signal \
     -d '{"type":"focus","minutes":25}'
```

`rains` is the chance of rain during each hour in percent, starting with this hour. Use `null`
for an hour that nobody forecast: the display then says nothing about it, and never "unlikely".

Send a fact when it changes, and `media` and `computer` again at least every 60
seconds while they last. Nothing needs sending faster than once a second.

The display fetches its own `weather`, `tide` and `air`. Yours win for as long as
they are believed, so a garden thermometer that reports every half hour is never
overruled.

## State

```json
{"name":"driftmatrix","version":"2.0.0","board":"waveshare-s3-matrix",
 "uptime":86400,"reset":"power","time":1798488000,"clock":"network",
 "story":"idle","place":"shore","diving":false,"brightness":0.62,"quiet":false,
 "starts":{"all":12,"bad":0,"last_bad":""},"amps":0.9,
 "frames":{"rate":40.1,"slowest_ms":19.2},
 "wifi":{"signal":-61,"joins":1},
 "memory":{"free":143000,"least":121000,"largest":65000,"outside":14000000},
 "room":{"temp":71.2,"humidity":41,"light":180,"someone":true},
 "senses":{"knob":true,"light":true,"presence":true,"climate":true,"clock":true},
 "feeds":{"weather":{"age":412,"tries":0,"error":""}}}
```

Anything the device cannot know is left out rather than guessed. `story` is what
is on the display now, and `diving` says whether a focus dive is running, which
can go on behind a warning.

`memory` is in bytes. `free`, `least` (ever, since the start) and `largest` (in
one piece) are about the fast memory inside the chip, which is the scarce kind;
`outside` is what is free in the large external memory. `starts` counts every
start in the life of the board. A `bad` one came after a crash, a hang or a dip
in the supply, and `last_bad` says which.

## History

`GET /history?after=N` answers with the rows from later than `N` seconds after
the start, oldest first, 30 at a time:

```json
{"start":12,"more":true,"rows":[[60,1798488060,143000,121000,65000,14000000,40.0,19.2,-61,1,62]]}
```

A row is: seconds since the start, Unix time (0 while unknown), free, least,
largest and outside memory, pictures a second, the slowest picture in
milliseconds, Wi-Fi signal in dBm (0 when not joined), times joined, and
brightness in percent. Ask again with the first number of the last row until
`more` is false. The rows are gone after a restart, and `start` is then higher.

## Tests

`POST /test` shows something to look at or to measure by, for 0.1 to 60 minutes
(5 when left out). Then the world comes back.

| `show` | What the panels do |
| --- | --- |
| `panels` | Which panel is which, an arrow up, and red, green and blue with their names |
| `white` | As much light as the current limit allows |
| `dark` | No light, but the panels are still being driven |
| `off` | No signal to the panels at all |
| `none` | The world, at once |

## Settings

```json
{"name":"driftmatrix","lat":36.62,"lon":-121.9,"zone":"PST8PDT,M3.2.0,M11.1.0",
 "metric":false,"clock24":false,"still":false,"wander":1,"festive":true,
 "quiet":{"on":true,"from":"21:30","to":"07:00","dark":true},
 "brightness":1.0,"tide_station":"9413450","alerts":true,"quakes":true,
 "panels":{"turned":true,"swapped":false,"chip":"plain"},
 "wifi":{"ssid":"Home","password_set":true}}
```

`lat` and `lon` are missing until somebody has chosen a place. `PUT` takes any
part of this, plus `"wifi":{"ssid":"…","password":"…"}` and
`"new_key":true`, which adds the new `"key"` to the answer, once.

`panels.turned` turns the picture upside down, for panels that hang that way
round, as they do in the V2 case. `swapped` is for panels that show green as
blue. `chip` is `plain`, `fm6126a`, `icn2038s`, `mbi5124` or `dp3246`; the
display starts again when it changes.
