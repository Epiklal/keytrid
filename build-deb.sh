#!/usr/bin/env bash
# Builds dist/keytrid_VERSION_all.deb.  ./build-deb.sh [VERSION]
# Needs only dpkg-deb and python3.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
VERSION="${1:-$(python3 -B -c 'from keytrid.name import VERSION; print(VERSION)')}"
MAINTAINER="${MAINTAINER:-Epiklal <Epiklal@users.noreply.github.com>}"
STAGE=build/deb
DEB="dist/keytrid_${VERSION}_all.deb"

rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" "$STAGE/usr/share/doc/keytrid" dist
sh paket/dateien.sh "$STAGE" /usr/libexec/keytrid
install -m 755 paket/debian/setup-venv "$STAGE/usr/libexec/keytrid/setup-venv"
install -m 755 paket/debian/postinst paket/debian/prerm paket/debian/postrm "$STAGE/DEBIAN/"
install -m 644 paket/debian/copyright "$STAGE/usr/share/doc/keytrid/copyright"
printf 'keytrid (%s) unstable; urgency=medium\n\n  * See https://github.com/Epiklal/keytrid/releases\n\n -- %s  %s\n' \
    "$VERSION" "$MAINTAINER" "$(date -R)" | gzip -9n > "$STAGE/usr/share/doc/keytrid/changelog.gz"
find "$STAGE" -type d -exec chmod 755 {} +
SIZE="$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)"
sed -e "s|@VERSION@|$VERSION|" -e "s|@INSTALLED_SIZE@|$SIZE|" -e "s|@MAINTAINER@|$MAINTAINER|" paket/debian/control.in > "$STAGE/DEBIAN/control"
(cd "$STAGE" && find . -type f ! -path './DEBIAN/*' -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' md5sum) > "$STAGE/DEBIAN/md5sums"
dpkg-deb --build --root-owner-group "$STAGE" "$DEB"
