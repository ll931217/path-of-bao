import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from client import detect_game_dir, install
from progress import load_state, save_state


class ClientTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = (
            self.root / "drive_c/users/steamuser/Documents/My Games/Path of Exile 2"
        )
        self.game.mkdir(parents=True)
        self.build = self.root / "Guide.build"
        self.build.write_text('{"name":"Guide","passives":["str1"]}')
        self.loot = self.root / "Loot.filter"
        self.loot.write_bytes(b"\xef\xbb\xbf# Test\r\nShow\r\n")

    def test_detect_lutris(self) -> None:
        configs = self.root / "lutris/games"
        configs.mkdir(parents=True)
        (configs / "path-of-exile-2-123.yml").write_text(
            f"game:\n  prefix: {self.root}\n"
        )
        with patch.dict(os.environ, HOME=str(self.root), XDG_DATA_HOME=str(self.root)):
            self.assertIsNone(detect_game_dir())
            (self.game / "poe2_production_Config.ini").touch()
            self.assertEqual(detect_game_dir(), self.game)

    def test_install_and_no_overwrite(self) -> None:
        for source, folder in [
            (self.build, self.game / "BuildPlanner"),
            (self.loot, self.game),
        ]:
            original = source.read_bytes()
            target = install(source, self.game)
            self.assertEqual(target, folder / source.name)
            source.write_bytes(original + b"\n")
            with self.assertRaises(FileExistsError):
                install(source, self.game)
            self.assertEqual(target.read_bytes(), original)

    def test_invalid_input(self) -> None:
        for source in [self.build, self.loot, self.root / "file.exe"]:
            source.write_text("unrelated content")
            with self.assertRaises(ValueError):
                install(source, self.game)
        self.assertEqual(list(self.game.iterdir()), [])

    def test_no_symlink_escape(self) -> None:
        (self.game / "BuildPlanner").symlink_to(self.root)
        with self.assertRaises(ValueError):
            install(self.build, self.game)

    def test_state_replacement_and_permissions(self) -> None:
        with patch.dict(os.environ, XDG_STATE_HOME=str(self.root)):
            self.assertEqual(load_state(), {})
            save_state({"build": "中文"})
            self.assertEqual(load_state(), {"build": "中文"})
            save_state({"index": 2})
            self.assertEqual(load_state(), {"index": 2})
            state = self.root / "path-of-bao/state.json"
            self.assertEqual(state.stat().st_mode & 0o777, 0o600)
            state.write_text("broken")
            self.assertEqual(load_state(), {})
