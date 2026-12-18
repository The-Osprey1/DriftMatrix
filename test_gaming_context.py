"""Game Mode and PC Stats share a local timestamp, never a panel request."""
import json
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import config_loader
import game_mode as game
import gaming_context
import pc_stats_push as pc
from runtime_paths import data_directory
from service_runtime import scope_directory
from test_new_app_support import FakeClock, SpyPanel
from test_worker_lifecycle import StopOnWait


PANEL = "http://192.0.2.45"
PROCESS = game.ProcessInfo(112, r"D:\steamapps\common\Sample\sample.exe", 900_000, 2 * 1024**3)


def test_marker_is_local_private_short_lived_and_panel_scoped(tmp_path):
    with data_directory(tmp_path):
        assert not gaming_context.is_gaming(PANEL, now=100)
        gaming_context.publish(PANEL + ":80/", pushed_at=100)
        assert gaming_context.is_gaming(PANEL, now=100)
        assert not gaming_context.is_gaming("http://192.0.2.46", now=101)
        assert not gaming_context.is_gaming(PANEL, now=99)
        assert not gaming_context.is_gaming(PANEL, now=100 + gaming_context.FRESH_SECONDS)
        with data_directory(tmp_path / "other"):
            assert not gaming_context.is_gaming(PANEL, now=100)
        path = scope_directory(PANEL, tmp_path) / "gaming.json"
        assert json.loads(path.read_text()) == 100
        for bad in ("", "true", "NaN", "null", "{}", '"100"', "1e999"):
            path.write_text(bad)
            assert not gaming_context.is_gaming(PANEL, now=100)


def test_game_refreshes_steady_temperature_less_often_and_clears_on_exit(tmp_path):
    panel, clock = SpyPanel(), FakeClock()
    running = [PROCESS]
    gpu = Mock(side_effect=[game.GpuReading(65, load) for load in (70, 76, 90, 98)])
    controller = game.GameModeController(panel, panel_url=PANEL, processes=lambda: running,
                                         gpu=gpu, clock=clock)
    with data_directory(tmp_path):
        for count in (1, 1, 1, 2):
            controller.tick()
            assert len(panel.pushes) == count
            assert controller.is_gaming()
            assert gaming_context.is_gaming(PANEL, now=clock.time())
            clock.advance(5)
        assert gpu.call_count == 4
        assert gaming_context.is_gaming(PANEL, now=clock.time() + 10)
        for _, payload in panel.pushes + panel.safety:
            assert payload["durationMs"] == 6_000
            assert payload["lifetimeMs"] == 30_000
        running.clear()
        controller.tick()
        assert panel.deletes == ["game0"]
        assert not controller.is_gaming()
        assert not gaming_context.is_gaming(PANEL, now=clock.time())


def test_temperature_changes_keep_normal_cadence_and_severity_or_sensor_changes_do_not_wait():
    panel, clock = SpyPanel(), FakeClock()
    readings = iter([game.GpuReading(t, 92) if t else None for t in (80, 81, 82, 85, None, 86, 86)])
    controller = game.GameModeController(panel, processes=lambda: [PROCESS],
                                         gpu=lambda: next(readings), clock=clock)
    for count in (1, 1, 2, 3, 4, 5):
        controller.tick()
        assert len(panel.pushes) == count
        clock.advance(5)
    panel.reboot_generation = 1
    controller.tick()
    assert len(panel.pushes) == 6
    assert panel.pushes[-1][1] == game.build_payload(game.GpuReading(86, 92), 0)


def test_failed_push_does_not_start_or_renew_gaming(tmp_path):
    panel, clock = SpyPanel(), FakeClock()
    panel.push_app = Mock(side_effect=[OSError(), None, OSError()])
    controller = game.GameModeController(panel, panel_url=PANEL, processes=lambda: [PROCESS],
                                         gpu=lambda: game.GpuReading(65, 95), clock=clock)
    with data_directory(tmp_path):
        for delay, expected in ((0, False), (5, True), (gaming_context.FRESH_SECONDS, False)):
            clock.advance(delay)
            controller.tick()
            assert controller.is_gaming() is expected
            assert gaming_context.is_gaming(PANEL, now=clock.time()) is expected


