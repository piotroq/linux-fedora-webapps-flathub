# main.py
#
# Copyright 2023 Satvik Patwardhan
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
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Xdp", "1.0")

from gi.repository import Adw, Gio, GLib, Gtk

from . import web_app_paths as paths
from .web_app_paths import APP_ID
from .web_app_state import load_state
from .web_app_window import WebAppWindow
from .window import WebAppsWindow


class WebappsApplication(Adw.Application):
    """The main application singleton class."""

    def __init__(self, app_id=None):
        full_app_id = APP_ID

        # check if app_id webapp is known
        if app_id is not None:
            if load_state(app_id):
                full_app_id = f"{APP_ID}.{app_id}"
            else:
                # Translators: {} is the app-id and is necessary
                print(_("Error app id unknown: {}").format(app_id))

        # The desktop identifies a running window by the program name (the
        # Wayland app-id and the X11 window class). GTK takes it from argv[0],
        # which is "webapps" for every web app, so a window started from a Flatpak
        # would be matched to the Web Apps browser instead of its own launcher.
        # Announce the application id instead, which is unique per web app.
        GLib.set_prgname(full_app_id)

        super().__init__(
            application_id=full_app_id,
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )

        self.create_action("quit", lambda *_: self.quit(), ["<primary>q"])
        self.create_action("close", self.close_stuff_by_escape, ["Escape"])
        self.create_action("about", self.on_about_action)
        self.app_id = app_id

    def close_stuff_by_escape(self, action, data):
        window = self.get_active_window()
        if isinstance(window, WebAppsWindow) and window.get_visible_dialog():
            window.get_visible_dialog().close()
        if isinstance(window, WebAppWindow):
            window.close_fullscreen()

    def do_activate(self):
        """Called when the application is activated.

        We raise the application's main window, creating it if
        necessary.
        """
        windows = self.get_windows()
        if len(windows) and not windows[0].get_visible():
            windows[0].set_visible(True)
            return

        if self.app_id is not None and (state := load_state(self.app_id)):
            win = WebAppWindow(application=self, state=state)
            win.present()

        else:
            win = WebAppsWindow(application=self)
            win.present()

    def on_about_action(self, widget, data):
        """Callback for the app.about action."""
        about = Adw.AboutDialog()
        about.set_application_name(_("Web Apps"))
        about.set_comments(_("Install websites as apps"))
        about.set_developer_name("Satvik Patwardhan")
        about.set_application_icon(APP_ID)
        about.set_version("0.6.0")
        about.set_license_type(Gtk.License.GPL_3_0)
        about.set_developers(["Satvik Patwardhan"])
        about.set_copyright("© 2024 Satvik Patwardhan")
        about.set_website("https://codelogistics.net/")
        about.set_issue_url("https://codeberg.org/eyekay/webapps/issues")
        # Translators: add your name here
        about.set_translator_credits(_("Satvik Patwardhan"))
        about.set_artists(["Micah Ilbery"])

        about.present(self.get_active_window())

    def create_action(self, name, callback, shortcuts=None):
        """Add an application action.

        Args:
            name: the name of the action
            callback: the function to be called when the action is
              activated
            shortcuts: an optional list of accelerators
        """
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if shortcuts:
            self.set_accels_for_action(f"app.{name}", shortcuts)


def main(version):
    """The application's entry point."""

    args = sys.argv
    app_id = args[1] if len(args) > 1 else None

    app = WebappsApplication(app_id)
    return app.run()
