# web_app_properties.py
#
# Copyright 2024 Satvik Patwardhan
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import zlib
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("WebKit", "6.0")
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk, WebKit

from . import web_app_paths as paths

AVATAR_SIZE = 128
# Pixel sizes the icon given to the launcher may have. 128 is left out: it is
# the size used before, and an older launcher's icon may still be cached for it.
LAUNCHER_ICON_MIN_SIZE = 129
LAUNCHER_ICON_MAX_SIZE = 512  # the largest size the launcher portal accepts


def launcher_icon_size(icon_bytes, previous_size=None):
    """Return the pixel size to render the launcher icon of a picture at.

    The launcher portal stores an icon at a path made from the launcher name and
    the icon's pixel size, and GNOME Shell keeps an icon for that path cached
    for the whole session. A changed picture saved at the same path would
    therefore stay invisible until the next login. The size is derived from the
    picture, so that each picture gets its own path, and is never the size
    the launcher used before, so that a changed picture never reuses the path
    of the icon shown before.

    icon_bytes: the picture, as PNG data.
    previous_size: the pixel size the launcher's icon had, if any.
    """
    count = LAUNCHER_ICON_MAX_SIZE - LAUNCHER_ICON_MIN_SIZE + 1
    size = LAUNCHER_ICON_MIN_SIZE + zlib.crc32(icon_bytes) % count
    if size == previous_size:
        # Take the next size instead, starting again from the smallest.
        size = LAUNCHER_ICON_MIN_SIZE + (size - LAUNCHER_ICON_MIN_SIZE + 1) % count
    return size


def load_icon_texture(path):
    """Return a texture of the image file, or None if it cannot be read."""
    try:
        return Gdk.Texture.new_from_file(Gio.File.new_for_path(str(path)))
    except GLib.Error:
        return None


@Gtk.Template(resource_path="/net/codelogistics/webapps/web_app_properties.ui")
class WebAppProperties(Adw.Bin):
    __gtype_name__ = "WebAppProperties"

    avatar = Gtk.Template.Child()
    select_icon_button = Gtk.Template.Child()
    name_row = Gtk.Template.Child()
    url_row = Gtk.Template.Child()
    resume_session_row = Gtk.Template.Child()
    show_navigation_row = Gtk.Template.Child()
    show_tabs_row = Gtk.Template.Child()
    domain_matching_row = Gtk.Template.Child()
    loading_bar_row = Gtk.Template.Child()
    javascript_row = Gtk.Template.Child()
    incognito_row = Gtk.Template.Child()
    user_agent_row = Gtk.Template.Child()

    def __init__(self, edit=False, state=False, parent_window=None):
        super().__init__()
        self.parent_window = parent_window

        self.avatar.set_text(state["name"])
        self.select_icon_button.connect("clicked", self.choose_icon)

        if edit:
            self.name_row.set_sensitive(False)
        if edit or (state and state["name"] != ""):
            self.name_row.set_text(state["name"])
        self.name_row.connect("changed", self.on_name_changed)

        if state:
            self.url_row.set_text(state["url"])

        if edit:
            self.show_navigation_row.set_active(state["show_navigation"])
            self.show_tabs_row.set_active(bool(state.get("show_tabs", False)))
            self.resume_session_row.set_active(bool(state.get("resume_session", False)))
            self.domain_matching_row.set_selected(state["domain_matching"])
            self.loading_bar_row.set_active(state["loading_bar"])
            self.javascript_row.set_active(state["javascript"])
            self.incognito_row.set_active(state["incognito"])

        webkit_settings = WebKit.Settings.new()
        user_agent = webkit_settings.get_user_agent()
        del webkit_settings
        self.user_agent_row.set_text(user_agent)
        if state and "user_agent" in state:
            self.user_agent_row.set_text(state["user_agent"])

        icon = state["icon"]
        # The temporary placeholder used when no icon could be detected;
        # it may not exist on disk, so fall back to the generated avatar.
        if isinstance(icon, Path):
            icon = str(icon)
        if icon and Path(icon).exists():
            texture = load_icon_texture(icon)
            if texture is not None:
                self.avatar.set_custom_image(texture)

    def on_name_changed(self, row):
        self.avatar.set_text(row.get_text())

    def choose_icon(self, button):
        choose_dialog = Gtk.FileDialog.new()

        def choose_icon_finish(dialog, result):
            try:
                selected_icon = choose_dialog.open_finish(result).get_path()
            except GLib.Error:
                # The file chooser was dismissed
                return

            texture = load_icon_texture(selected_icon)
            if texture is None:
                report = Gtk.AlertDialog.new()
                # Translators: shown when the chosen icon file is not a readable image
                report.set_message(_("Could not read the selected image."))
                report.show(self.get_root())
                return
            self.avatar.set_custom_image(texture)

        image_filter = Gtk.FileFilter.new()
        image_filter.add_pixbuf_formats()
        choose_dialog.set_default_filter(image_filter)
        choose_dialog.open(self.parent_window, None, choose_icon_finish)

    def save_icon(self, app_id, previous_launcher_size=None):
        """Save the icon shown in the avatar for app_id.

        The icon shown by the window is saved and its path returned. The icon
        for the launcher is saved as well, at a size chosen by
        launcher_icon_size(), which is returned alongside the path.
        """
        icon_path = paths.app_icon_file(app_id)
        icon_path.parent.mkdir(parents=True, exist_ok=True)
        paintable = self.avatar.draw_to_texture(1)
        if paintable is None:
            raise RuntimeError("The icon could not be drawn")
        icon_bytes = paintable.save_to_png_bytes().get_data()
        size = launcher_icon_size(icon_bytes, previous_launcher_size)
        icon_path.write_bytes(icon_bytes)

        # Draw large, then scale down, so that the icon stays sharp at the
        # chosen size.
        launcher_icon_path = paths.app_launcher_icon(app_id)
        launcher_icon_path.parent.mkdir(parents=True, exist_ok=True)
        full = self.avatar.draw_to_texture(LAUNCHER_ICON_MAX_SIZE // AVATAR_SIZE)
        full.save_to_png(bytes(launcher_icon_path))
        launcher_icon = GdkPixbuf.Pixbuf.new_from_file(bytes(launcher_icon_path))
        scaled = launcher_icon.scale_simple(
            size, size, GdkPixbuf.InterpType.BILINEAR
        )
        scaled.savev(bytes(launcher_icon_path), "png", [], [])
        return icon_path, size

