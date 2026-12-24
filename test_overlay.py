import base64
import os
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from progress import load_state
from session import Session
from test_guide import POB


class SessionTest(unittest.TestCase):
    def test_resume_by_stage_and_build(self) -> None:
        with TemporaryDirectory() as root, patch.dict(os.environ, XDG_STATE_HOME=root):
            state: dict = {"guides": []}
            session = Session(POB, state)
            session.navigate("Next")
            session.navigate("Return")
            session.navigate("Prior")
            self.assertFalse(session.done(0))
            session.navigate("Next")
            session.navigate("Left")
            session.navigate("Down")
            session.save()
            restored = Session(POB, load_state())
            self.assertEqual(restored.section, "Notes")
            self.assertEqual(restored.row, 1)
            restored.navigate("Right")
            self.assertEqual(restored.stage.title, "Maps")
            self.assertTrue(restored.done(0))
            other = Session(POB.replace("Shaman", "Titan"), state)
            self.assertFalse(other.checked)
            self.assertEqual(other.index, 0)


@unittest.skipUnless(
    os.getenv("BAO_TEST_X11") == "1", "Run in Xvfb with BAO_TEST_X11=1"
)
class OverlayTest(unittest.TestCase):
    def test_import_hud_and_install(self) -> None:
        from Xlib.ext import shape

        from overlay import Gdk, Gtk, Manager

        with TemporaryDirectory() as root, patch.dict(os.environ, XDG_STATE_HOME=root):
            manager = Manager()
            code = base64.urlsafe_b64encode(zlib.compress(POB.encode())).decode()
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(code[:6] + "\n" * 70000 + code[6:], -1)
            manager.code.emit("paste-clipboard")
            self.assertEqual(manager.title.get_text(), "Shaman · Level 88")
            manager.code.set_text(code)
            manager.code.emit("activate")
            self.assertEqual(manager.title.get_text(), "Shaman · Level 88")
            manager.show.clicked()
            hud = manager.hud
            self.assertTrue(hud.window.get_visible())
            self.assertFalse(hud.window.get_accept_focus())
            Gdk.Display.get_default().sync()
            window = hud.x.create_resource_object(
                "window", hud.window.get_window().get_xid()
            )
            self.assertTrue(window.get_attributes().override_redirect)
            self.assertEqual(
                len(window.shape_get_rectangles(shape.SK.Input).rectangles), 0
            )
            manager.action("Next")
            self.assertEqual(hud.title.get_text(), "Fire Storm")
            manager.action("Return")
            self.assertTrue(hud.title.get_text().startswith("✓"))
            manager.action("b")
            self.assertFalse(hud.window.get_visible())
            self.assertFalse(manager.load("not a PoB code"))
            self.assertEqual(load_state()["source"], code)
            game = Path(root) / "Path of Exile 2"
            game.mkdir()
            manager.use_path("folder", game)
            for name, text, folder in (
                ("test.filter", "Show\n", game),
                (
                    "test.build",
                    '{"name":"Act 1","passives":["test"]}',
                    game / "BuildPlanner",
                ),
            ):
                source = Path(root) / name
                source.write_text(text)
                manager.use_path("install", source)
                self.assertEqual((folder / name).read_text(), text)
            hud.x.close()
            hud.window.destroy()
            manager.window.hide()