def run_pc(tmp_path, monkeypatch, *, cpu=0, ram=0, gpu=99, hub=True, enabled=True,
           cue=False, on_sample=None, ticks=2):
    document = config_loader.example_document()
    document["panel"]["url"] = PANEL
    document["runtime"]["data_dir"] = str(tmp_path)
    document["services"]["hub"] = {"enabled": hub, "options": {"game_mode": {"enabled": enabled}}}
    document["services"]["pc_stats"] = {"enabled": True, "options": {}}
    config = config_loader.config_from_mapping(document, source_path=tmp_path / "config.json")
    writes = []
    activate = Mock(return_value=None)

    def sync(metrics, labels, **kwargs):
        names = tuple(name for name, value in metrics)
        writes.append(names)
        return names, None

    def sample():
        if on_sample:
            on_sample()
        return cpu, ram() if callable(ram) else ram

    monkeypatch.setattr(pc, "read_stats", sample)
    monkeypatch.setattr(pc, "sample_gpu", lambda: SimpleNamespace(value=gpu))
    monkeypatch.setattr(pc, "psutil", SimpleNamespace(
        cpu_percent=lambda **kwargs: 0, net_io_counters=lambda: SimpleNamespace(bytes_recv=0)))
    monkeypatch.setattr(pc, "sync_panel", sync)
    monkeypatch.setattr(pc, "read_panel_health", lambda **kwargs: None)
    monkeypatch.setattr(pc, "is_quiet_time", lambda **kwargs: False)
    monkeypatch.setattr(pc, "activate_app", activate)
    monkeypatch.setattr(pc.display_policy, "yield_to_cue", lambda url: cue)
    assert pc.run_worker(config, StopOnWait(ticks)) == 0
    return writes, activate.call_count


@pytest.mark.parametrize(("options", "pages", "activations"), [
    ({}, [()], 0),
    ({"cpu": 90}, [(), ("CPU",)], 0),
    ({"cpu": 90, "ram": 91}, [(), ("RAM",)], 1),
    ({"hub": False}, [(), ("GPU",)], 1),
    ({"enabled": False}, [(), ("GPU",)], 1),
    ({"enabled": False, "cue": True}, [(), ("GPU",)], 0),
])
def test_pc_worker_uses_game_page_and_respects_other_alerts(tmp_path, monkeypatch, options, pages, activations):
    # Exit the hub's path context before starting the separately scoped worker.
    with data_directory(tmp_path):
        controller = game.GameModeController(SpyPanel(), panel_url=PANEL, processes=lambda: [PROCESS],
                                             gpu=lambda: game.GpuReading(86, 99))
        controller.tick()
    assert run_pc(tmp_path, monkeypatch, **options) == (pages, activations)


def test_gpu_page_yields_even_during_minimum_hold_then_resumes_without_redebouncing(tmp_path, monkeypatch):
    signal = iter([None, None, time.time(), time.time() - gaming_context.FRESH_SECONDS])
    writes, activations = run_pc(tmp_path, monkeypatch, ticks=4,
        on_sample=lambda: gaming_context.publish(PANEL, pushed_at=next(signal)))
    assert writes == [(), ("GPU",), (), ("GPU",)]
    assert activations == 1  # the normal cooldown still applies


def test_expected_gpu_load_does_not_cut_short_a_ram_alert(tmp_path, monkeypatch):
    with data_directory(tmp_path):
        gaming_context.publish(PANEL, pushed_at=time.time())
    samples = iter([92, 92, 40, 40])
    writes, activations = run_pc(tmp_path, monkeypatch, ticks=4, ram=lambda: next(samples))
    assert writes == [(), ("RAM",)]
    assert activations == 1


def test_network_reading_survives_expected_cpu_and_gpu_load():
    assert pc.gaming_metrics([("CPU", 90), ("GPU", 100), ("NET", 25)]) == [("NET", 25)]
