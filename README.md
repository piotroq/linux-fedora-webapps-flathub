# Web Apps

![Web Apps logo](data/icons/hicolor/96x96/apps/net.codelogistics.webapps.png)

[![Please do not theme this app](https://stopthemingmy.app/badge.svg)](https://stopthemingmy.app)

### Install websites as desktop applications

Web Apps turns a website into a desktop application: it gets its own window,
its own icon in the application menu and its own entry in the taskbar, separate
from any browser installed. This is similar to the "Install as App" feature
found in popular web browsers.

The pages are shown in an internal browser, isolated from the system browser,
which can optionally be used in incognito mode. Links to websites other than
the one installed open in the system browser.

## Features

**Continue from where you left off.** A web app can remember the tabs it had
open, the tab that was shown and the position each page was scrolled to. When
it is started again, it opens where it was left off, instead of the start
page. The option is off by default and can be turned on for every web app
separately. Nothing is saved in incognito mode, and a tab that was closed is
not opened again.

**Tabs.** A web app can show a tab bar and open pages in tabs, like a browser
does. Every tab has a button to close it, and the middle mouse button closes
the tab it is pressed on. Closing the last tab closes the window.

**Its own window.** Every web app is started as its own application, so the
desktop lists it apart from the Web Apps window. The size of the window and
the zoom level are remembered.

**Its own settings.** The header bar, the tab bar, the loading bar, the
JavaScript support, the user agent and the icon of every web app are set on
their own.

## Installation

### Fedora, from a package built in this repository

The packages built from this repository are kept in [`rpm/`](rpm/), so that
the app can be installed without a package repository:

```sh
sudo dnf install ./rpm/net.codelogistics.webapps-0.5.7-3.fc45.noarch.rpm
```

The package can also be downloaded straight from the repository:

```sh
curl -LO https://github.com/piotroq/linux-fedora-webapps-flathub/raw/main/rpm/net.codelogistics.webapps-0.5.7-3.fc45.noarch.rpm
sudo dnf install ./net.codelogistics.webapps-0.5.7-3.fc45.noarch.rpm
```

The packages are not signed, so `dnf` will warn about it. The installation
works regardless.

### Flatpak

Web Apps is also available on Flathub
[here](https://flathub.org/apps/net.codelogistics.webapps). It can be
installed from GNOME Software, Discover or by using the following command:

```sh
flatpak install flathub net.codelogistics.webapps
```

**Note:** Web Apps officially only supports GNOME on Wayland, installed via
Flatpak. This means bugs only occuring on other configurations will be given
lower priority. However, PRs targeting these configurations will be accepted.

## The options of a web app

Every web app has its own settings, set when it is created and changed later
in the edit dialog:

| Option | What it does |
| --- | --- |
| Name | The name of the application, shown in the menu and the window. |
| URL | The address the web app opens. |
| Continue From Where You Left Off | Open the tabs of the last session again, with the position each page was scrolled to. Off by default. |
| Show Headerbar Menu | Show the header bar with the buttons for back, forward and reload. |
| Show Tab Bar | Allow opening new tabs inside the web app, like in a browser. |
| Domain Matching | Set which websites will be allowed to load in the web app. |
| Show Loading Bars | Show a loading bar at the top of the page while it is loading. |
| Enable JavaScript | Enable web scripting. |
| Incognito Browsing | Cookies and other data will not be stored. |
| User Agent | The user agent the pages are shown with. |

## Keyboard shortcuts

| Shortcut | What it does |
| --- | --- |
| <kbd>Ctrl</kbd>+<kbd>T</kbd> | Open a new tab. |
| <kbd>Ctrl</kbd>+<kbd>W</kbd> | Close the tab that is shown. |
| <kbd>Ctrl</kbd>+<kbd>R</kbd> | Reload the page. |
| <kbd>Alt</kbd>+<kbd>Left</kbd> / <kbd>Back</kbd> | Go back. |
| <kbd>Alt</kbd>+<kbd>Right</kbd> / <kbd>Forward</kbd> | Go forward. |
| <kbd>Ctrl</kbd>+<kbd>+</kbd> / <kbd>Ctrl</kbd>+<kbd>-</kbd> / <kbd>Ctrl</kbd>+<kbd>0</kbd> | Zoom in, zoom out, reset the zoom. |
| <kbd>F11</kbd> | Show the page alone, without the header bar. |
| <kbd>Escape</kbd> | Close the dialog, or leave the fullscreen mode. |
| <kbd>Ctrl</kbd>+<kbd>Q</kbd> | Quit. |

## Where the data is kept

Every web app has its own folder in `~/.local/share/webapps/`:

| File | What it holds |
| --- | --- |
| `state.json` | The options of the web app. |
| `session.json` | The tabs and the scroll positions of the last session. |
| `window.state` | The size of the window and the zoom level. |
| `permissions.json` | The permissions that were given to the web app. |
| `cookies.txt` | The cookies of the web app. |
| `webkitgtk/` | The data of the browser engine. |

The cache of the browser engine is kept in `~/.cache/webapps/`, and the icon of
a web app in `~/.local/share/icons/192x192/`.

## Building

### Running it from the source tree

To try a change without building anything, Web Apps can be run straight from
the source tree. It needs `blueprint-compiler`, `glib-compile-resources`,
`msgfmt` and the libraries the app uses (PyGObject, GTK 4, libadwaita,
WebKitGTK 6, libportal) installed on the system:

```sh
./run-dev.py
```

This opens the Web Apps window with the web apps already installed for your
user. Run it with the id of a web app as argument to open that web app. Web
apps created with this copy get a launcher that starts this copy, so they stop
working when `build/dev` is removed until `run-dev.py` is run again. Unlike the
Flatpak, this copy does not run in a sandbox, so it may behave differently
from the installed app on the desktop.

### Building the package

The package is built with the spec file in the root of the repository. It
needs a Fedora system with `meson`, `blueprint-compiler`, `python3-devel`,
`gtk4-devel`, `libadwaita-devel`, `gobject-introspection-devel`,
`gettext`, `desktop-file-utils`, `libappstream-glib` and `rpm-build`
installed:

```sh
meson setup build/rpm .
meson dist -C build/rpm --no-tests
cp build/rpm/meson-dist/webapps-*.tar.xz ~/rpmbuild/SOURCES/
rpmbuild -ba net.codelogistics.webapps.spec
```

The tarball is built from the committed state, so the tree has to be clean.
`meson dist --allow-dirty` builds it from the working tree instead.

The packages are written to `~/rpmbuild/RPMS` and `~/rpmbuild/SRPMS`. The
version of the packages follows the version of the app in `meson.build` and
the release in the spec file, so a new build replaces the files in `rpm/`.

### Building the Flatpak

You can build Web Apps by cloning this repository into GNOME Builder (either
the Flatpak or the version shipped with your distro), which will handle all
dependencies and build the Flatpak.

## Translations

Translations are managed with [Codeberg Weblate](https://translate.codeberg.org/engage/web-apps/).

[![Translation status](https://translate.codeberg.org/widget/web-apps/web-apps/287x66-black.png)](https://translate.codeberg.org/engage/web-apps/)

The strings of the interface are in the blueprint files in `src/` and in the
files listed in `po/POTFILES`. To refresh the translation template after
changing them:

```sh
meson setup build/rpm .
meson compile -C build/rpm webapps-pot
```

## Common issues

**Cannot create web apps on Ubuntu-based distros**

This is due to a bug in Ubuntu (see [#72](https://codeberg.org/eyekay/webapps/issues/72) for further details). A workaround for this issue is available [here](https://etbe.coker.com.au/2024/04/24/ubuntu-24-04-bubblewrap/).

**Does not work on KDE/ XFCE/ any DE other than GNOME**

Web Apps uses the Dynamic Launcher portal from xdg-desktop-portal to install the .desktop file for web apps. However, support for this portal varies depending on the xdg-desktop-portal backend used by your DE.

On KDE, a workaround is to make the desktop files at ~/.local/share/applications/net.codelogistics.webapps.\* and ~/.local/share/xdg-desktop-portal/applications/net.codelogistics.webapps.\* executable.

**CAPTCHA/ login page/ blank page opens in the default browser**

Web pages with a domain name other than the domain name of the URL of the web app will by default open in the system's default web browser. You can alter this behaviour by changing the value for "Domain Matching" in the web app's settings.

**No content visible with NVIDIA graphics card**

The workaround is to set the environment variable `WEBKIT_DISABLE_DMABUF_RENDERER=1`. This can be done using Flatseal. [Reference](https://github.com/hugolabe/Wike/issues/172)

## Code of Conduct

Web Apps uses the [GNOME Code of Conduct](https://conduct.gnome.org/).

## License

This program is licensed under the GNU General Public License, version 3.0 or later.

## Credits

Made with Gtk 4, WebKitGTK, libadwaita, XDG Desktop Portal and Flatpak.
