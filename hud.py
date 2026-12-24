"""A non-focusing X11 popup. Only the advertised chords are grabbed."""

from collections.abc import Callable

import gi
from Xlib import XK, X, display, error
from Xlib.ext import shape

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gdk, GLib, Gtk, Pango

from session import Session

NAV = ("Up", "Down", "Left", "Right", "Return", "Prior", "Next", "Home", "End")
LOCKS = (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask)


def label(text: str = "", style: str = "", wrap: bool = False):
    widget = Gtk.Label(label=text, xalign=0)
    widget.set_max_width_chars(1)
    if wrap:
        widget.set_line_wrap(True)
        widget.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    else:
        widget.set_ellipsize(Pango.EllipsizeMode.END)
    if style:
        widget.get_style_context().add_class(style)
    return widget


def box(vertical: bool = False, gap: int = 10, style: str = ""):
    widget = Gtk.Box(
        orientation=Gtk.Orientation.VERTICAL
        if vertical
        else Gtk.Orientation.HORIZONTAL,
        spacing=gap,
    )
    if style:
        widget.get_style_context().add_class(style)
    return widget


class Hud:
    def __init__(self, action: Callable[[str], None]):
        self.action = action
        self.x = display.Display()
        self.root = self.x.screen().root
        self.keys = {
            self.x.keysym_to_keycode(XK.string_to_keysym(k)): k for k in ("b", *NAV)
        }
        if 0 in self.keys:
            raise ValueError(f"Missing X11 key mapping for {self.keys[0]}")
        self.released = (-1, -1)
        self.window = Gtk.Window(type=Gtk.WindowType.POPUP)
        self.window.set_title("Path of Bao HUD")
        self.window.set_accept_focus(False)
        self.window.set_keep_above(True)
        self.window.set_default_size(382, -1)
        self.window.realize()
        panel = box(True, 8, "hud")
        self.window.add(panel)
        self.header = label(style="eyebrow")
        self.stage = label(style="muted")
        self.title = label(style="title", wrap=True)
        self.title.set_max_width_chars(24)
        self.title.set_width_chars(24)
        self.detail = label(wrap=True)
        self.detail.set_size_request(340, -1)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.EXTERNAL)
        self.detail.set_yalign(0)
        self.scroll.set_max_content_height(248)
        self.scroll.add(self.detail)
        self.next = label(style="muted")
        for widget in (
            self.header,
            self.stage,
            Gtk.Separator(),
            self.title,
            self.scroll,
            self.next,
            Gtk.Separator(),
            label("CTRL + ALT    B  hide    ↑↓  item    ←→  section", "hint"),
            label("Enter  check    PgUp/Dn  stage    Home/End  scroll", "hint"),
        ):
            panel.pack_start(widget, False, False, 0)
        GLib.io_add_watch(
            self.x.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN, self._events
        )
        self.bind(("b",), True)

    def bind(self, keys: tuple[str, ...], enable: bool) -> None:
        failures: list[str] = []

        def conflict(err, req):
            failures.append("shortcut")
            return True

        for code, key in self.keys.items():
            if key not in keys:
                continue
            for lock in LOCKS:
                mods = lock | X.ControlMask | X.Mod1Mask
                if enable:
                    self.root.grab_key(
                        code,
                        mods,
                        False,
                        X.GrabModeAsync,
                        X.GrabModeAsync,
                        onerror=conflict,
                    )
                else:
                    self.root.ungrab_key(code, mods)
        self.x.sync()
        if failures:
            self.bind(keys, False)
            raise ValueError(
                "Overlay shortcut already in use. Close other instances or conflicting shortcuts."
            )

    def _events(self, *_args) -> bool:
        while self.x.pending_events():
            event = self.x.next_event()
            if event.type == X.KeyRelease:
                self.released = (event.detail, event.time)
            if event.type == X.KeyPress and event.detail in self.keys:
                key = self.keys[event.detail]
                # Core X11 repeats send a release/press pair at the same timestamp.
                if key in ("b", "Return") and self.released == (
                    event.detail,
                    event.time,
                ):
                    continue
                if key in ("Home", "End"):
                    adj = self.scroll.get_vadjustment()
                    adj.set_value(
                        adj.get_value()
                        + (1 if key == "End" else -1) * adj.get_page_size() * 0.85
                    )
                else:
                    self.action(key)
        return True

    def position(self) -> tuple[int, int]:
        screen = Gdk.Display.get_default()
        game_visible = False
        monitor = screen.get_primary_monitor() or screen.get_monitor(0)
        clients = self.root.get_full_property(
            self.x.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType
        )
        for xid in clients.value if clients else []:
            window = self.x.create_resource_object("window", xid)
            try:
                if (
                    any("pathofexile" in c.lower() for c in window.get_wm_class() or ())
                    and window.get_attributes().map_state == X.IsViewable
                ):
                    game_visible = True
                    point = self.root.translate_coords(window, 0, 0)
                    monitor = screen.get_monitor_at_point(point.x + 10, point.y + 10)
                    break
            except error.BadWindow:
                continue
        rect = monitor.get_geometry()
        return rect.x + (22 if game_visible else rect.width - 404), rect.y + max(
            70, rect.height // 7
        )

    def toggle(self, session: Session) -> None:
        if self.window.get_visible():
            self.window.hide()
            self.bind(NAV, False)
        else:
            self.bind(NAV, True)
            self.refresh(session)
            self.window.move(*self.position())
            self.window.show_all()
            # GTK resets the input shape when mapping a popup. Set it on X11 after mapping.
            self.window.get_display().sync()
            popup = self.x.create_resource_object(
                "window", self.window.get_window().get_xid()
            )
            popup.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
            self.x.sync()
            self.window.get_window().raise_()

    def refresh(self, session: Session) -> None:
        rows, i = session.stage.rows, session.row
        title, detail = rows[i]
        self.header.set_text(
            f"◆   PATH OF BAO     /     {session.section.upper()}     {i + 1} OF {len(rows)}"
        )
        self.stage.set_text(f"{session.stage.title}    ·    {session.guide.title}")
        self.title.set_text(("✓  " if session.done(i) else "") + title[:160])
        self.detail.set_text(detail or "No additional details")
        layout = self.detail.create_pango_layout(self.detail.get_text())
        layout.set_width(340 * Pango.SCALE)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        self.scroll.set_min_content_height(min(248, layout.get_pixel_size()[1] + 5))
        self.scroll.get_vadjustment().set_value(0)
        self.next.set_text(
            f"Next    {rows[i + 1][0]}" if i + 1 < len(rows) else "End of stage"
        )
        self.window.resize(382, 1)
