import unittest

import quake_watch as qw
from test_new_app_support import FakeClock, SpyPanel
import visual_system as vs

NOW_MS = 1_790_000_000_000


def quake(mag=3.2, mins_ago=5, eid="q1", lat=33.95, lon=-117.40, place="10 km NE of Corona, CA"):
    return qw.Quake(eid, mag, place, NOW_MS - mins_ago * 60_000, lat, lon, 8.0)


def meter(frame):
    """(filled LEDs, their colour) on the row-7 meter; (0, None) for a bare track."""
    return vs.read_meter(frame)


class ParseTests(unittest.TestCase):
    def test_blasts_and_magnitudeless_events_are_skipped(self):
        doc = {"features": [
            {"id": "a", "properties": {"mag": 2.7, "type": "quarry blast", "time": 1}, "geometry": {"coordinates": [0, 0, 0]}},
            {"id": "b", "properties": {"mag": None, "time": 1}, "geometry": {"coordinates": [0, 0, 0]}},
            {"id": "c", "properties": {"mag": 3.1, "place": "x", "time": 5}, "geometry": {"coordinates": [-117.0, 34.0, 7.5]}},
        ]}
        found = qw.parse_quakes(doc)
        self.assertEqual([q.event_id for q in found], ["c"])
        self.assertEqual((found[0].lat, found[0].lon, found[0].depth_km), (34.0, -117.0, 7.5))


class WindowTests(unittest.TestCase):
    def test_window_grows_with_magnitude(self):
        windows = [qw.window_minutes(m) for m in (2.5, 3.5, 4.5, 6.0)]
        self.assertEqual(windows, sorted(windows))
        self.assertEqual(len(set(windows)), 4)

    def test_newest_live_quake_wins_and_expired_ones_do_not(self):
        small_new = quake(2.6, 2, "small")
        big_old = quake(3.5, 90, "big")
        expired = quake(2.9, 45, "gone")  # past its 30 minute window
        self.assertEqual(qw.active_quake([small_new, big_old, expired], NOW_MS).event_id, "small")
        self.assertEqual(qw.active_quake([big_old, expired], NOW_MS).event_id, "big")
        self.assertIsNone(qw.active_quake([expired], NOW_MS))


class TextTests(unittest.TestCase):
    def test_describes_size_distance_direction_place_and_age(self):
        text = qw.describe(quake(3.24, 12), NOW_MS)
        self.assertTrue(text.startswith("M3.2  "))
        self.assertIn(" MI NE", text)
        self.assertIn("NEAR CORONA", text)
        self.assertTrue(text.endswith("12 MIN AGO"))

    def test_age_wording(self):
        self.assertEqual([qw.ago(m) for m in (0, 5, 60, 150)],
                         ["JUST NOW", "5 MIN AGO", "1 HR AGO", "2 HRS AGO"])


class LaneTests(unittest.TestCase):
    def test_distance_is_in_miles_and_always_fits(self):
        self.assertEqual(qw.distance_label(quake(lat=33.87529, lon=-117.56644)), "0 MI")
        near = qw.distance_label(quake())
        self.assertTrue(near.endswith(" MI"))
        far = qw.distance_label(quake(lat=35.5, lon=-117.56644))  # ~112 mi north
        self.assertLessEqual(qw.measure_text(far), qw.LANE_WIDTH)

    def test_meter_fills_as_the_quake_gets_closer(self):
        home = meter(qw.render_lane(quake(lat=33.87529, lon=-117.56644)))
        near = meter(qw.render_lane(quake()))
        edge = meter(qw.render_lane(quake(lat=35.2, lon=-117.56644)))  # ~148 km
        self.assertEqual(home[0], vs.LANE_WIDTH)
        self.assertGreater(near[0], edge[0])
        self.assertEqual(edge[0], 1)

    def test_meter_wears_the_magnitude_colour_of_the_icon(self):
        for mag in (2.6, 3.4, 4.6, 5.8):
            with self.subTest(mag=mag):
                self.assertEqual(meter(qw.render_lane(quake(mag=mag)))[1], qw.magnitude_color(mag))

    def test_meter_is_how_far_inside_its_felt_range_the_quake_was(self):
        q = quake(4.0, lat=34.3, lon=-117.56644)  # ~47 km; an M4.0 is felt to ~80 km
        bigger = quake(5.0, lat=34.3, lon=-117.56644)
        self.assertGreater(meter(qw.render_lane(bigger))[0], meter(qw.render_lane(q))[0])
        # A tight configured radius still caps the range.
        self.assertLess(meter(qw.render_lane(bigger, radius_km=60))[0], meter(qw.render_lane(bigger))[0])


