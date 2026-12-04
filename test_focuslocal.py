import unittest
from pathlib import Path

from focuslocal import control
from weather.berry_lite import BerryObject, Program


class Store(BerryObject):
    def __init__(self):
        self.data = {}
        self.writes = 0

    def get(self, key, default):
        return self.data.get(key, default)

    def set(self, key, value):
        self.writes += 1
        self.data[key] = value


class OfflineTimerTests(unittest.TestCase):
    program = Program(Path(__file__).with_name("focuslocal.ax").read_text(), real_type=float)

    def setUp(self):
        self.store = Store()
        self.now = 1796370000
        self.labels = []
        self.restart()

    def restart(self):
        self.app = self.program.run({
            "store": self.store, "type": lambda x: "int" if type(x) is int else "other",
            "epoch_ms": lambda: self.now * 1000, "clear": lambda: None,
            "rgb": lambda *a: 1, "line": lambda *a: None,
            "text": lambda x, y, label, ink: self.labels.append(label),
        })

    def request(self, url, body):
        if body is None:
            return self.store.data.copy()
        self.store.set("session", body["session"])
        self.restart()
        return {"ok": True, "error": None}

    def action(self, name):
        return control("http://panel", name, 25, request=self.request, now=lambda: self.now)

    def test_pc_disconnect_reboot_finish_and_overnight_expiry(self):
        self.action("start")
        self.now += 300
        self.restart()
        self.app.draw()
        self.assertEqual(self.labels[-1], "20:00")
        self.now += 1200
        self.app.draw()
        self.assertEqual(self.labels[-1], "DONE")
        self.now += 60
        self.assertFalse(self.app.should_show())
        self.now += 36000
        self.restart()
        self.assertFalse(self.app.should_show())
        self.assertEqual(self.store.writes, 1)

    def test_controls_share_one_state_across_reboot(self):
        self.action("start")
        self.now += 37
        self.assertTrue(self.app.on_button("select"))
        self.now += 7200
        self.restart()
        self.assertEqual(self.action("status"), "Paused with 1463 seconds remaining")
        self.action("resume")
        self.assertEqual(self.app.remaining(), 1463)
        self.assertFalse(self.app.on_button("left"))
        self.action("cancel")
        self.assertFalse(self.app.should_show())

    def test_phone_shortcut_is_consumed_once(self):
        self.request("panel", {"session": "start25"})
        self.now += 180
        self.restart()
        self.assertEqual(self.app.remaining(), 1320)
        self.now = -1
        self.request("panel", {"session": "start25"})
        self.assertEqual(self.store.data["session"], 0)

    def test_wait_for_clock_and_ignore_invalid_state(self):
        self.action("start")
        deadline = self.store.data["session"]
        self.now = -1
        self.restart()
        self.assertFalse(self.app.should_show())
        self.assertFalse(self.app.on_button("select"))
        self.now = deadline - 9
        self.app.draw()
        self.assertEqual(self.labels[-1], "0:09")
        self.store.data["session"] = "bad"
        self.restart()
        self.assertFalse(self.app.should_show())


if __name__ == "__main__":
    unittest.main()
