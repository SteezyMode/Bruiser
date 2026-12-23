#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
if [[ ${1:-} == --remote ]]; then
    : "${2:?Supply deck@STEAM_DECK_IP}"
    tar --exclude=__pycache__ -czf - install.sh src | tailscale ssh "$2" 'set -eu; dir=$(mktemp -d); trap "rm -rf -- \"$dir\"" EXIT; cd "$dir"; tar xzf -; bash install.sh'
    exit
fi
if [[ $EUID == 0 ]]; then echo 'Run as the Deck user without sudo.'; exit 1; fi
cd src
export PATH="$PATH:/opt/tailscale:/usr/local/bin:/usr/bin"
export PYTHONDONTWRITEBYTECODE=1
SDL_VIDEODRIVER=dummy python3 test.py
python3 test_downloads.py
dir="$HOME/.local/share/bruiser-deck"
apps="$HOME/.local/share/applications"
ext="$HOME/.var/app/org.chromium.Chromium/config/bruiser-buttons"
mkdir -p "$dir/artwork" "$dir/downloads-deck" "$apps" "$ext"
install -m 600 deck.py find-personal-server.py personal-*.py install_art.py tray.png "$dir/"
install -m 700 Bruiser-Deck "$dir/"
install -m 600 downloads-deck/*.py "$dir/downloads-deck/"
install -m 600 artwork/*.png "$dir/artwork/"
install -m 600 pad/{buttons.js,exit.js,manifest.json} "$ext/"
python3 "$dir/install_art.py"
cat > "$apps/bruiser-deck.desktop" <<EOF
[Desktop Entry]
Name=Bruiser on Deck
Type=Application
Exec="$dir/Bruiser-Deck"
Icon=$dir/tray.png
Terminal=false
Categories=Game;
EOF
chmod 700 "$apps/bruiser-deck.desktop"
if [[ -d "$HOME/Desktop" && ! -e "$HOME/Desktop/Bruiser on Deck.desktop" ]]; then
    cp "$apps/bruiser-deck.desktop" "$HOME/Desktop/Bruiser on Deck.desktop"
fi
echo 'Installed Bruiser on Deck.'
command -v tailscale >/dev/null || echo 'Sign in to Tailscale before connecting.'
flatpak info --user org.chromium.Chromium >/dev/null 2>&1 || echo 'Videos needs the user Flatpak of Chromium.'
flatpak info com.moonlight_stream.Moonlight >/dev/null 2>&1 || command -v moonlight >/dev/null || echo 'Install Moonlight and pair with Wolf.'