class IconTests(unittest.TestCase):
    def test_rings_stay_in_the_icon_box_with_the_epicentre_always_lit(self):
        for mag in (2.5, 3.8, 5.2, 7.1):
            frames = qw.icon_frames(mag)
            self.assertEqual(len(frames), qw.RING_FRAMES)
            self.assertTrue(all(a != b for a, b in zip(frames, frames[1:] + frames[:1])))  # every beat moves
            for frame in frames:
                lit = [(x, y) for y in range(8) for x in range(32) if frame[y][x] != (0, 0, 0)]
                self.assertLess(max(x for x, _ in lit), 8)
                self.assertTrue(all(frame[y][x] != (0, 0, 0) for x, y in qw.EPICENTRE))

    def test_bigger_quakes_send_more_rings(self):
        self.assertEqual([qw.ring_count(m) for m in (2.6, 3.8, 5.2)], [1, 2, 2])

        def lit(mag):
            return sum(1 for f in qw.icon_frames(mag) for row in f[:8] for px in row[:8] if px != (0, 0, 0))
        self.assertGreater(lit(4.2), lit(2.6))

    def test_payload_fits_budget(self):
        for mag in (2.5, 3.5, 4.5, 6.0):
            qw.build_payload(quake(mag))


class ControllerTests(unittest.TestCase):
    def test_appears_for_a_quake_and_leaves_when_the_window_closes(self):
        panel, clock = SpyPanel(), FakeClock(NOW_MS / 1000)
        c = qw.QuakeWatchController(panel, fetcher=lambda cfg: [quake(2.6, 1)], clock=clock)
        self.assertIsNotNone(c.tick())
        self.assertIsNone(c.tick())     # inside the poll interval: no request
        clock.advance(40 * 60)
        self.assertIsNone(c.tick())
        self.assertEqual(len(panel.pushes), 1)
        self.assertEqual(panel.deletes, ["quake0"])


# ---------------------------------------------------------------- felt alerts
# 2026-11-28: an offshore swarm 5 km SW of Manhattan Beach, ~51 mi from home.
# The M5.0 (09:30) and M4.6 (11:41) were felt here; the M3.7s were not.
SWARM = dict(lat=33.855, lon=-118.46, place="5 km SW of Manhattan Beach, CA")


def swarm(mag, mins_ago, eid):
    return quake(mag, mins_ago, eid, **SWARM)


class FakeOutcome:
    def __init__(self, sent, reason="sent"):
        self.sent, self.reason = sent, reason


class ActivatingPanel(SpyPanel):
    def __init__(self, outcomes=None):
        super().__init__()
        self.activations = []
        self.outcomes = list(outcomes or [])

    def activate_app(self, name, **_kwargs):
        self.activations.append(name)
        return self.outcomes.pop(0) if self.outcomes else FakeOutcome(True)


def week_forecast(**bins):
    """A USGS aftershock forecast.json with a 1 Week row of {magnitude: probability}."""
    return {"forecast": [
        {"label": "1 Day", "bins": [{"magnitude": 5.0, "probability": 0.0195}]},
        {"label": "1 Week", "bins": [{"magnitude": float(m), "probability": p}
                                     for m, p in sorted(bins.items())]},
    ]}


WEEK = week_forecast(**{"3": 0.79, "4": 0.27, "5": 0.0395, "6": 0.0042, "7": 0.0004})


class FeltRangeTests(unittest.TestCase):
    def test_felt_range_grows_with_magnitude(self):
        ranges = [qw.felt_radius_km(m) for m in (2.5, 3.0, 4.0, 5.0, 6.0, 7.0)]
        self.assertEqual(ranges, sorted(ranges))
        self.assertAlmostEqual(qw.felt_radius_km(2.5), 20.0)
        self.assertAlmostEqual(qw.felt_radius_km(4.0), 80.0, delta=1.0)

    def test_matches_what_was_felt_on_2026_11_28(self):
        self.assertTrue(qw.is_felt(swarm(5.01, 0, "m5")))
        self.assertTrue(qw.is_felt(swarm(4.61, 0, "m46")))
        self.assertFalse(qw.is_felt(swarm(3.77, 0, "m38")))
        self.assertFalse(qw.is_felt(swarm(2.97, 0, "m3")))

    def test_a_small_quake_counts_only_when_close(self):
        self.assertTrue(qw.is_felt(quake(2.6)))                      # ~18 km, Corona
        self.assertFalse(qw.is_felt(quake(2.6, lat=34.3, lon=-117.56644)))  # ~47 km

    def test_the_configured_radius_is_an_outer_limit(self):
        self.assertFalse(qw.is_felt(swarm(5.01, 0, "m5"), radius_km=60))


class DuplicateTests(unittest.TestCase):
    def test_a_shakealert_origin_and_its_catalog_event_are_one_quake(self):
        ew = qw.Quake("ew1795894880", 4.8, "8 km WSW of Hermosa Beach, California",
                      NOW_MS - 60_000, 33.8377, -118.4873, 9.0)
        ci = qw.Quake("ci41581512", 4.61, "6 km WSW of Manhattan Beach, CA",
                      NOW_MS - 60_000 + 400, 33.85, -118.47, 12.0)
        other = swarm(3.7, 30, "ci41581376")
        merged = qw.merge_duplicates([ew, other, ci])
        self.assertEqual(sorted(q.event_id for q in merged), ["ci41581376", "ci41581512"])
        self.assertEqual([q.event_id for q in qw.merge_duplicates([ew])], ["ew1795894880"])

    def test_swarm_quakes_seconds_apart_on_one_network_stay_separate(self):
        a = qw.Quake("ci41581384", 2.69, "x", NOW_MS - 90_000, 33.836, -118.486, 16.0)
        b = qw.Quake("ci41581392", 2.97, "x", NOW_MS - 85_000, 33.846, -118.481, 13.0)
        self.assertEqual(len(qw.merge_duplicates([a, b])), 2)


