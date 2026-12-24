#!/usr/bin/env python3
"""Path of Bao — build manager and X11 overlay."""

import argparse
import sys
from pathlib import Path

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, Gtk, Pango

from client import detect_game_dir, install
from hud import Hud, box, label
from progress import load_state, save_state
from session import Session, fetch_tree

CSS = b"""
window.bao, .hud { background: #13191e; }
.bao label, .hud label { color: #ebe9e1; font: 15px "Inter", sans-serif; }
.bao button, .bao entry { background: #222c35; border: 1px solid #36444f; border-radius: 5px;
    box-shadow: none; text-shadow: none; color: #eee9dd; padding: 7px 11px; }
.bao button:hover, .bao row:hover { background: #30414a; }
.bao button.primary { background: #e4be80; border-color: #e4be80; }
.bao button.primary label { color: #161d21; font-weight: bold; }
.bao button:disabled label { color: #81888b; }
.bao .eyebrow, .hud .eyebrow { font: bold 12px "Inter"; color: #e7bd7e; letter-spacing: 1px; }
.bao .title, .hud .title { font: bold 21px "Inter"; color: #fff3da; }
.bao .muted, .hud .muted { color: #a5b6c1; font-size: 13px; }
.hud .hint { color: #bda786; font-size: 12px; }
.hud { padding: 17px; border: 1px solid #8b724b; border-top: 3px solid #dfb670; }
.hud viewport, .bao viewport, .bao list { background: transparent; }
.hud separator, .bao separator { background: #394049; min-height: 1px; }
.bao row { padding: 10px; border-bottom: 1px solid #26313b; }
.bao row:selected { background: #253d40; box-shadow: inset 3px 0 #71c3b0; }
.bao progressbar progress { background: #71c3b0; border: none; }
.bao progressbar trough { background: #30414a; border: none; }
.bao .status { color: #83d6bf; font-size: 13px; }
.bao .error { color: #ffad93; }
"""


def button(text, callback, primary=False):
    widget = Gtk.Button(label=text)
    if primary:
        widget.get_style_context().add_class("primary")
    widget.connect("clicked", lambda _: callback())
    return widget


def file_text(path: Path) -> str:
    with path.open("rb") as stream:
        data = stream.read(8388609)
    if len(data) > 8388608:
        raise ValueError("Build exceeds 8 MiB.")
    return data.decode("utf-8-sig")


