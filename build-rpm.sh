#!/usr/bin/env bash
# Builds dist/keytrid-VERSION-1.noarch.rpm.  ./build-rpm.sh [--docker] [VERSION]
# Needs rpmbuild, or Docker with --docker.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ "${1:-}" == "--docker" ]]; then
    shift
    exec docker run --rm -v "$PWD:/src" -w /src -e IDS="$(id -u):$(id -g)" fedora:latest sh -c '
        dnf -y -q install rpm-build python3 systemd-rpm-macros >/dev/null || { echo "The build tools could not be installed" >&2; exit 1; }
        ./build-rpm.sh "$@"; rc=$?; chown -R "$IDS" build dist; exit $rc' sh "$@"
fi
VERSION="${1:-$(python3 -B -c 'from keytrid.name import VERSION; print(VERSION)')}"
VERSION="${VERSION//-/.}"
STAGE=build/rpm
rm -rf "$STAGE"
mkdir -p "$STAGE/SOURCES" dist
tar -czf "$STAGE/SOURCES/keytrid-$VERSION.tar.gz" --exclude=__pycache__ --transform "s|^|keytrid-$VERSION/|" keytrid paket LICENSE README.md
rpmbuild -bb --quiet paket/rpm/keytrid.spec --define "_topdir $PWD/$STAGE" --define "pkg_version $VERSION" --define "dist %{nil}"
cp "$STAGE"/RPMS/noarch/*.rpm dist/
