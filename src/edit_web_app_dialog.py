# edit_web_app_dialog.py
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

from gi.repository import Adw, Gtk

from . import web_app_paths as paths
from .create_desktop_file import desktop_filer
from .web_app_properties import WebAppProperties
from .web_app_state import save_state


@Gtk.Template(resource_path="/net/codelogistics/webapps/edit_web_app_dialog.ui")
class EditWebAppDialog(Adw.Dialog):
    __gtype_name__ = "EditWebAppDialog"

    edit_button = Gtk.Template.Child()
    content_scrolled = Gtk.Template.Child()

    def __init__(self, parent_window, state, **kwargs):
        super().__init__()

        self.parent_window = parent_window

        self.app_id = state["app_id"]
        self.state = state

        self.properties = WebAppProperties(
            edit=True, state=state, parent_window=parent_window
        )
        self.content_scrolled.set_child(self.properties)

        self.properties.name_row.connect("changed", self.enable_install)
        self.edit_button.connect("clicked", self.install_webapp)
        self.enable_install(self.properties.name_row)

    def enable_install(self, entry):
        self.edit_button.set_sensitive(entry.get_text().strip() != "")

    def install_webapp(self, button):
        icon_path, launcher_icon_size = self.properties.save_icon(
            self.app_id, self.state.get("launcher_icon_size")
        )

        text = self.properties.url_row.get_text()
        url = text if text != "" else "about:blank"
        if not url.startswith("http"):
            url = "https://" + url

        state = {
            "app_id": self.app_id,
            "name": self.properties.name_row.get_text(),
            "url": url,
            "icon": icon_path,
            "launcher_icon_size": launcher_icon_size,
            "show_navigation": self.properties.show_navigation_row.get_active(),
            "show_tabs": self.properties.show_tabs_row.get_active(),
            "resume_session": self.properties.resume_session_row.get_active(),
            "domain_matching": self.properties.domain_matching_row.get_selected(),
            "loading_bar": self.properties.loading_bar_row.get_active(),
            "javascript": self.properties.javascript_row.get_active(),
            "incognito": self.properties.incognito_row.get_active(),
            "user_agent": self.properties.user_agent_row.get_text(),
        }
        save_state(state)

        if not state["resume_session"]:
            # The saved session is not used any more, so it is thrown away.
            # Otherwise it would be restored again if the option was turned
            # back on later.
            paths.app_session(self.app_id).unlink(missing_ok=True)

        desktop_filer(self.parent_window, self.app_id, state["name"])

        self.close()
        self.parent_window.refresh_rows()