class SequenceTests(unittest.TestCase):
    def test_counts_the_quakes_near_the_shown_one_and_finds_the_biggest(self):
        quakes = [swarm(5.01, 135, "m5"), swarm(3.7, 75, "a"), swarm(2.6, 30, "b"),
                  swarm(4.61, 4, "m46"), quake(2.7, 20, "corona")]
        count, biggest = qw.sequence_summary(quakes, quakes[3])
        self.assertEqual(count, 4)
        self.assertEqual(biggest.event_id, "m5")

    def test_forecast_reads_the_one_week_chance(self):
        self.assertAlmostEqual(qw.forecast_chance(WEEK, 5), 0.0395)
        self.assertAlmostEqual(qw.forecast_chance(WEEK, 6), 0.0042)
        self.assertIsNone(qw.forecast_chance(WEEK, 8))
        self.assertIsNone(qw.forecast_chance({"forecast": "nonsense"}, 5))
        self.assertIsNone(qw.forecast_chance(None, 5))

    def test_the_big_one_is_m5_or_the_next_whole_step_above_the_biggest(self):
        self.assertEqual([qw.big_one_threshold(m) for m in (4.2, 5.01, 6.4)], [5, 5, 6])

    def test_chance_wording(self):
        self.assertEqual([qw.chance_text(p) for p in (0.0395, 0.0042, 0.27, 0.996, 0.0099, 0.0004)],
                         ["4%", "0.4%", "27%", "99%", "1%", "0%"])

    def test_every_character_of_the_forecast_page_exists_in_the_panel_font(self):
        for p in (0.0004, 0.0042, 0.0395, 0.27, 0.996):
            for text in (qw.chance_text(p), "5+", "6+", "7+"):
                self.assertTrue(set(text) <= set(vs.FONT_3X5), text)

    def test_forecast_lane_keeps_its_label_and_fits(self):
        for p in (0.0042, 0.0395, 0.27, 0.0099):
            for threshold in (5, 6, 7):
                text, label = qw.chance_text(p), f"{threshold}+"
                self.assertLessEqual(vs.glance_text_width(text, label, vs.LABEL_GAP), vs.TEXT_BUDGET)
                qw.build_forecast_payload(threshold, p)


