# create_desktop_file.py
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

from gi.repository import Adw, Gio, GLib, Xdp

from . import web_app_paths as paths
from .web_app_paths import APP_ID


def name_desktop_file(app_id):
    return f"{APP_ID}.{app_id}.desktop"


def desktop_filer(parent, app_id, name):
    # The launcher gets the icon saved for it by WebAppProperties.save_icon,
    # which is larger than the window icon and sized for the picture.
    launcher_icon = paths.app_launcher_icon(app_id)
    if not launcher_icon.exists():
        launcher_icon = paths.app_icon_file(app_id)
    write_desktop_file(parent, app_id, name, launcher_icon)


def desktop_file_content(app_id):
    """Return the launcher entry for the web app, without Name and Icon.

    Those two are set by the launcher portal.
    """
    # The desktop only accepts a launcher whose command exists. The installed
    # app is started as "webapps"; a copy started straight from the source tree
    # sets WEBAPPS_LAUNCHER to a script that starts that copy.
    command = os.environ.get("WEBAPPS_LAUNCHER", "webapps")
    return (
        f"[Desktop Entry]\n"
        f"Exec ={command} {app_id}\n"
        f"Terminal=false\n"
        f"Type=Application\n"
        f"Categories=Network;\n"
        # The desktop matches a running window to its launcher by this; it is
        # the application id the window announces as its program name.
        f"StartupWMClass={APP_ID}.{app_id}\n"
    )


def write_desktop_file(parent, app_id, name, icon_path):
    def get_result(portal, result):
        try:
            variant = portal.dynamic_launcher_prepare_install_finish(result)
            token = variant["token"]
            portal.dynamic_launcher_install(
                token, name_desktop_file(app_id), desktop_file_content(app_id)
            )
        except Exception as e:
            if not paths.app_window_state(app_id).exists():
                # The window has never been opened: the web app is not installed
                # yet, so drop it unless the user had a launcher for it before.
                paths.app_state(app_id).unlink(missing_ok=True)
                paths.app_icon_file(app_id).unlink(missing_ok=True)
                parent.refresh_rows()

            # Translators: {} is the error message and is necessary
            message = _("Portal error: {}").format(getattr(e, "message", e))
            print(message)
            dismissed = isinstance(e, GLib.Error) and e.matches(
                Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED
            )
            if not dismissed:
                # The dialog was not just dismissed: tell the user what went wrong.
                parent.add_toast(Adw.Toast.new(message))

    with open(icon_path, "rb") as f:
        icon = Gio.BytesIcon.new(GLib.Bytes.new(f.read())).serialize()

    Xdp.Portal.new().dynamic_launcher_prepare_install(
        None,
        name,
        icon,
        Xdp.LauncherType.APPLICATION,
        None,
        False,
        False,
        None,
        get_result,
    )


def uninstall_desktop_file(name):
    try:
        Xdp.Portal.new().dynamic_launcher_uninstall(name)
    except Exception as e:
        # Translators: Do not translate portal
        print(_("Portal error:"), e)
        return
