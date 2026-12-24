# web_app_window.py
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

from pathlib import Path
from urllib import parse

import gi

from . import web_app_paths as paths
from .web_app_paths import APP_ID
from .web_app_state import (
    load_permissions,
    load_session,
    load_window_state,
    save_permissions,
    save_session,
    save_window_state,
)

gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("WebKit", "6.0")

from gi.repository import Adw, Gdk, GLib, Gio, Gtk, WebKit

# How often the scroll position of the page shown now is remembered, in
# seconds. It is remembered so that the web app can be opened where it was
# left off.
SCROLL_POLL_SECONDS = 2

# How long to wait before a page is scrolled to the position it was left off
# at. The page has to be shown and have the size it needs for that.
SCROLL_RESTORE_DELAY_MS = 50


@Gtk.Template(resource_path="/net/codelogistics/webapps/web_app_window.ui")
class WebAppWindow(Adw.ApplicationWindow):
    __gtype_name__ = "WebAppWindow"

    toolbar = Gtk.Template.Child()
    headerbar = Gtk.Template.Child()
    back_button = Gtk.Template.Child()
    forward_button = Gtk.Template.Child()
    reload_button = Gtk.Template.Child()
    hide_button = Gtk.Template.Child()
    tabs_menu_button = Gtk.Template.Child()
    tabs_revealer = Gtk.Template.Child()
    tab_list_box = Gtk.Template.Child()
    new_tab_button = Gtk.Template.Child()
    toast_overlay = Gtk.Template.Child()
    progressbar = Gtk.Template.Child()

    def __init__(self, application, state, **kwargs):
        super().__init__(application=application)
        name = state["name"]
        self.set_title(name)
        GLib.set_application_name(name)

        self.state = state
        self.app_id = state["app_id"]

        # Each web app runs as its own application (net.codelogistics.webapps.<app_id>,
        # see main.py) with its own launcher, so the desktop lists it apart from
        # the Web Apps browser.
        self.network_session = self._create_network_session(state)
        self.tabs = []
        self.current_tab = None
        # The timer that remembers the scroll position of the page shown now.
        self.scroll_timer = None
        # True while the tab buttons are updated by the window itself, so their
        # "toggled" handlers do not react to it.
        self.switching_tabs = False

        # Adwaita icons for web apps are stored under the app id as icon name,
        # e.g. net.codelogistics.webapps.webapp_xxx (icons/192x192/*.png).
        self.app_icon_name = paths.app_icon_file(self.app_id).stem

        self.set_default_icon_name(APP_ID)
        # Adw.ApplicationWindow overrides get_icon_name(); use the property so
        # each web app shows its own icon in the taskbar/window switcher.
        self.set_property("icon-name", self.app_icon_name)
        self.connect("close-request", self.on_close, state)

        # Per-window actions so they always target the active tab of this window.
        self.add_window_action("new-tab", lambda *_: self.new_tab(), ["<primary>t"])
        # Closing the last tab closes the window, so this is also how the
        # window itself is closed.
        self.add_window_action(
            "close-tab", lambda *_: self.close_current_tab(), ["<primary>w"]
        )
        self.add_window_action("show-tabs", self.on_show_tabs)

        if state["loading_bar"]:
            self.progressbar.set_visible(True)
        else:
            self.progressbar.set_visible(False)

        # Translators: this is for going back in the browser
        self.back_button.connect("clicked", lambda button: self._current_call("go_back"))
        self.add_window_action(
            "back", lambda *_: self._current_call("go_back"), ["<alt>Left", "Back"]
        )

        # Translators: this is for going back in the browser
        self.forward_button.connect(
            "clicked", lambda button: self._current_call("go_forward")
        )
        self.add_window_action(
            "forward",
            lambda *_: self._current_call("go_forward"),
            ["<alt>Right", "Forward"],
        )

        self.reload_button.connect("clicked", self.on_reload_clicked)
        self.hide_button.connect("clicked", self.on_hide)
        self.new_tab_button.connect("clicked", lambda button: self.new_tab())

        # The header bar (the browser menu with back, forward, reload and the
        # tabs menu) can be shown or hidden per web app. When it is hidden,
        # the window shows the web page alone.
        show_headerbar = state["show_navigation"]
        self.headerbar.set_visible(show_headerbar)

        # Tabs can be enabled per web app, independently of the header bar.
        self.show_tabs = bool(state.get("show_tabs", False))
        if not self.show_tabs:
            # Without the tab bar there is no way to switch back to a tab, so
            # opening tabs is unavailable. Closing still closes the window.
            for name in ("new-tab", "show-tabs"):
                self.lookup_action(name).set_enabled(False)

        # The tabs of the last run can be restored when the web app starts.
        self.resume_session = bool(state.get("resume_session", False))
        # The scroll position of a page can only be read with JavaScript, so
        # it cannot be remembered when scripts are turned off.
        self.can_read_scroll = bool(state.get("javascript", True))

        self.connect("notify::fullscreened", lambda *_: self.on_fullscreen())

        current_dir = Path(__file__).parent
        exceptions_file = current_dir / "exceptions.txt"
        self.exceptions = exceptions_file.read_text().splitlines()

        if state["url"] == "":
            state["url"] = "about:blank"
        if not self.restore_session():
            self.new_tab(state["url"])
        self.update_chrome()

        if self.resume_session:
            # The scroll position of the page shown now is remembered, so that
            # the web app can be opened where it was left off.
            self.scroll_timer = GLib.timeout_add_seconds(
                SCROLL_POLL_SECONDS, self.on_scroll_timer
            )

        self.add_window_action(
            "zoom-in",
            lambda *_: self._set_zoom(self._get_zoom() + 0.1),
            ["<ctrl>plus"],
        )
        self.add_window_action(
            "zoom-out",
            lambda *_: self._set_zoom(self._get_zoom() - 0.1),
            ["<ctrl>minus"],
        )
        self.add_window_action(
            "zoom-restore", lambda *_: self._set_zoom(1), ["<ctrl>0"]
        )
        self.add_window_action(
            "reload", lambda *_: self._current_call("reload"), ["<Control>r"]
        )
        self.add_window_action(
            "fullscreen", lambda *_: self.toggle_fullscreen(), ["F11"]
        )

        restore_window = load_window_state(self.app_id)
        if restore_window is not None:
            if restore_window[0] == "True":
                self.maximize()
            if len(restore_window) > 1:
                if len(restore_window[1].split("x")) == 2:
                    self.set_default_size(
                        int(restore_window[1].split("x")[0]),
                        int(restore_window[1].split("x")[1]),
                    )
                if len(restore_window) > 2 and restore_window[2]:
                    self._set_zoom(float(restore_window[2]))
        else:
            save_window_state(
                self.app_id, self.is_maximized(), self.get_width(), self.get_height()
            )

    def add_window_action(self, name, callback, shortcuts=None):
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if shortcuts:
            self.get_application().set_accels_for_action(f"win.{name}", shortcuts)

    def _create_network_session(self, state):
        network_session = WebKit.NetworkSession.new_ephemeral()
        if not state["incognito"]:
            data_dir = paths.app_webkitgtk_data(state["app_id"])
            cache_dir = paths.app_webkitgtk_cache(state["app_id"])

            network_session = WebKit.NetworkSession.new(str(data_dir), str(cache_dir))
            cookies = network_session.get_cookie_manager()

            storage = WebKit.CookiePersistentStorage.TEXT
            policy = WebKit.CookieAcceptPolicy.ALWAYS
            cookies.set_accept_policy(policy)
            cookies.set_persistent_storage(
                str(paths.app_webkitgtk_cookies(state["app_id"])),
                storage,
            )
        return network_session

    def _create_webview(self):
        webview = WebKit.WebView(network_session=self.network_session)
        settings = webview.get_settings()
        settings.set_enable_media_capabilities(True)
        settings.set_enable_encrypted_media(True)
        settings.set_enable_webrtc(True)

        if not self.state["javascript"]:
            settings.set_enable_javascript(False)

        if self.state.get("user_agent"):
            settings.set_user_agent(self.state["user_agent"])

        webview.set_vexpand(True)
        webview.set_hexpand(True)

        webview.connect("load-changed", self.on_load_changed)
        webview.connect("notify::estimated-load-progress", self.on_load_progress)
        webview.connect("notify::title", self.on_title_changed)
        webview.connect(
            "create",
            lambda wv, nav_action: self.on_create(
                nav_action.get_request().get_uri(), self.state
            ),
        )
        webview.connect("context-menu", self.on_context_menu)
        webview.connect("decide-policy", self.on_decide_policy, self.state)
        webview.connect(
            "permission-request", self.on_permission_request, self.state
        )

        webview.get_network_session().connect("download-started", self.on_download)
        return webview

    def get_current_webview_or_none(self):
        return self.current_tab["webview"] if self.current_tab else None

    def _current_call(self, method):
        webview = self.get_current_webview_or_none()
        if webview is not None:
            getattr(webview, method)()

    def _get_zoom(self):
        webview = self.get_current_webview_or_none()
        return webview.get_zoom_level() if webview else 1.0

    def _set_zoom(self, level):
        webview = self.get_current_webview_or_none()
        if webview is not None:
            webview.set_zoom_level(level)

    def new_tab(self, uri=None, scroll=None):
        if uri is None:
            uri = self.state["url"] or "about:blank"

        webview = self._create_webview()
        tab = {
            "webview": webview,
            "button": None,
            "close_button": None,
            "box": None,
            # Where the page was scrolled to, so that it can be restored.
            "scroll": scroll,
            # Where the page is to be scrolled to, while it was not shown yet.
            # It is kept apart from the position above, so that it is not lost
            # before the page was scrolled there.
            "restore_scroll": scroll,
            # True while the page of the tab is loaded. A page can only be
            # scrolled when it is.
            "loaded": False,
        }

        button = Gtk.ToggleButton.new()
        button.add_css_class("flat")
        button.set_tooltip_text(uri)
        button.connect("toggled", self.on_tab_toggled, tab)
        tab["button"] = button

        # The middle mouse button closes the tab, like it does in a browser.
        middle_click = Gtk.GestureClick()
        middle_click.set_button(Gdk.BUTTON_MIDDLE)
        middle_click.connect("pressed", self.on_tab_middle_click, tab)
        button.add_controller(middle_click)

        close_button = Gtk.Button.new_from_icon_name("window-close-symbolic")
        close_button.add_css_class("flat")
        close_button.set_tooltip_text(_("Close Tab"))
        close_button.connect("clicked", lambda button: self.close_tab(tab))
        tab["close_button"] = close_button

        # The title of the page and the button that closes the tab are shown
        # next to each other. They cannot be one button, as a button cannot
        # hold another one.
        tab_box = Gtk.Box.new(Gtk.Orientation.HORIZONTAL, 0)
        tab_box.append(button)
        tab_box.append(close_button)
        tab["box"] = tab_box

        self.tab_list_box.append(tab_box)

        self.tabs.append(tab)
        self.update_tab_buttons()
        self.switch_to_tab(tab)
        webview.load_uri(uri)
        return tab

    def on_tab_middle_click(self, gesture, n_press, x, y, tab):
        """Close the tab when the middle mouse button is pressed on it."""
        self.close_tab(tab)

    def update_tab_buttons(self):
        for tab in self.tabs:
            title = tab["webview"].get_title()
            label = title if title else _("New Tab")
            tab["button"].set_label(label)
            tab["button"].set_tooltip_text(tab["webview"].get_uri() or "")

    def switch_to_tab(self, tab):
        if self.current_tab is tab:
            tab["button"].set_active(True)
            return

        if self.current_tab is not None:
            # Remember where the page shown until now was scrolled to. The page
            # of a tab that is not shown cannot be read, so this is the last
            # chance to remember it.
            self.remember_scroll(self.current_tab)

        self.current_tab = tab
        self.toast_overlay.set_child(tab["webview"])
        # Updating the buttons below emits their "toggled" signals; ignore them,
        # as the switch is already being done here.
        self.switching_tabs = True
        try:
            for other in self.tabs:
                other["button"].set_active(other is tab)
        finally:
            self.switching_tabs = False

        # Bring the header bar buttons in line with the page shown now.
        self.update_buttons(tab["webview"])

        # The page of the tab is shown now, so it can be scrolled to where it
        # was left off.
        self.schedule_scroll_restore(tab)

    def on_tab_toggled(self, button, tab):
        if self.switching_tabs:
            return
        if button.get_active():
            self.switch_to_tab(tab)
        else:
            # prevent deactivating the active tab by clicking it
            self.switching_tabs = True
            try:
                button.set_active(True)
            finally:
                self.switching_tabs = False

    def close_current_tab(self):
        if self.current_tab is None:
            return
        self.close_tab(self.current_tab)

    def remember_scroll(self, tab):
        """Remember where the page of the tab is scrolled to."""
        if not self.can_read_scroll:
            return
        if tab.get("restore_scroll") is not None:
            # The page is to be scrolled to the position of the last session.
            # That position is kept until the page is scrolled there, so that
            # it is not lost.
            return

        webview = tab["webview"]

        def done(view, task, _data):
            try:
                position = view.evaluate_javascript_finish(task).to_string()
            except GLib.Error:
                # The page is gone, or scripts are turned off.
                return
            x, _, y = position.partition(",")
            try:
                tab["scroll"] = (float(x), float(y))
            except ValueError:
                return

        webview.evaluate_javascript(
            "window.scrollX + ',' + window.scrollY", -1, None, None, None, done, None
        )

    def apply_scroll(self, tab):
        """Scroll the page of the tab to where it was left off.

        Returns False, so that it is not called again by the timeout that
        scheduled it.
        """
        scroll = tab.get("restore_scroll")
        if scroll is None:
            return False

        tab["restore_scroll"] = None
        tab["webview"].evaluate_javascript(
            f"window.scrollTo({scroll[0]}, {scroll[1]});",
            -1,
            None,
            None,
            None,
            None,
            None,
        )
        return False

    def set_loaded(self, webview, loaded):
        """Remember whether the page of a tab is loaded."""
        for tab in self.tabs:
            if tab["webview"] is webview:
                tab["loaded"] = loaded
                return

    def schedule_scroll_restore(self, tab):
        """Scroll the page of the tab to where it was left off.

        The page has to be shown, loaded and have the size it needs before it
        can be scrolled, so this is done a moment after the tab was switched
        to.
        """
        if tab.get("restore_scroll") is None:
            return
        if not tab.get("loaded"):
            # The page is not there yet. It is scrolled to where it was left
            # off when it has finished loading.
            return
        if tab is not self.current_tab:
            # A page that is not shown cannot be scrolled. It is scrolled to
            # where it was left off when it is shown again.
            return
        GLib.timeout_add(SCROLL_RESTORE_DELAY_MS, self.apply_scroll, tab)

    def on_scroll_timer(self):
        if self.current_tab is not None:
            self.remember_scroll(self.current_tab)
        return GLib.SOURCE_CONTINUE

    def restore_session(self):
        """Open the tabs of the last session, when there is one to restore.

        Returns True when the session was restored, so that the start URL of
        the web app is not opened instead.
        """
        if not self.resume_session:
            return False

        session = load_session(self.app_id)
        if not session:
            return False

        for saved in session.get("tabs") or []:
            uri = saved.get("uri")
            if not uri:
                continue
            self.new_tab(uri, scroll=self._saved_scroll(saved))

        if not self.tabs:
            return False

        active = session.get("active") or 0
        if 0 <= active < len(self.tabs):
            self.switch_to_tab(self.tabs[active])
        return True

    def _saved_scroll(self, saved):
        """Return the scroll position of a saved tab, if it has one."""
        scroll = saved.get("scroll")
        if not isinstance(scroll, (list, tuple)) or len(scroll) != 2:
            return None
        try:
            return (float(scroll[0]), float(scroll[1]))
        except (TypeError, ValueError):
            return None

    def save_last_session(self):
        """Save the tabs of the session, so that they can be restored later."""
        if self.state["incognito"]:
            # Nothing is stored in incognito mode.
            return

        tabs = []
        for tab in self.tabs:
            uri = tab["webview"].get_uri()
            if not uri:
                continue
            scroll = tab.get("scroll") or (0, 0)
            tabs.append({"uri": uri, "scroll": [scroll[0], scroll[1]]})

        active = 0
        for index, tab in enumerate(self.tabs):
            if tab is self.current_tab:
                active = index
                break

        save_session(self.app_id, {"tabs": tabs, "active": active})

    def close_tab(self, tab):
        index = self.tabs.index(tab)
        self.tabs.remove(tab)
        self.tab_list_box.remove(tab["box"])

        was_current = tab is self.current_tab
        webview = tab["webview"]
        webview.terminate_web_process()
        # A page that is not shown is already detached; only the shown one has to be.
        if webview.get_parent() is not None:
            webview.unparent()

        if not self.tabs:
            # The last tab was closed, so the window goes with it.
            self.close()
            return

        if was_current:
            next_tab = self.tabs[min(index, len(self.tabs) - 1)]
            self.switch_to_tab(next_tab)

        self.update_tab_buttons()

    def on_show_tabs(self, action, parameter):
        self.tabs_revealer.set_reveal_child(
            not self.tabs_revealer.get_reveal_child()
        )

    def on_title_changed(self, webview, param):
        self.update_tab_buttons()
        if webview is self.get_current_webview_or_none():
            title = webview.get_title()
            if title:
                self.set_title(f"{title} - {self.state['name']}")
            else:
                self.set_title(self.state["name"])

    def on_reload_clicked(self, button):
        webview = self.get_current_webview_or_none()
        if webview is None:
            return
        if button.get_icon_name() == "process-stop-symbolic":
            webview.stop_loading()
            self.reload_button.set_icon_name("view-refresh-symbolic")
            button.set_tooltip_text(_("Reload"))
            self.progressbar.set_visible(False)
        else:
            webview.reload()
            self.reload_button.set_icon_name("process-stop-symbolic")
            button.set_tooltip_text(_("Stop"))

    def on_load_progress(self, webview, progress):
        if webview is self.get_current_webview_or_none():
            self.progressbar.set_fraction(webview.get_estimated_load_progress())

    def on_context_menu(self, webview, context_menu, hit_test_result):
        if hit_test_result.context_is_editable() and not (
            hit_test_result.context_is_image()
            or hit_test_result.context_is_link()
            or hit_test_result.context_is_media()
        ):
            return None
        return True

    def on_load_changed(self, webview, event):
        if event == WebKit.LoadEvent.STARTED:
            self.set_loaded(webview, False)
        elif event == WebKit.LoadEvent.FINISHED:
            self.set_loaded(webview, True)

        if webview is not self.get_current_webview_or_none():
            # background tabs should not control the shared chrome widgets
            return
        if event == WebKit.LoadEvent.STARTED:
            if self.state["loading_bar"]:
                self.progressbar.set_visible(True)
            self.reload_button.set_icon_name("process-stop-symbolic")
            self.reload_button.set_tooltip_text(_("Stop"))
            self.update_history_buttons(webview)
        elif event == WebKit.LoadEvent.FINISHED:
            # The page is loaded now, so it can be scrolled to the position it
            # was left off at.
            self.schedule_scroll_restore(self.current_tab)
            self.update_buttons(webview)
        else:
            self.update_history_buttons(webview)

    def update_buttons(self, webview):
        """Bring the header bar buttons in line with the page shown."""
        self.progressbar.set_visible(False)
        self.reload_button.set_icon_name("view-refresh-symbolic")
        self.reload_button.set_tooltip_text(_("Reload"))
        self.update_history_buttons(webview)

    def update_history_buttons(self, webview):
        """Enable the back and forward buttons as the page allows it."""
        self.back_button.set_sensitive(webview.can_go_back())
        self.forward_button.set_sensitive(webview.can_go_forward())

    def open_in_system_browser(self, uri):
        launcher = Gtk.UriLauncher.new(uri)
        launcher.launch(self, None, lambda launcher, result: None)

    def on_decide_policy(self, webview, decision, decision_type, state):
        if (
            decision_type == WebKit.PolicyDecisionType.RESPONSE
            or decision_type == WebKit.PolicyDecisionType.NEW_WINDOW_ACTION
        ):
            if decision_type == WebKit.PolicyDecisionType.RESPONSE:
                uri = decision.get_response().get_uri()
                content_type = (
                    decision.get_response().get_http_headers().get_content_type()
                )
            else:
                uri = decision.get_navigation_action().get_request().get_uri()
                content_type = (
                    decision.get_navigation_action()
                    .get_request()
                    .get_http_headers()
                    .get_content_type()
                )

            if not self.domain_allowed(uri, state["url"], state["domain_matching"]):
                self.open_in_system_browser(uri)
                self.toast_overlay.add_toast(
                    Adw.Toast.new(_("Link opened in system browser"))
                )
                decision.ignore()
            elif not webview.can_show_mime_type(content_type[0]):
                self.open_in_system_browser(uri)
                self.toast_overlay.add_toast(
                    Adw.Toast.new(_("File opened in system browser"))
                )
                decision.ignore()

    def on_create(self, uri, state):
        if not self.domain_allowed(uri, state["url"], state["domain_matching"]):
            return None
        if self.show_tabs:
            # Open popup/new-window links in a new tab, like a browser does
            self.new_tab(uri)
        else:
            self.webview_or_current_load(uri)
        return None

    def webview_or_current_load(self, uri):
        webview = self.get_current_webview_or_none()
        if webview is not None:
            webview.load_uri(uri)

    def on_close(self, window, state):
        save_window_state(
            state["app_id"],
            self.is_maximized(),
            self.get_width(),
            self.get_height(),
            self._get_zoom(),
        )
        if self.resume_session:
            self.save_last_session()
        if self.scroll_timer is not None:
            GLib.source_remove(self.scroll_timer)
            self.scroll_timer = None
        for tab in self.tabs:
            tab["webview"].terminate_web_process()

    def domain_allowed(self, new_uri, uri, strict) -> bool:
        new_parsed_uri = parse.urlparse(new_uri)
        new_domain_name = new_parsed_uri.netloc

        parsed_uri = parse.urlparse(uri)
        domain_name = parsed_uri.netloc

        # These domains are called by websites frequently, so they are manually allowed.
        # This is not an elegant solution, but it works well enough for me to not care about the security implications.

        if new_domain_name in self.exceptions:
            return True

        if strict == 1:
            return new_domain_name == domain_name
        if strict == 2:
            return True
        return (
            new_domain_name.split(".")[-2] + "." + new_domain_name.split(".")[-1]
            == domain_name.split(".")[-2] + "." + domain_name.split(".")[-1]
        )

    def on_permission_request(self, webview, request, state):
        app_id = state["app_id"]

        def request_allow(permission):
            permissions = load_permissions(app_id)
            if permissions is None:
                permissions = {permission: False}

            if permissions.get(permission):
                request.allow()
                return

            def request_finish(dialog, result):
                try:
                    number = dialog.choose_finish(result)
                except:
                    number = -1
                if number == 0:
                    request.allow()
                    permissions[permission] = True
                    save_permissions(app_id, permissions)
                else:
                    assert not permissions[permission]
                    save_permissions(app_id, permissions)
                    request.deny()

            dialog = Gtk.AlertDialog.new()
            match permission:
                case "geolocation":
                    # Translators: {} is the url of the website and it is necessary!
                    dialog.set_message(
                        _("Allow {} access to your location?").format(state["url"])
                    )
                case "notification":
                    # Translators: {} is the url of the website and it is necessary!
                    dialog.set_message(
                        _("Allow {} to send notifications?").format(state["url"])
                    )
                case "drm":
                    # Translators: {} is the url of the website and it is necessary!
                    dialog.set_message(
                        _("Allow {} to install and use DRM?").format(state["url"])
                    )
                case "clipboard":
                    # Translators: {} is the url of the website and it is necessary!
                    dialog.set_message(
                        _("Allow {} to access your clipboard?").format(state["url"])
                    )
                case "user_media":
                    # Translators: {} is the url of the website and it is necessary!
                    dialog.set_message(
                        _("Allow {} to access your microphone and/or camera?").format(
                            state["url"]
                        )
                    )
            dialog.set_buttons([_("Yes"), _("No")])
            dialog.choose(self, None, request_finish)

        match type(request):
            case WebKit.NotificationPermissionRequest:
                request_allow("notification")
            case WebKit.GeolocationPermissionRequest:
                request_allow("geolocation")
            case WebKit.MediaKeySystemPermissionRequest:
                request_allow("drm")
            case WebKit.ClipboardPermissionRequest:
                request_allow("clipboard")
            case WebKit.UserMediaPermissionRequest:
                request_allow("user_media")

    def on_download(self, session, download):
        download.connect("decide-destination", self.on_decide_dest)

    def on_decide_dest(self, download, filename):
        def on_save(dialog, result, error=None):
            if error:
                print(error)
                return
            file = dialog.save_finish(result)
            path = file.get_path()
            download.set_destination(path)

        save_dialog = Gtk.FileDialog.new()
        save_dialog.set_title(_("Save File"))
        save_dialog.set_initial_name(filename)
        save_dialog.save(self, None, on_save)
        return True

    def on_hide(self, button):
        self.set_visible(False)

    def update_chrome(self):
        # Show the tab bar only when tabs are enabled for this app and the
        # window is not fullscreen.
        self.tabs_revealer.set_reveal_child(self.show_tabs and not self.is_fullscreen())

    def on_fullscreen(self):
        # Fullscreen shows the page alone: hide the header bar as well.
        self.toolbar.set_reveal_top_bars(not self.is_fullscreen())
        self.update_chrome()

    def toggle_fullscreen(self):
        self.unfullscreen() if self.is_fullscreen() else self.fullscreen()

    def close_fullscreen(self):
        if self.is_fullscreen():
            self.unfullscreen()