class FeltControllerTests(unittest.TestCase):
    def controller(self, quakes, panel=None, forecasts=None, clock=None):
        panel = panel or ActivatingPanel()
        clock = clock or FakeClock(NOW_MS / 1000)
        box = {"quakes": quakes, "forecast_calls": []}

        def forecaster(event_id):
            box["forecast_calls"].append(event_id)
            return (forecasts or {}).get(event_id)
        c = qw.QuakeWatchController(panel, fetcher=lambda cfg: box["quakes"], clock=clock,
                                    forecast_fetcher=forecaster)
        return c, panel, clock, box

    def test_replay_of_2026_11_28_shows_the_newest_felt_quake(self):
        quakes = [swarm(5.01, 135, "m5"), swarm(3.77, 42, "m38"), swarm(3.7, 75, "m37"),
                  swarm(4.61, 4, "m46")]
        c, panel, _, _ = self.controller(quakes, forecasts={"m5": WEEK})
        self.assertEqual(c.tick().event_id, "m46")
        names = [name for name, _ in panel.pushes]
        self.assertIn("quake0", names)
        self.assertIn("quake1", names)   # USGS has a forecast for the M5.0

    def test_a_quake_too_far_away_to_feel_never_appears(self):
        c, panel, _, _ = self.controller([swarm(3.77, 2, "m38")])
        self.assertIsNone(c.tick())
        self.assertEqual(panel.pushes, [])
        self.assertEqual(panel.activations, [])

    def test_a_new_felt_quake_is_brought_forward_once(self):
        quakes = [swarm(5.01, 1, "m5")]
        c, panel, clock, box = self.controller(quakes)
        c.tick()
        self.assertEqual(panel.activations, ["quake0"])
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual(panel.activations, ["quake0"])          # same quake: not again
        box["quakes"] = quakes + [swarm(4.61, 0, "m46")]
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual(panel.activations, ["quake0", "quake0"])  # a newer one: again

    def test_a_relabelled_quake_is_not_announced_twice(self):
        ew = qw.Quake("ew1", 4.8, "x", NOW_MS - 60_000, 33.8377, -118.4873, 9.0)
        ci = qw.Quake("ci1", 4.61, "y", NOW_MS - 60_000 + 400, 33.85, -118.47, 12.0)
        c, panel, clock, box = self.controller([ew])
        c.tick()
        box["quakes"] = [ci]
        clock.advance(qw.BURST_POLL_SECONDS)
        self.assertEqual(c.tick().event_id, "ci1")
        self.assertEqual(panel.activations, ["quake0"])

    def test_a_cooldown_is_retried_but_quiet_hours_are_not(self):
        panel = ActivatingPanel([FakeOutcome(False, "cooldown"), FakeOutcome(True)])
        c, panel, clock, _ = self.controller([swarm(5.01, 1, "m5")], panel=panel)
        c.tick()
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual(panel.activations, ["quake0", "quake0"])
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual(len(panel.activations), 2)

        quiet = ActivatingPanel([FakeOutcome(False, "quiet-hours")])
        c, quiet, clock, _ = self.controller([swarm(5.01, 1, "m5")], panel=quiet)
        c.tick()
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual(quiet.activations, ["quake0"])

    def test_polls_faster_while_a_felt_quake_is_recent(self):
        c, _, clock, box = self.controller([])
        c.tick()
        clock.advance(qw.BURST_POLL_SECONDS)
        self.assertIsNone(c.tick())                  # quiet: still on the 60 s cadence
        clock.advance(60 - qw.BURST_POLL_SECONDS)
        box["quakes"] = [swarm(5.01, 1, "m5")]
        self.assertIsNotNone(c.tick())
        clock.advance(qw.BURST_POLL_SECONDS)
        self.assertIsNotNone(c.tick())               # sequence: every 20 s

    def test_forecast_is_fetched_for_a_big_quake_only_and_cached(self):
        c, panel, clock, box = self.controller([quake(3.2, 1, "small")], forecasts={})
        c.tick()
        self.assertEqual(box["forecast_calls"], [])  # under M4: USGS does not forecast
        box["quakes"] = [swarm(5.01, 1, "m5")]
        for _ in range(5):
            clock.advance(qw.BURST_POLL_SECONDS)
            c.tick()
        self.assertEqual(box["forecast_calls"], ["m5"])
        clock.advance(qw.FORECAST_REFRESH_SECONDS)
        c.tick()
        self.assertEqual(box["forecast_calls"], ["m5", "m5"])
        self.assertNotIn("quake1", [n for n, _ in panel.pushes])  # none published

    def test_forecast_page_leaves_with_the_sequence(self):
        c, panel, clock, box = self.controller([swarm(5.01, 1, "m5")], forecasts={"m5": WEEK})
        c.tick()
        self.assertIn("quake1", [n for n, _ in panel.pushes])
        box["quakes"] = []
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual(sorted(panel.deletes), ["quake0", "quake1"])

    def test_a_failing_forecast_does_not_stop_the_alert(self):
        panel, clock = ActivatingPanel(), FakeClock(NOW_MS / 1000)

        def broken(_event_id):
            raise OSError("offline")
        c = qw.QuakeWatchController(panel, fetcher=lambda cfg: [swarm(5.01, 1, "m5")],
                                    clock=clock, forecast_fetcher=broken)
        self.assertEqual(c.tick().event_id, "m5")
        self.assertEqual([n for n, _ in panel.pushes], ["quake0"])


# ---------------------------------------------------------------- PC alarm
# 2026-11-28: a dangerous quake (strong shaking predicted at home) sounds a
# siren and a spoken message on the PC speakers.  Tests never play sound.
ONTARIO = dict(lat=34.00, lon=-117.60, place="5 km S of Ontario, CA")   # ~14 km N


class AlarmSpy:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, quake, message):
        self.calls.append((quake.event_id, message))
        if self.fail:
            raise OSError("no audio device")


class ShakingTests(unittest.TestCase):
    def test_today_predicts_light_shaking_at_home(self):
        for mag in (5.01, 4.61, 3.77):
            km = qw.home_km(swarm(mag, 0, "x"))
            self.assertLess(qw.predicted_mmi(mag, km), 4.0)
        self.assertAlmostEqual(qw.predicted_mmi(5.01, 82), 2.9, delta=0.2)

    def test_shaking_fades_with_distance_and_grows_with_size(self):
        near = [qw.predicted_mmi(6.5, d) for d in (0, 10, 30, 80, 200)]
        self.assertEqual(near, sorted(near, reverse=True))
        self.assertLess(qw.predicted_mmi(6.0, 30), qw.predicted_mmi(7.0, 30))

    def test_danger_is_strong_shaking_at_home(self):
        def at(mag, lat):
            return quake(mag, 1, "d", lat=lat, lon=-117.56644)
        self.assertTrue(qw.is_dangerous(at(6.0, 33.95)))      # ~8 km
        self.assertFalse(qw.is_dangerous(at(6.0, 34.20)))     # ~36 km
        self.assertTrue(qw.is_dangerous(at(7.0, 34.25)))      # ~42 km
        self.assertTrue(qw.is_dangerous(at(7.8, 34.75)))      # ~97 km
        self.assertFalse(qw.is_dangerous(swarm(5.01, 1, "m5")))
        self.assertFalse(qw.is_dangerous(at(5.0, 33.92)))     # an M5 5 km away: moderate

    def test_message_says_size_distance_place_and_age_in_words(self):
        q = quake(6.84, 2, "big", **ONTARIO)
        text = qw.alarm_message(q, NOW_MS)
        self.assertTrue(text.startswith("Strong earthquake. Magnitude 6.8, 9 miles north, near Ontario"))
        self.assertIn("2 minutes ago", text)
        self.assertIn("aftershocks", text)
        self.assertNotIn("MI", text)  # spoken words, not panel abbreviations

    def test_siren_is_a_valid_short_wav(self):
        import io
        import wave
        data = qw.siren_wav()
        with wave.open(io.BytesIO(data)) as w:
            self.assertEqual((w.getnchannels(), w.getsampwidth()), (1, 2))
            seconds = w.getnframes() / w.getframerate()
        self.assertTrue(1.5 <= seconds <= 4.0, seconds)