class Manager:
    def __init__(self):
        self.state = load_state()
        self.session: Session | None = None
        self.hud = Hud(self.action)
        self.window = Gtk.Window(title="Path of Bao")
        self.window.set_default_size(800, 690)
        self.window.connect("destroy", Gtk.main_quit)
        self.window.get_style_context().add_class("bao")
        layout = box(True, 14)
        layout.set_border_width(24)
        self.window.add(layout)
        top = box()
        top.pack_start(
            label("◆   PATH OF BAO     /     BUILD GUIDE", "eyebrow"), True, True, 0
        )
        self.show = button("Show overlay", lambda: self.action("b"), True)
        self.show.set_sensitive(False)
        top.add(self.show)
        layout.add(top)
        inputs = box()
        self.code = Gtk.Entry()
        self.code.set_placeholder_text("Paste a Path of Building export code")
        self.code.connect("paste-clipboard", self.paste)
        self.code.connect("activate", lambda _: self.read_code())
        inputs.pack_start(self.code, True, True, 0)
        inputs.add(button("Import code", self.read_code))
        inputs.add(button("Open build…", lambda: self.choose("open")))
        layout.add(inputs)
        layout.add(Gtk.Separator())
        self.title = label("Choose a build to follow", "title")
        layout.add(self.title)
        self.controls = box()
        layout.add(self.controls)
        self.progress = Gtk.ProgressBar()
        layout.add(self.progress)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.rows = Gtk.ListBox()
        self.rows.connect("row-selected", self.selected)
        self.scroll.add(self.rows)
        layout.pack_start(self.scroll, True, True, 0)
        self.rows.set_placeholder(
            label(
                "Open a .build from BuildPlanner, a PoB XML file or a saved code.",
                "muted",
                True,
            )
        )
        layout.add(
            label(
                "CTRL + ALT     B  toggle     ↑↓  item     ←→  section     PgUp/Dn  stage     Enter  check",
                "muted",
                True,
            )
        )
        layout.add(Gtk.Separator())
        files = box()
        folder = self.state.get("game")
        if not isinstance(folder, str) or not folder:
            folder = detect_game_dir()
        self.game = Path(folder) if folder else None
        self.folder = label(style="muted")
        self.update_folder()
        files.add(button("Game folder…", lambda: self.choose("folder")))
        files.pack_start(self.folder, True, True, 0)
        files.add(button("Install .build / .filter…", lambda: self.choose("install")))
        layout.add(files)
        self.status = label(style="status", wrap=True)
        layout.add(self.status)
        self.window.show_all()

    def update_folder(self):
        self.folder.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        self.folder.set_text(
            str(self.game) if self.game else "Choose the game's My Games folder"
        )
        self.folder.set_tooltip_text(self.folder.get_text())

    def message(self, text: str, error=False):
        context = self.status.get_style_context()
        (context.add_class if error else context.remove_class)("error")
        self.status.set_text(text)

    def paste(self, entry):
        # Gtk.Entry silently cuts off long exports at 65534 bytes.
        text = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        if text and (len(text.encode()) >= 65534 or "\n" in text):
            entry.stop_emission_by_name("paste-clipboard")
            if self.load(text):
                entry.set_text("")

    def read_code(self):
        if self.load(self.code.get_text()):
            self.code.set_text("")

    def load(self, text: str) -> bool:
        try:
            self.session = Session(text, self.state)
        except (ValueError, OSError) as exc:
            self.message(str(exc), True)
            return False
        self.show.set_sensitive(True)
        self.title.set_text(self.session.guide.title)
        self.message(
            "Guide loaded. Check off entries as you go. Progress saves locally."
        )
        self.render()
        return True

    def choose(self, mode: str):
        folder = mode == "folder"
        dialog = Gtk.FileChooserDialog(
            title={
                "folder": "Select the Path of Exile settings folder",
                "open": "Open a local guide",
                "install": "Install into the selected game folder",
            }[mode],
            transient_for=self.window,
            action=Gtk.FileChooserAction.SELECT_FOLDER
            if folder
            else Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(
            "Cancel",
            Gtk.ResponseType.CANCEL,
            "Install" if mode == "install" else "Select",
            Gtk.ResponseType.OK,
        )
        if not folder:
            types = Gtk.FileFilter()
            types.set_name(
                "Builds and filters" if mode == "install" else "Build guides"
            )
            for ext in (
                ["build", "filter"] if mode == "install" else ["build", "xml", "txt"]
            ):
                types.add_pattern(f"*.{ext}")
                types.add_pattern(f"*.{ext.upper()}")
            dialog.add_filter(types)
        if self.game and mode != "install":
            start = self.game / "BuildPlanner" if not folder else self.game
            if start.is_dir():
                dialog.set_current_folder(str(start))
        result = dialog.run()
        name = dialog.get_filename()
        dialog.destroy()
        if result != Gtk.ResponseType.OK or not name:
            return
        self.use_path(mode, Path(name))

    def use_path(self, mode: str, path: Path):
        try:
            if mode == "folder":
                self.game = path
                self.state["game"] = str(path)
                self.update_folder()
                save_state(self.state)
                self.message("Game folder saved.")
            elif mode == "open":
                self.load(file_text(path))
            elif self.game:
                dest = install(path, self.game)
                hint = (
                    "Open Build Planner."
                    if dest.suffix.lower() == ".build"
                    else "Select the filter in game options."
                )
                self.message(f"Installed {dest.name}. {hint}")
            else:
                self.message("Choose the game's settings folder first.", True)
        except (OSError, ValueError) as exc:
            self.message(str(exc), True)

    def action(self, key: str):
        if not self.session:
            self.message("Import a guide first.", True)
            return
        if key in ("Up", "Down"):
            self.session.navigate(key)
            row = self.rows.get_row_at_index(self.session.row)
            self.rows.select_row(row)
            row.grab_focus()
            return
        if key == "b":
            try:
                self.hud.toggle(self.session)
                self.show.set_label(
                    "Hide overlay" if self.hud.window.get_visible() else "Show overlay"
                )
            except ValueError as exc:
                self.message(str(exc), True)
            return
        self.session.navigate(key)
        self.render()

    def selected(self, _, row):
        if row and self.session:
            self.session.focus(row.get_index())
            self.sync()

    def check(self, index: int):
        if self.session:
            self.session.focus(index)
            self.action("Return")

    def switch(self, section: str, index=None):
        if self.session:
            self.session.select(section, index)
            self.render()

    def sync(self):
        if self.session:
            if self.hud.window.get_visible():
                self.hud.refresh(self.session)
            try:
                self.session.save()
            except OSError as exc:
                self.message(f"Couldn't save progress. {exc}", True)

    def render(self):
        session = self.session
        if not session:
            return
        for container in (self.controls, self.rows):
            for child in container.get_children():
                container.remove(child)
        for name in session.sections:
            self.controls.add(
                button(name, lambda n=name: self.switch(n), name == session.section)
            )
        stage = Gtk.ComboBoxText()
        for item in session.guide.sections[session.section]:
            stage.append_text(item.title[:50])
        stage.set_active(session.index)
        stage.connect(
            "changed", lambda combo: self.switch(session.section, combo.get_active())
        )
        self.controls.pack_start(stage, True, True, 0)
        total = len(session.stage.rows)
        done = sum(session.done(i) for i in range(total))
        self.controls.add(Gtk.Label(label=f"{done} / {total}"))
        self.progress.set_fraction(done / total)
        for i, (title, detail) in enumerate(session.stage.rows):
            line = box(gap=14)
            check = Gtk.CheckButton()
            check.set_active(session.done(i))
            check.connect("toggled", lambda _, index=i: self.check(index))
            line.add(check)
            content = box(True, 5)
            content.add(label(title, wrap=True))
            if detail:
                content.add(label(detail, "muted", True))
            line.pack_start(content, True, True, 0)
            self.rows.add(line)
        self.controls.show_all()
        self.rows.show_all()
        target = self.rows.get_row_at_index(session.row)
        self.rows.select_row(target)
        target.grab_focus()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", nargs="?", type=Path)
    parser.add_argument(
        "--fetch-tree",
        action="store_true",
        help="Cache PoE2 1.0 passive names and exit",
    )
    parser.add_argument(
        "--hud", action="store_true", help="Show the overlay immediately"
    )
    args = parser.parse_args()
    if args.fetch_tree:
        fetch_tree()
        return
    screen = Gdk.Screen.get_default()
    if screen is None:
        sys.exit("Path of Bao requires an X11 display.")
    provider = Gtk.CssProvider()
    provider.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(
        screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    manager = Manager()
    if args.build:
        manager.use_path("open", args.build)
    elif isinstance(source := manager.state.get("source"), str):
        manager.load(source)
    if args.hud:
        manager.action("b")
    Gtk.main()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
