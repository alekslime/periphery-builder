#!/usr/bin/env bash
# Puts the GNOME extensions Periphery ships into a rootfs, for every user.
# Versions are pinned and checked, so a build never picks up something new.
set -euo pipefail
ROOTFS="${1:?usage: get-extensions.sh ROOTFS}"

fetch() { # uuid, version tag on extensions.gnome.org, sha256
    local dir="$ROOTFS/usr/share/gnome-shell/extensions/$1" zip
    zip="$(mktemp)"
    curl -fsSL --retry 3 -o "$zip" "https://extensions.gnome.org/download-extension/$1.shell-extension.zip?version_tag=$2"
    echo "$3  $zip" | sha256sum -c --quiet
    rm -rf "$dir"
    mkdir -p "$dir"
    python3 -m zipfile -e "$zip" "$dir"
    rm -f "$zip"
    # Our defaults (90_periphery.gschema.override) only reach schemas in the main
    # directory, and an extension prefers its own copy if it has one.
    mv "$dir"/schemas/*.gschema.xml "$ROOTFS/usr/share/glib-2.0/schemas/"
    rm -r "$dir/schemas"
    chmod -R a+rX "$dir" "$ROOTFS/usr/share/glib-2.0/schemas"
    echo "    $1"
}

fetch blur-my-shell@aunetx 80569 d59eddfe41c3e9c4ef770a93299066a2e92ee65d81415eae069ba5633a0caf0a
fetch burn-my-windows@schneegans.github.com 75536 49369e63f0d312ed2974afbc241102cd2e8958e0701b374cfd9d6c830586136f