class PcAlarmTests(unittest.TestCase):
    def test_plays_siren_then_speech_twice_without_blocking_the_caller(self):
        events = []
        alarm = qw.PcAlarm(player=lambda wav: events.append(("siren", len(wav))),
                           speaker=lambda text: events.append(("say", text)), threaded=False)
        alarm(quake(6.8, 1, "big", **ONTARIO), "Strong earthquake.")
        self.assertEqual([e[0] for e in events], ["siren", "say", "siren", "say"])
        self.assertEqual(events[1][1], "Strong earthquake.")

    def test_a_broken_speaker_still_lets_the_siren_play(self):
        events = []

        def mute(_text):
            raise OSError("no voices")
        alarm = qw.PcAlarm(player=lambda wav: events.append("siren"), speaker=mute, threaded=False)
        alarm(quake(6.8, 1, "big", **ONTARIO), "x")
        self.assertEqual(events, ["siren", "siren"])

    def test_speech_text_goes_through_stdin_not_the_command_line(self):
        calls = []

        def run(args, **kwargs):
            calls.append((args, kwargs))
        qw.speak_windows('near "Bad\' Place"; Remove-Item x', runner=run)
        args, kwargs = calls[0]
        self.assertNotIn("Bad", " ".join(args))
        self.assertEqual(kwargs["input"], 'near "Bad\' Place"; Remove-Item x')


class AlarmControllerTests(unittest.TestCase):
    def controller(self, quakes, alarm, sound_alarm=True):
        box = {"quakes": quakes}
        clock = FakeClock(NOW_MS / 1000)
        cfg = qw.QuakeWatchConfig(sound_alarm=sound_alarm)
        c = qw.QuakeWatchController(ActivatingPanel(), cfg, fetcher=lambda _cfg: box["quakes"],
                                    clock=clock, forecast_fetcher=lambda _id: None, alarm=alarm)
        return c, clock, box

    def test_a_dangerous_quake_sounds_once(self):
        spy = AlarmSpy()
        c, clock, _ = self.controller([quake(6.8, 1, "big", **ONTARIO)], spy)
        c.tick()
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual([eid for eid, _ in spy.calls], ["big"])
        self.assertIn("Magnitude 6.8", spy.calls[0][1])

    def test_felt_but_not_dangerous_stays_silent(self):
        spy = AlarmSpy()
        c, _, _ = self.controller([swarm(5.01, 1, "m5"), swarm(4.61, 0, "m46")], spy)
        c.tick()
        self.assertEqual(spy.calls, [])

    def test_a_relabelled_dangerous_quake_does_not_sound_again(self):
        spy = AlarmSpy()
        ew = qw.Quake("ew9", 7.0, "x", NOW_MS - 60_000, 34.00, -117.60, 9.0)
        ci = qw.Quake("ci9", 6.8, "y", NOW_MS - 60_000 + 500, 34.01, -117.61, 11.0)
        c, clock, box = self.controller([ew], spy)
        c.tick()
        box["quakes"] = [ci]
        clock.advance(qw.BURST_POLL_SECONDS)
        c.tick()
        self.assertEqual(len(spy.calls), 1)

    def test_an_old_dangerous_quake_does_not_sound(self):
        spy = AlarmSpy()
        c, _, _ = self.controller([quake(6.8, qw.ALARM_MAX_AGE_MINUTES + 5, "old", **ONTARIO)], spy)
        self.assertEqual(c.tick().event_id, "old")   # still shown on the panel
        self.assertEqual(spy.calls, [])

    def test_the_switch_turns_it_off(self):
        spy = AlarmSpy()
        c, _, _ = self.controller([quake(6.8, 1, "big", **ONTARIO)], spy, sound_alarm=False)
        c.tick()
        self.assertEqual(spy.calls, [])

    def test_an_audio_failure_does_not_stop_the_panel_alert(self):
        c, _, _ = self.controller([quake(6.8, 1, "big", **ONTARIO)], AlarmSpy(fail=True))
        self.assertEqual(c.tick().event_id, "big")
        self.assertIn("quake0", [n for n, _ in c.panel.pushes])


