"""Tests for the read-only panel snapshot utility."""

from __future__ import annotations

import base64
import hashlib
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import panel_snapshot as snapshot


class FakeResponse:
    def __init__(self, *, body=None, content: bytes = b"", status: int = 200):
        self._body = body
        self.content = content
        self.status_code = status

    def json(self):
        return self._body

    def raise_for_status(self) -> None:
        if not 200 <= self.status_code < 300:
            raise RuntimeError(f"HTTP {self.status_code}")


def responses(
    *,
    final_uptime: int = 102,
    empty_script: bool = False,
    script_name: str = "moon",
    meta_version: str | None = "3.2",
):
    values = []
    for filename in snapshot.JSON_SURFACES:
        if filename == "device.json":
            body = {
                "uptimeSeconds": 100,
                "uid": "device-one",
                "version": "1.1.0",
            }
        elif filename == "apps.json":
            body = [
                {"name": "Time", "present": True, "origin": "builtin"},
                {
                    "name": script_name,
                    "present": True,
                    "origin": "script",
                    **({"meta": {"version": meta_version}} if meta_version else {}),
                },
                {"name": "missing", "present": False, "origin": "script"},
            ]
        else:
            body = {"surface": filename}
        values.append(FakeResponse(body=body))
    values.append(FakeResponse(content=b"" if empty_script else b"return Moon()\n"))
    values.append(FakeResponse(body={"uptimeSeconds": final_uptime, "uid": "device-one"}))
    return values


