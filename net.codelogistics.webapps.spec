%global app_id net.codelogistics.webapps

Name:           %{app_id}
Version:        0.5.7
Release:        2%{?dist}
Summary:        Install websites as desktop applications

License:        GPL-3.0-or-later
URL:            https://codeberg.org/eyekay/webapps
Source0:        webapps-%{version}.tar.xz
BuildArch:      noarch

BuildRequires:  meson
BuildRequires:  ninja-build
BuildRequires:  blueprint-compiler
BuildRequires:  pkgconf-pkg-config
BuildRequires:  python3-devel
BuildRequires:  python3-gobject
BuildRequires:  gobject-introspection-devel
BuildRequires:  gtk4-devel
BuildRequires:  libadwaita-devel
BuildRequires:  gettext
BuildRequires:  desktop-file-utils
# Provides the appstream-util command used by the appdata validation test.
BuildRequires:  libappstream-glib

Requires:       python3
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita
Requires:       webkitgtk6.0
Requires:       libsoup3
Requires:       libportal
Requires:       glib2

%description
Web Apps installs websites as desktop applications, so that they appear in
their own windows, separate from any browsers installed. This is similar to
the "Install as App" feature found in popular web browsers.

It uses an internal browser, isolated from the system browser, which can
optionally be used in incognito mode. Links to websites other than the one
installed open in a new browser window.

%prep
%autosetup -n webapps-%{version}

%build
# Use the system toolchain only, so that a toolchain installed outside of /usr
# cannot end up referenced by the launcher or by the compiled resources.
export PATH=/usr/bin:/bin
%meson
%meson_build

%install
%meson_install

%check
# The appstream test is not run here. It downloads the screenshots referenced by
# the appdata file over the network, and those URLs currently return 404. It
# also reports description-style issues that belong to the upstream project.
%meson_test "Validate desktop file" "Validate schema file"

%post
if [ -x %{_bindir}/glib-compile-schemas ]; then
    %{_bindir}/glib-compile-schemas --targetdir %{_datadir}/glib-2.0/schemas \
        %{_datadir}/glib-2.0/schemas || :
fi
if [ -x %{_bindir}/gtk4-update-icon-cache ]; then
    %{_bindir}/gtk4-update-icon-cache -q -t -f %{_datadir}/icons/hicolor || :
fi
if [ -x %{_bindir}/update-desktop-database ]; then
    %{_bindir}/update-desktop-database -q %{_datadir}/applications || :
fi

%postun
if [ -x %{_bindir}/glib-compile-schemas ]; then
    %{_bindir}/glib-compile-schemas --targetdir %{_datadir}/glib-2.0/schemas \
        %{_datadir}/glib-2.0/schemas || :
fi
if [ -x %{_bindir}/gtk4-update-icon-cache ]; then
    %{_bindir}/gtk4-update-icon-cache -q -t -f %{_datadir}/icons/hicolor || :
fi
if [ -x %{_bindir}/update-desktop-database ]; then
    %{_bindir}/update-desktop-database -q %{_datadir}/applications || :
fi

%files
%license COPYING
%doc README.md
# Upstream installs the launcher with mode 0544 (r-xr--r--), which makes it
# executable by root only. A program in bindir has to be executable by every
# user, so the mode is corrected here.
%attr(0755,root,root) %{_bindir}/webapps
%{_datadir}/appdata/%{app_id}.appdata.xml
%{_datadir}/applications/%{app_id}.desktop
%{_datadir}/glib-2.0/schemas/%{app_id}.gschema.xml
%{_datadir}/icons/hicolor/48x48/apps/%{app_id}.png
%{_datadir}/icons/hicolor/48x48/apps/%{app_id}.Webapps.png
%{_datadir}/icons/hicolor/96x96/apps/%{app_id}.png
%{_datadir}/icons/hicolor/96x96/apps/%{app_id}.Webapps.png
%{_datadir}/icons/hicolor/scalable/apps/%{app_id}.svg
%{_datadir}/icons/hicolor/scalable/apps/%{app_id}.Webapps.svg
%{_datadir}/icons/hicolor/symbolic/apps/%{app_id}-symbolic.svg
%{_datadir}/icons/hicolor/symbolic/apps/%{app_id}.Webapps-symbolic.svg
%{_datadir}/icons/hicolor/symbolic/apps/background-app-symbolic.svg
%{_datadir}/icons/hicolor/symbolic/apps/search-global-symbolic.svg
%{_datadir}/locale/*/LC_MESSAGES/webapps.mo
%{_datadir}/webapps/webapps.gresource
%{_datadir}/webapps/webapps/*.py
%{_datadir}/webapps/webapps/exceptions.txt

%changelog
* Wed Dec 23 2026 Piotr Bartosik <kontaktpbmg@gmail.com> - 0.5.7-1
- Initial RPM packaging of Web Apps for Fedora.