# ---------------------------------------------------------------- named speaker
# 2026-11-28: the first live test played into the Windows default device, a
# muted monitor.  The alarm is pinned to a device by name instead.
DEVICES = [
    {"name": "VG27AQL1A (NVIDIA High Definiti", "hostapi": 0, "max_output_channels": 2},
    {"name": "Microphone (MOVO GM-5)", "hostapi": 2, "max_output_channels": 0},
    {"name": "VG27AQL1A (NVIDIA High Definition Audio)", "hostapi": 2, "max_output_channels": 2},
    {"name": "Speakers (MOVO GM-5)", "hostapi": 2, "max_output_channels": 2},
]
HOSTAPIS = [{"name": "MME"}, {"name": "Windows DirectSound"}, {"name": "Windows WASAPI"}]


class DeviceTests(unittest.TestCase):
    def test_finds_an_output_by_part_of_its_name_preferring_wasapi(self):
        self.assertEqual(qw.find_output_device("VG27AQL1A", DEVICES, HOSTAPIS), 2)
        self.assertEqual(qw.find_output_device("movo", DEVICES, HOSTAPIS), 3)  # not the mic
        self.assertIsNone(qw.find_output_device("Realtek", DEVICES, HOSTAPIS))

    def test_falls_back_to_another_host_api(self):
        mme_only = [DEVICES[0]]
        self.assertEqual(qw.find_output_device("VG27AQL1A", mme_only, HOSTAPIS), 0)

    def test_named_alarm_plays_siren_and_speech_on_that_device(self):
        played = []
        alarm = qw.PcAlarm.for_device(
            "VG27AQL1A", threaded=False, endpoint=FakeEndpoint(),
            device_player=lambda wav, name: played.append((name, wav[:4])),
            synthesizer=lambda text: b"RIFFspeech:" + text.encode())
        alarm(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual([name for name, _ in played], ["VG27AQL1A"] * 4)
        self.assertTrue(all(head == b"RIFF" for _, head in played))

    def test_a_missing_device_falls_back_to_the_windows_default(self):
        default = []

        def missing(_wav, name):
            raise LookupError(name)
        alarm = qw.PcAlarm.for_device(
            "Gone", threaded=False, device_player=missing, synthesizer=lambda t: b"RIFF",
            endpoint=FakeEndpoint(found=False),
            default_player=lambda wav: default.append("siren"),
            default_speaker=lambda text: default.append("say"))
        alarm(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual(default, ["siren", "say", "siren", "say"])

    def test_no_device_name_means_the_windows_default(self):
        alarm = qw.PcAlarm.for_device(None, threaded=False, endpoint=FakeEndpoint())
        self.assertIs(alarm.player, qw.play_wav_windows)
        self.assertIs(alarm.speaker, qw.speak_windows)

    def test_speech_is_rendered_to_a_wav_with_the_text_on_stdin(self):
        calls = []

        def run(args, **kwargs):
            calls.append((args, kwargs))
            with open(kwargs["env"]["QUAKE_ALARM_WAV"], "wb") as out:
                out.write(b"RIFF-fake")
        data = qw.speech_wav_windows('near "Bad\' Place"', runner=run)
        self.assertEqual(data, b"RIFF-fake")
        args, kwargs = calls[0]
        self.assertNotIn("Bad", " ".join(args))
        self.assertEqual(kwargs["input"], 'near "Bad\' Place"')
        import os
        self.assertFalse(os.path.exists(kwargs["env"]["QUAKE_ALARM_WAV"]))  # cleaned up


# ---------------------------------------------------------------- night wake

class WakingPanel(ActivatingPanel):
    def __init__(self, power=False, brightness=1, fail_restore=False):
        super().__init__()
        self.display = {"power": power, "brightness": brightness}
        self.writes = []
        self.activation_kwargs = []
        self.fail_restore = fail_restore

    def read_json(self, path, *, operation=None):
        assert path == "/api/v1/display"
        return dict(self.display)

    def set_power(self, on):
        if self.fail_restore and not on:
            raise OSError("panel unreachable")
        self.writes.append(("power", on))
        self.display["power"] = on

    def set_brightness(self, level):
        self.writes.append(("brightness", level))
        self.display["brightness"] = level

    def activate_app(self, name, **kwargs):
        self.activation_kwargs.append(kwargs)
        return super().activate_app(name, **kwargs)


class NightWakeTests(unittest.TestCase):
    def controller(self, panel, quakes, wake=True):
        clock = FakeClock(NOW_MS / 1000)
        cfg = qw.QuakeWatchConfig(wake_panel=wake)
        c = qw.QuakeWatchController(panel, cfg, fetcher=lambda _cfg: quakes, clock=clock,
                                    forecast_fetcher=lambda _id: None, alarm=AlarmSpy())
        return c, clock

    def test_a_dangerous_quake_lights_a_dark_panel_then_puts_it_back(self):
        panel = WakingPanel(power=False, brightness=1)
        c, clock = self.controller(panel, [quake(6.8, 1, "big", **ONTARIO)])
        c.tick()
        self.assertEqual(panel.writes, [("power", True), ("brightness", qw.WAKE_BRIGHTNESS)])
        self.assertIn({"ignore_quiet_hours": True}, panel.activation_kwargs)
        clock.advance(qw.WAKE_SECONDS - 1)
        c.tick()
        self.assertEqual(len(panel.writes), 2)            # still awake
        clock.advance(2)
        c.tick()
        self.assertEqual(panel.writes[2:], [("brightness", 1), ("power", False)])
        self.assertEqual(panel.display, {"power": False, "brightness": 1})

    def test_a_lit_panel_is_only_brought_forward_and_left_on(self):
        panel = WakingPanel(power=True, brightness=45)
        c, clock = self.controller(panel, [quake(6.8, 1, "big", **ONTARIO)])
        c.tick()
        clock.advance(qw.WAKE_SECONDS + 1)
        c.tick()
        self.assertEqual(panel.writes, [])
        self.assertIn({"ignore_quiet_hours": True}, panel.activation_kwargs)

    def test_felt_but_not_dangerous_never_wakes_the_panel(self):
        panel = WakingPanel(power=False)
        c, _ = self.controller(panel, [swarm(5.01, 1, "m5")])
        c.tick()
        self.assertEqual(panel.writes, [])
        self.assertNotIn({"ignore_quiet_hours": True}, panel.activation_kwargs)

    def test_the_switch_turns_the_wake_off(self):
        panel = WakingPanel(power=False)
        c, _ = self.controller(panel, [quake(6.8, 1, "big", **ONTARIO)], wake=False)
        c.tick()
        self.assertEqual(panel.writes, [])

    def test_a_second_dangerous_quake_extends_the_wake_without_losing_the_restore(self):
        quakes = [quake(6.8, 1, "big", **ONTARIO)]
        panel = WakingPanel(power=False, brightness=1)
        c, clock = self.controller(panel, quakes)
        c.tick()
        clock.advance(60)
        quakes.append(quake(6.9, 0, "bigger", lat=34.02, lon=-117.62))
        c.tick()
        clock.advance(60)
        c.tick()
        self.assertEqual(panel.display["power"], True)    # 60 s after the second: still awake
        clock.advance(qw.WAKE_SECONDS)
        c.tick()
        self.assertEqual(panel.display, {"power": False, "brightness": 1})

    def test_a_failed_restore_is_retried(self):
        panel = WakingPanel(power=False, brightness=1, fail_restore=True)
        c, clock = self.controller(panel, [quake(6.8, 1, "big", **ONTARIO)])
        c.tick()
        clock.advance(qw.WAKE_SECONDS + 1)
        c.tick()
        self.assertTrue(panel.display["power"])
        panel.fail_restore = False
        clock.advance(5)
        c.tick()
        self.assertFalse(panel.display["power"])

    def test_a_panel_without_display_control_still_gets_the_alert(self):
        c, _ = self.controller(ActivatingPanel(), [quake(6.8, 1, "big", **ONTARIO)])
        self.assertEqual(c.tick().event_id, "big")


# ---------------------------------------------------------------- forced audible
# 2026-11-28: the alarm played into a muted monitor.  At the user's request
# it now unmutes its speaker and raises it to at least 80%, then puts both back.

class FakeEndpoint:
    def __init__(self, volume=0.48, muted=True, found=True, fail_on=None):
        self.state = {"volume": volume, "muted": muted}
        self.found = found
        self.fail_on = fail_on
        self.calls = []

    def __call__(self, device, action, level=0.0, muted=False):
        self.calls.append((device, action, round(level, 3), muted))
        if action == self.fail_on:
            raise RuntimeError("audio service unavailable")
        if not self.found:
            return {"found": False}
        before = dict(self.state, found=True, name="VG27AQL1A (NVIDIA High Definition Audio)")
        if action == "raise":
            self.state = {"volume": max(self.state["volume"], level), "muted": False}
        elif action == "set":
            self.state = {"volume": level, "muted": muted}
        return before


class AudibleTests(unittest.TestCase):
    def alarm(self, endpoint, events, **kwargs):
        return qw.PcAlarm.for_device(
            "VG27AQL1A", threaded=False, endpoint=endpoint,
            device_player=lambda wav, name: events.append(("play", dict(endpoint.state))),
            synthesizer=lambda text: b"RIFF", **kwargs)

    def test_unmutes_and_raises_for_the_alarm_then_puts_it_back(self):
        endpoint, events = FakeEndpoint(volume=0.48, muted=True), []
        self.alarm(endpoint, events)(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertTrue(all(state == {"volume": qw.ALARM_MIN_VOLUME, "muted": False}
                            for _, state in events))
        self.assertEqual(endpoint.calls[0], ("VG27AQL1A", "raise", qw.ALARM_MIN_VOLUME, False))
        self.assertEqual(endpoint.calls[-1], ("VG27AQL1A", "set", 0.48, True))
        self.assertEqual(endpoint.state, {"volume": 0.48, "muted": True})

    def test_a_loud_unmuted_speaker_is_left_alone(self):
        endpoint, events = FakeEndpoint(volume=0.95, muted=False), []
        self.alarm(endpoint, events)(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual([c[1] for c in endpoint.calls], ["raise"])   # nothing to restore
        self.assertEqual(endpoint.state, {"volume": 0.95, "muted": False})

    def test_the_speaker_is_restored_even_when_playback_fails(self):
        endpoint = FakeEndpoint(volume=0.2, muted=True)

        def broken(_wav, _name):
            raise OSError("device busy")
        alarm = qw.PcAlarm.for_device("VG27AQL1A", threaded=False, endpoint=endpoint,
                                      device_player=broken, synthesizer=lambda t: b"RIFF")
        alarm(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual(endpoint.state, {"volume": 0.2, "muted": True})

    def test_a_volume_control_failure_still_lets_the_alarm_play(self):
        endpoint, events = FakeEndpoint(fail_on="raise"), []
        self.alarm(endpoint, events)(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual(len(events), 4)

    def test_the_switch_leaves_the_speaker_untouched(self):
        endpoint, events = FakeEndpoint(volume=0.2, muted=True), []
        self.alarm(endpoint, events, force_audible=False)(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual(endpoint.calls, [])

    def test_the_windows_default_output_is_raised_when_no_device_is_named(self):
        endpoint = FakeEndpoint()
        alarm = qw.PcAlarm.for_device(None, threaded=False, endpoint=endpoint,
                                      default_player=lambda wav: None,
                                      default_speaker=lambda text: None)
        alarm(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual(endpoint.calls[0][:2], (None, "raise"))
        self.assertEqual(endpoint.calls[-1][:2], (None, "set"))

    def test_endpoint_parameters_travel_in_the_environment(self):
        calls = []

        class Done:
            returncode, stdout, stderr = 0, 'noise\n{"found": true, "volume": 0.48, "muted": true}\n', ""

        def run(args, **kwargs):
            calls.append((args, kwargs))
            return Done()
        state = qw.audio_endpoint("VG27AQL1A", "raise", 0.8, runner=run)
        self.assertEqual(state, {"found": True, "volume": 0.48, "muted": True})
        args, kwargs = calls[0]
        self.assertIn("-EncodedCommand", args)
        self.assertNotIn("VG27AQL1A", " ".join(args))
        env = kwargs["env"]
        self.assertEqual((env["QUAKE_AUDIO_DEVICE"], env["QUAKE_AUDIO_ACTION"], env["QUAKE_AUDIO_LEVEL"]),
                         ("VG27AQL1A", "raise", "0.800"))

    def test_an_endpoint_error_is_raised_not_swallowed(self):
        class Failed:
            returncode, stdout, stderr = 1, "", "Add-Type failed"
        with self.assertRaises(RuntimeError):
            qw.audio_endpoint("VG27AQL1A", "read", runner=lambda *a, **k: Failed())



class NoRealAudioInTests(unittest.TestCase):
    def test_the_suite_cannot_reach_the_speakers_or_the_volume(self):
        import os
        os.environ.setdefault(qw.NO_AUDIO_ENV, "1")  # also when run without conftest
        for call in (lambda: qw.play_wav_windows(b"RIFF"),
                     lambda: qw.play_wav_on_device(b"RIFF", "VG27AQL1A"),
                     lambda: qw.speak_windows("x"),
                     lambda: qw.speech_wav_windows("x"),
                     lambda: qw.audio_endpoint("VG27AQL1A", "read")):
            with self.assertRaises(RuntimeError):
                call()


# ---------------------------------------------------------------- recorded alarm
# 2026-11-28: the user chose a real recording, BigSoundBank "Evacuation alarm #2"
# (CC0), over the synthesized tones.

class RecordedSoundTests(unittest.TestCase):
    def test_the_recording_ships_with_the_code_and_is_a_short_clean_wav(self):
        import io
        import wave
        data = qw.alarm_sound_wav()
        self.assertEqual(data[:4], b"RIFF")
        with wave.open(io.BytesIO(data)) as w:
            seconds = w.getnframes() / w.getframerate()
            self.assertEqual((w.getnchannels(), w.getsampwidth()), (1, 2))
        self.assertTrue(5.0 <= seconds <= 6.0, seconds)
        self.assertNotEqual(data, qw.siren_wav())

    def test_the_recording_is_credited(self):
        credits = (qw.ALARM_SOUND_PATH.parent / "CREDITS.md").read_text(encoding="utf-8")
        self.assertIn(qw.ALARM_SOUND_PATH.name, credits)
        self.assertIn("CC0", credits)
        self.assertIn("bigsoundbank.com", credits)

    def test_a_missing_or_broken_recording_falls_back_to_the_siren(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "gone.wav"
            self.assertEqual(qw.alarm_sound_wav(missing), qw.siren_wav())
            broken = Path(folder) / "broken.wav"
            broken.write_bytes(b"<!DOCTYPE html>")
            self.assertEqual(qw.alarm_sound_wav(broken), qw.siren_wav())

    def test_the_alarm_plays_the_recording(self):
        played = []
        alarm = qw.PcAlarm(player=played.append, speaker=lambda text: None, threaded=False)
        alarm(quake(6.8, 1, "big", **ONTARIO), "Hello")
        self.assertEqual(played, [qw.alarm_sound_wav()] * 2)


if __name__ == "__main__":
    unittest.main()
