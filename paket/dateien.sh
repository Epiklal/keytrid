#!/bin/sh
# Copies the files all packages share.  dateien.sh TARGET LIBEXEC
# Run from the root of the repository. LIBEXEC is /usr/libexec/keytrid or /usr/lib/keytrid.
set -eu
ziel=$1 libexec=$2
share=$ziel/usr/share/keytrid
install -d "$share" "$ziel/usr/bin" "$ziel$libexec" "$ziel/usr/lib/udev/rules.d"
cp -r keytrid "$share/"
cp paket/__main__.py "$share/"
find "$share" -name __pycache__ -type d -prune -exec rm -rf {} +
find "$share" -type d -exec chmod 755 {} +
find "$share" -type f -exec chmod 644 {} +
install -m 755 paket/keytrid "$ziel/usr/bin/keytrid"
install -m 755 paket/refresh-menus "$ziel$libexec/refresh-menus"
python3 -B -m keytrid.zugriff geraete > "$ziel/usr/lib/udev/rules.d/70-keytrid.rules"
chmod 644 "$ziel/usr/lib/udev/rules.d/70-keytrid.rules"
install -d "$ziel/usr/lib/modules-load.d"
echo uinput > "$ziel/usr/lib/modules-load.d/keytrid.conf"
chmod 644 "$ziel/usr/lib/modules-load.d/keytrid.conf"
install -Dm644 paket/keytrid.desktop "$ziel/usr/share/applications/keytrid.desktop"
install -Dm644 paket/io.github.epiklal.keytrid.metainfo.xml "$ziel/usr/share/metainfo/io.github.epiklal.keytrid.metainfo.xml"
install -Dm644 paket/keytrid.svg "$ziel/usr/share/icons/hicolor/scalable/apps/keytrid.svg"
for n in 22 24 32 48 64 128 256; do
    install -Dm644 "keytrid/ui/logo/$n.png" "$ziel/usr/share/icons/hicolor/${n}x$n/apps/keytrid.png"
done
