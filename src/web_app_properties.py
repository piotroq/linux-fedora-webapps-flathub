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

import os
import shutil
import tempfile
from pathlib import Path

import gi

gi.require_version("WebKit", "6.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, WebKit

from . import web_app_paths as paths


@Gtk.Template(resource_path="/net/codelogistics/webapps/web_app_properties.ui")
class WebAppProperties(Adw.Bin):
    __gtype_name__ = "WebAppProperties"

    avatar = Gtk.Template.Child()
    select_icon_button = Gtk.Template.Child()
    name_row = Gtk.Template.Child()
    url_row = Gtk.Template.Child()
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

        self.custom_icon = False
        icon = state["icon"]
        # The temporary placeholder used when no icon could be detected;
        # it may not exist on disk, so fall back to the generated avatar.
        if isinstance(icon, Path):
            icon = str(icon)
        if icon and icon != "/tmp/tmp_webapps_icon.png" and Path(icon).exists():
            try:
                texture = Gdk.Texture.new_from_file(Gio.File.new_for_path(str(icon)))
                self.avatar.set_custom_image(texture)
                self.custom_icon = True
            except Exception as e:
                print(e)

    def on_name_changed(self, row):
        self.avatar.set_text(row.get_text())

    def choose_icon(self, button):
        choose_dialog = Gtk.FileDialog.new()

        def choose_icon_finish(dialog, result):
            try:
                selected_icon = choose_dialog.open_finish(result).get_path()
            except GLib.Error:
                return

            # Use a unique temporary file per dialog instead of a fixed
            # shared path (/tmp/webapps_icon.png), which could be stale,
            # overwritten by another instance or missing - causing the
            # custom icon to be silently dropped.
            fd, icon_path = tempfile.mkstemp(prefix="webapps_icon_", suffix=".png")
            os.close(fd)
            try:
                shutil.copyfile(selected_icon, icon_path)
                texture = Gdk.Texture.new_from_file(Gio.File.new_for_path(icon_path))
            except Exception as e:
                Path(icon_path).unlink(missing_ok=True)
                print(e)
                return

            self.avatar.set_custom_image(texture)
            self.custom_icon = True

            # Keep the state's icon field pointing at an existing file so
            # the custom icon is never lost while the dialog is open.
            old = self.state_icon_path()
            if old and old.startswith(tempfile.gettempdir()):
                Path(old).unlink(missing_ok=True)
            self._pending_icon = icon_path

        def _noop(*args):
            pass

        pngfilter = Gtk.FileFilter.new()
        pngfilter.set_name("PNG")
        pngfilter.add_suffix("png")
        choose_dialog.set_default_filter(pngfilter)
        choose_dialog.open(self.parent_window, None, choose_icon_finish)

    def state_icon_path(self):
        return getattr(self, "_pending_icon", None)

    def save_icon(self, app_id):
        """Persist the currently shown icon for app_id.

        Returns the path of the saved icon. Always redraws from the avatar
        widget so the icon cannot go missing even if the source file was a
        temporary one that has since been cleaned up.
        """
        icon_path = paths.app_icon_file(app_id)
        icon_path.parent.mkdir(parents=True, exist_ok=True)
        paintable = self.avatar.draw_to_texture(1)
        if not paintable.save_to_png(bytes(icon_path)):
            raise RuntimeError(f"Could not save icon to {icon_path}")
        return icon_path

