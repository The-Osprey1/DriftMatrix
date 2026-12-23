"""A slow sender must notice that a reboot took its page away."""
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

import service_runtime as runtime
from weather import aqi_brief_push as aqi
from weather import weather_brief_push as weather


class Stop:
    """A stop event whose waits advance a fake clock."""
    def __init__(self, stop_after=None):
        self.now, self.stop_after = 0.0, stop_after

    def is_set(self):
        return self.stop_after is not None and self.now >= self.stop_after

    def wait(self, seconds):
        self.now += seconds
        return self.is_set()


def run_wait(stop, uptime_at, seconds=900):
    probe = Mock(side_effect=lambda: uptime_at(stop.now))
    found = runtime.wait_while_page_lives(stop, seconds, probe, clock=lambda: stop.now)
    return found, probe


def sample(uptime):
    return SimpleNamespace(uptime_seconds=int(uptime))


def test_a_quiet_wait_lasts_the_whole_refresh():
    stop = Stop()
    lost, probe = run_wait(stop, lambda now: sample(5000 + now))
    assert not lost and stop.now == pytest.approx(900)
    assert probe.call_count < 900 / 30


def test_a_reboot_ends_the_wait_within_one_probe():
    stop = Stop()
    lost, _ = run_wait(stop, lambda now: sample(5000 + now if now < 100 else now - 100))
    assert lost and stop.now <= 130


def test_a_page_pushed_just_after_a_boot_is_not_mistaken_for_lost():
    lost, _ = run_wait(Stop(), lambda now: sample(now + 1))
    assert not lost


def test_an_unreachable_panel_is_not_a_reboot_until_it_answers():
    stop = Stop()
    lost, _ = run_wait(stop, lambda now: None if now < 300 else sample(now - 290))
    assert lost and 300 <= stop.now <= 330


def test_stop_ends_the_wait_without_another_probe():
    stop = Stop(stop_after=30)
    lost, probe = run_wait(stop, lambda now: sample(0))
    assert not lost and stop.now == 30
    probe.assert_not_called()


@pytest.mark.parametrize("module, fetch", [(aqi, "fetch_air_quality"), (weather, "fetch_weather")])
def test_senders_push_again_soon_after_a_reboot(module, fetch):
    if module is aqi:
        from weather.test_aqi_brief_push import snapshot
        data = snapshot()
    else:
        from weather.test_weather_brief_push import NOW, open_meteo_payload
        data = module.parse_weather(open_meteo_payload(), now=NOW)
    stop, pushes = Stop(stop_after=400), []

    def health(*_args, **_kwargs):
        booted = stop.now - 100
        return module.PanelHealth(int(booted if booted >= 0 else 5000 + stop.now), "software")

    with patch.object(module, fetch, return_value=data), \
            patch.object(module, "read_panel_health", side_effect=health), \
            patch.object(module, "push_payload", side_effect=lambda *a, **k: pushes.append(stop.now)), \
            patch.object(module.time, "monotonic", side_effect=lambda: stop.now):
        module.run(stop_event=stop, refresh_seconds=900)
    assert len(pushes) == 2 and 100 < pushes[1] <= 130
