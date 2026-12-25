#!/bin/sh
# Installs Keytrid for the current user, without root:  ./install.sh
# Remove it again:  ./install.sh --remove   (settings in ~/.config/keytrid stay)
# Needs Python 3.10 or newer, PySide6 and python-evdev.
set -eu
cd "$(dirname "$0")"
daten="${XDG_DATA_HOME:-$HOME/.local/share}"
programm="$daten/keytrid/app"
befehl="$HOME/.local/bin/keytrid"

if [ "${1:-}" = --remove ]; then
    rm -rf "$programm"
    rm -f "$befehl" "$daten/applications/keytrid.desktop" "$daten"/icons/hicolor/*/apps/keytrid.png "$daten/icons/hicolor/scalable/apps/keytrid.svg"
    echo "Removed. Your settings are still in ${XDG_CONFIG_HOME:-$HOME/.config}/keytrid."
    if ls /etc/udev/rules.d/70-keytrid*.rules >/dev/null 2>&1; then
        echo "The access rule stays until you remove it:"
        echo "    sudo rm -f /etc/udev/rules.d/70-keytrid*.rules /etc/modules-load.d/keytrid.conf"
    fi
    exit 0
fi

python3 - <<'EOF' || exit 1
import importlib.util, sys
if sys.version_info < (3, 10):
    sys.exit("Keytrid needs Python 3.10 or newer.")
fehlt = [n for n in ("PySide6", "evdev") if importlib.util.find_spec(n) is None]
if fehlt:
    sys.exit("Missing Python modules: " + ", ".join(fehlt) + ". Install them with your package manager first.")
EOF

rm -rf "$programm"
mkdir -p "$programm" "$HOME/.local/bin" "$daten/applications"
cp -r keytrid "$programm/"
cp paket/__main__.py "$programm/"
find "$programm" -name __pycache__ -type d -prune -exec rm -rf {} +
printf '#!/bin/sh\nexec python3 "%s" "$@"\n' "$programm" > "$befehl"
chmod +x "$befehl"
sed "s|^Exec=keytrid|Exec=$befehl|" paket/keytrid.desktop > "$daten/applications/keytrid.desktop"
mkdir -p "$daten/icons/hicolor/scalable/apps"
cp paket/keytrid.svg "$daten/icons/hicolor/scalable/apps/"
for n in 22 24 32 48 64 128 256; do
    mkdir -p "$daten/icons/hicolor/${n}x$n/apps"
    cp "keytrid/ui/logo/$n.png" "$daten/icons/hicolor/${n}x$n/apps/keytrid.png"
done
update-desktop-database "$daten/applications" 2>/dev/null || true
if command -v kbuildsycoca6 >/dev/null; then kbuildsycoca6 >/dev/null 2>&1 || true; fi
echo "Installed. Start Keytrid from the application menu or with: $befehl"
