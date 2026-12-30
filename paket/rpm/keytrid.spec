%{!?pkg_version: %global pkg_version 0.10.0}
Name:           keytrid
Version:        %{pkg_version}
Release:        1%{?dist}
Summary:        Set up Logitech mice, keyboards, headsets and steering wheels
License:        GPL-3.0-or-later
URL:            https://github.com/Epiklal/keytrid
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  python3
Requires:       python3 >= 3.10
Requires:       python3dist(pyside6) >= 6.6
Requires:       python3dist(evdev)
Recommends:     libnotify
Recommends:     polkit
Recommends:     pipewire-utils

%description
Keytrid changes the lighting, buttons, DPI steps, equalizer and steering range
of Logitech devices. Keyboard effects come from a kit or from your own Python
code, profiles can switch on when a game starts, and macros can be put on keys,
mouse buttons and wheel buttons.

%prep
%autosetup -n %{name}-%{version}

%build

%install
sh paket/dateien.sh %{buildroot} %{_libexecdir}/keytrid
python3 -m compileall -q -d %{_datadir}/keytrid %{buildroot}%{_datadir}/keytrid

%post
%{_libexecdir}/keytrid/refresh-menus >/dev/null 2>&1 || :
modprobe -q uinput >/dev/null 2>&1 || :
if [ -d /run/udev ]; then
    udevadm control --reload-rules >/dev/null 2>&1 || :
    udevadm trigger --action=change --subsystem-match=hidraw --subsystem-match=misc --subsystem-match=hid >/dev/null 2>&1 || :
fi

%postun
if [ "$1" -eq 0 ]; then
    rm -f /etc/udev/rules.d/70-keytrid.rules /etc/udev/rules.d/70-keytrid-tippen.rules /etc/modules-load.d/keytrid.conf
    [ ! -d /run/udev ] || udevadm control --reload-rules >/dev/null 2>&1 || :
fi

%files
%license LICENSE
%doc README.md
%{_bindir}/keytrid
%{_datadir}/keytrid
%{_libexecdir}/keytrid
%{_datadir}/applications/keytrid.desktop
%{_datadir}/icons/hicolor/*/apps/keytrid.*
%{_datadir}/metainfo/io.github.epiklal.keytrid.metainfo.xml
/usr/lib/udev/rules.d/70-keytrid.rules
/usr/lib/modules-load.d/keytrid.conf

%changelog
* Wed Dec 30 2026 Epiklal <Epiklal@users.noreply.github.com> - 0.10.0-1
- See https://github.com/Epiklal/keytrid/releases

* Fri Dec 25 2026 Epiklal <Epiklal@users.noreply.github.com> - 0.9.0-1
- First release
