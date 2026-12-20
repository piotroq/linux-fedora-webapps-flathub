#!/usr/bin/python3
# run-dev.py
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

"""Run Web Apps from this source tree, without building or installing it.

Needs blueprint-compiler, glib-compile-resources and the libraries the app
uses (PyGObject, GTK 4, libadwaita, WebKitGTK 6, libportal).

    ./run-dev.py              the Web Apps window
    ./run-dev.py <app id>     one installed web app

The web apps already installed for this user are listed, and new ones can
be created. Unlike the Flatpak, this copy does not run in a sandbox.
"""

import gettext
import locale
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

SOURCE_DIR = Path(__file__).resolve().parent / "src"
BUILD_DIR = Path(__file__).resolve().parent / "build" / "dev"


def build():
    """Compile the interface files, translations and resources into BUILD_DIR."""
    ui_dir = BUILD_DIR / "ui"
    ui_dir.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            "blueprint-compiler",
            "batch-compile",
            str(ui_dir),
            str(SOURCE_DIR),
            *(str(path) for path in sorted(SOURCE_DIR.glob("*.blp"))),
        ],
        check=True,
    )
    shutil.copytree(SOURCE_DIR / "gtk", BUILD_DIR / "gtk", dirs_exist_ok=True)
    subprocess.run(
        [
            "glib-compile-resources",
            f"--sourcedir={ui_dir}",
            f"--sourcedir={BUILD_DIR}",
            f"--sourcedir={SOURCE_DIR / 'gtk'}",
            f"--target={BUILD_DIR / 'webapps.gresource'}",
            "--generate",
            str(SOURCE_DIR / "webapps.gresource.xml"),
        ],
        check=True,
    )

    for po_file in sorted((Path(__file__).resolve().parent / "po").glob("*.po")):
        mo_file = BUILD_DIR / "locale" / po_file.stem / "LC_MESSAGES" / "webapps.mo"
        mo_file.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["msgfmt", "-o", str(mo_file), str(po_file)], check=True)


def launcher():
    """Write the small program that starts this copy and name it for the app.

    A web app's launcher has to name a program that exists. The installed app
    is started as "webapps", so launchers made by this copy start it instead.
    They stop working once build/dev is removed, until run-dev.py is run again.
    """
    path = BUILD_DIR / "webapps"
    path.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{Path(__file__).resolve()}" "$@"\n'
    )
    path.chmod(0o755)
    os.environ["WEBAPPS_LAUNCHER"] = str(path)


def version():
    meson_build = Path(__file__).resolve().parent / "meson.build"
    match = re.search(r"version:\s*'([^']+)'", meson_build.read_text())
    return match.group(1) if match else "dev"


def main():
    try:
        build()
    except (OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"run-dev.py: could not build the interface files: {error}")
    launcher()

    import gi

    from gi.repository import Gio

    locale_dir = str(BUILD_DIR / "locale")
    locale.bindtextdomain("webapps", locale_dir)
    # Gives the modules their _() for translated messages.
    gettext.install("webapps", locale_dir)
    sys.path.insert(0, str(BUILD_DIR))

    resource = Gio.Resource.load(str(BUILD_DIR / "webapps.gresource"))
    resource._register()

    # The modules are imported as "webapps", as the installed launcher does.
    sys.modules["webapps"] = import_package(SOURCE_DIR)
    from webapps import main as app_main

    return app_main.main(version())


def import_package(source_dir):
    """Return the source directory as a package object named "webapps"."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "webapps", source_dir / "__init__.py", submodule_search_locations=[str(source_dir)]
    )
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    return package


if __name__ == "__main__":
    sys.exit(main())
