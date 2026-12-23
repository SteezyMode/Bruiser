# Bruiser on Deck

[← All projects](../) · [Download ZIP](https://github.com/SteezyMode/Bruiser-Recovery/archive/refs/heads/main.zip) · [Controls](#controls) · [Source](src/)

**December 23, 2026** · Household build for SteamOS. One installer includes the dashboard, Moonlight profiles, power controls, Jellyfin in fullscreen Chromium, native Downloads and five Steam artwork files.

## Restore from the OptiPlex

1. Close Bruiser on the Deck. On a fresh Deck, sign into Tailscale, enable Tailscale SSH, pair Moonlight with Wolf and install Chromium as a user Flatpak. The existing OptiPlex owner service and household media URLs must still be available.
2. Download the ZIP above on the OptiPlex. Extract it and open a terminal inside **Bruiser-Recovery-main**.
3. Run the command below. If the Deck name fails, use the Deck address from `tailscale status` in place of `steamdeck`.

```bash
bash bruiser-on-deck/install.sh --remote deck@steamdeck
```

**Installing directly on the Deck?** From the same extracted directory run `bash bruiser-on-deck/install.sh` as the deck user. No sudo needed. Both installation methods replace the launcher files and leave saved stream preferences and the Chromium profile in place.

## First launch

Open **Bruiser on Deck** in Desktop Mode. Add it to Steam as a non-Steam game once. Keep the standard gamepad layout. If artwork is missing, exit Steam fully, run the command below on the Deck and reopen Steam.

```bash
python3 ~/.local/share/bruiser-deck/install_art.py
```

If you already have a shortcut, reuse it. The installer reads shortcut IDs and backs up any different artwork it replaces. Moonlight pairing, Tailscale sessions, custom bitrates and Jellyfin sign-in are local to each Deck.

## Controls

| Screen | Buttons |
| --- | --- |
| Dashboard | D-pad to move, A to open, LB/RB to change profile, B to quit |
| Power caps | Select CPU or GPU, left/right to adjust, A to apply, X to refresh. Changes affect the host for everyone. |
| Videos | X to play or pause, triggers to seek 10 seconds, bumpers for previous/next, B to go back or leave Home, View + Menu to exit |
| Downloads | X to search, Y to refresh, A to manage, B to go back |
| Search | LB/RB for category, A to type, R2 for space, X to erase, L2 to clear, Y to search. Steam + X opens the Steam keyboard. |

## Maintenance

The Deck needs Python 3, SDL2, Cairo and Tailscale. Games use Moonlight. Videos uses the user Flatpak of Chromium. The installer runs simulated launcher and Downloads tests before copying files. No server changes are made.

- [Launcher and dashboard](src/deck.py)
- [Downloads](src/downloads-deck/transfers.py)
- [Jellyfin controller mapping](src/pad/buttons.js)
- [Steam artwork](src/artwork/)
- [Installer](install.sh)

To test changes from the `src` directory, run `SDL_VIDEODRIVER=dummy python3 test.py`, `python3 test_downloads.py` and `node padtest.js`. Node is only needed for the controller test. These checks use simulated inputs and responses. Test playback and streaming on the Deck after changes.