class PanelSnapshotTests(unittest.TestCase):
    def test_capture_is_complete_byte_exact_and_read_only(self) -> None:
        session = Mock()
        session.get.side_effect = responses()
        with tempfile.TemporaryDirectory() as folder:
            destination = snapshot.capture_snapshot(
                base_url="http://panel",
                output_root=Path(folder),
                session=session,
                now=datetime(2026, 8, 23, 20, 0, tzinfo=timezone.utc),
            )
            manifest = json.loads(
                (destination / "manifest.json").read_text(encoding="utf-8")
            )
            self.assertFalse(destination.name.endswith(".partial"))
            source = b"return Moon()\n"
            self.assertTrue(manifest["complete"])
            self.assertTrue(manifest["readOnlyCapture"])
            self.assertEqual(manifest["uptimeSeconds"], {"before": 100, "after": 102})
            self.assertEqual(set(manifest["exactScriptBackups"]), {"moon"})
            self.assertEqual((destination / "moon.ax").read_bytes(), source)
            self.assertEqual(
                base64.b64decode((destination / "moon.ax.b64").read_bytes()), source
            )
            self.assertEqual(
                manifest["exactScriptBackups"]["moon"]["sha256"],
                hashlib.sha256(source).hexdigest(),
            )
            self.assertEqual(session.put.call_count, 0)
            self.assertEqual(session.post.call_count, 0)
            self.assertEqual(session.patch.call_count, 0)
            self.assertEqual(session.delete.call_count, 0)

    def test_an_unreadable_script_falls_back_to_the_tracked_source(self) -> None:
        """A large script cannot be read back, so the repo supplies the bytes.

        Measured 2026-08-23 with 22,516 bytes in the largest free block, so this
        is a response-size ceiling rather than heap pressure and no maintenance
        window lifts it: nightkeeper (4,185 B) and nowplaying (7,348 B) read
        fine, sunset (9,967 B) and moon (10,574 B) fail. minify() is
        deterministic and was verified to reproduce the installed bytes with an
        exact SHA-256 match for both readable scripts, so the repository is a
        genuine byte-exact rollback source rather than an approximation.
        """
        session = Mock()
        session.get.side_effect = responses(empty_script=True)
        with tempfile.TemporaryDirectory() as folder:
            destination = snapshot.capture_snapshot(
                output_root=Path(folder),
                session=session,
                now=datetime(2026, 8, 23, 20, 1, tzinfo=timezone.utc),
            )
            manifest = json.loads((destination / "manifest.json").read_text("utf-8"))
            entry = manifest["exactScriptBackups"]["moon"]
            self.assertEqual(entry["provenance"], "repository")
            self.assertIn("zero bytes", entry["note"])
            self.assertGreater(entry["bytes"], 0)
            # Derived bytes must match what an install would actually write.
            from weather.minify_ax import minify

            expected = minify(
                (Path(snapshot.__file__).resolve().parent / "weather" / "moon-panel-v3.2.ax")
                .read_text(encoding="utf-8")
            ).encode("utf-8")
            self.assertEqual(entry["sha256"], hashlib.sha256(expected).hexdigest())
            self.assertEqual(entry["metaVersion"], "3.2")
            self.assertEqual(entry["sourceVersion"], "3.2")

    def _assert_fallback_refused(self, meta_version, message: str) -> None:
        session = Mock()
        session.get.side_effect = responses(empty_script=True, meta_version=meta_version)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(snapshot.SnapshotError, message):
                snapshot.capture_snapshot(
                    output_root=Path(folder),
                    session=session,
                    now=datetime(2026, 12, 15, 5, 0, tzinfo=timezone.utc),
                )
            self.assertEqual(list(Path(folder).glob("panel-snapshot-*[0-9]")), [])
            partials = list(Path(folder).glob("*.partial"))
            self.assertEqual(len(partials), 1)
            self.assertFalse((partials[0] / "manifest.json").exists())

    def test_a_fallback_on_a_different_version_fails_the_snapshot(self) -> None:
        """A rebuilt Moon 2.6 must not stand in for an installed Moon 2.5."""
        self._assert_fallback_refused("2.6", "version 3.2 while the panel runs 2.6")

    def test_a_fallback_without_a_panel_version_fails_the_snapshot(self) -> None:
        self._assert_fallback_refused(None, "cannot be proved to match")

    def test_every_mapped_source_exists_and_is_versioned(self) -> None:
        root = Path(snapshot.__file__).resolve().parent
        for name, relative in snapshot.REPOSITORY_SOURCES.items():
            if name == "sunset":
                continue  # off the panel since 2026-10-04; kept for rollback only
            with self.subTest(name=name):
                path = root / relative
                self.assertTrue(path.is_file(), relative)
                meta = snapshot.parse_header(path.read_text(encoding="utf-8"))
                self.assertIn("name", meta)
                self.assertIn("version", meta)

    def test_every_mapped_root_script_is_packaged(self) -> None:
        """A wheel without the running script cannot rebuild its rollback."""
        packaged = (Path(snapshot.__file__).resolve().parent / "setup.py").read_text(encoding="utf-8")
        for relative in snapshot.REPOSITORY_SOURCES.values():
            if "/" not in relative:
                with self.subTest(source=relative):
                    self.assertIn(f'"{relative}"', packaged)

    def test_now_playing_default_template_is_the_snapshot_source(self) -> None:
        """The media worker's fallback template and the rollback source agree."""
        import now_playing_push

        mapped = Path(snapshot.__file__).resolve().parent / snapshot.REPOSITORY_SOURCES["nowplaying"]
        self.assertEqual(now_playing_push.SCRIPT_TEMPLATE_PATH.resolve(), mapped.resolve())

    def test_rebuilt_sources_match_the_installed_bytes(self) -> None:
        """Sizes and hashes of the uploads recorded for Moon 3.2 and Ocean 5.6."""
        installed = {
            "moon": (10_926, "7392c226"),
            "ocean": (14_361, "e3584f9a"),
            "nightkeeper": (2_685, None),
        }
        for name, (size, prefix) in installed.items():
            with self.subTest(name=name):
                derived = snapshot._derive_from_repository(name)
                self.assertIsNotNone(derived)
                self.assertEqual(len(derived), size)
                if prefix:
                    self.assertTrue(hashlib.sha256(derived).hexdigest().startswith(prefix))

    def test_an_unknown_script_is_a_real_gap_not_a_guess(self) -> None:
        """No repository origin means the snapshot must fail loudly.

        Silently filling a gap with something plausible would turn an
        incomplete rollback set into one that looks complete.
        """
        session = Mock()
        session.get.side_effect = responses(empty_script=True, script_name="mystery")
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(snapshot.SnapshotError, "repository source"):
                snapshot.capture_snapshot(
                    output_root=Path(folder),
                    session=session,
                    now=datetime(2026, 8, 23, 20, 1, tzinfo=timezone.utc),
                )
            partials = list(Path(folder).glob("*.partial"))
            self.assertEqual(len(partials), 1)
            self.assertFalse((partials[0] / "manifest.json").exists())

    def test_uptime_rollback_is_rejected(self) -> None:
        session = Mock()
        session.get.side_effect = responses(final_uptime=4)
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(snapshot.SnapshotError, "rebooted during snapshot"):
                snapshot.capture_snapshot(
                    output_root=Path(folder),
                    session=session,
                    now=datetime(2026, 8, 23, 20, 2, tzinfo=timezone.utc),
                )

    def test_unsafe_script_name_is_rejected_before_path_construction(self) -> None:
        values = responses()
        values[4] = FakeResponse(
            body=[{"name": "../moon", "present": True, "origin": "script"}]
        )
        session = Mock()
        session.get.side_effect = values
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(snapshot.SnapshotError, "unsafe"):
                snapshot.capture_snapshot(
                    output_root=Path(folder),
                    session=session,
                    now=datetime(2026, 8, 23, 20, 3, tzinfo=timezone.utc),
                )


if __name__ == "__main__":
    unittest.main()
