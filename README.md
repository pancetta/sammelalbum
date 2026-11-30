# Sammelalbum

A small web app for kids to track their football trading card collections: one collection per child, showing what they have, what's missing and what's doubled, with swap lists. The interface is in German.

Features: quick entry by card number, pack opening with card flips, list or album view (9 cards per page, swipe to turn), team colours and rarity, achievements and progress per team, swap lists, swapping with siblings and with friends by QR code (or the code as text), backup to a file. Once opened, it also starts offline (service worker).

This is an unofficial fan project, not affiliated with Topps, Panini, UEFA or FIFA. Trademarks belong to their owners.

## Checklists are not included

The card checklists are compiled from third-party sites that don't allow republishing them, so they are **not** in this repository or on the published site. They are kept in a separate private repository and used privately.

- **On a device:** the app asks for a checklist file (`checklists.json`) once, and keeps it in the browser. Einstellungen → Checklisten loads a newer file.
- **Locally:** clone the private checklists into `checklists/` (ignored by git) and run `python3 tools/build_data.py`. That writes `app/data/checklists.json` (also ignored), which the app loads automatically, and which is the file to give to each device.

Checklist format (`checklists/<setId>.txt`, plus set details in `checklists/sets.json`, including optional `rarity` tiers 1–3 and a `note` (pack odds, where to get) per section, an optional `cardname` per card code where the tile should show a different name than the surname, for example `{"56": "Amad"}`, and optional team colours and flags in `checklists/teams.json`):

```
# <sectionKey>|<Section label>
<code>|<player>|<team>|<optional tag>
```

## Run locally

```
python3 -m http.server -d app 8000
```

Then open http://localhost:8000. Collections are saved in the browser on that device. Einstellungen → Sicherung saves them as a file (or copies them as text); on a new device, "Sicherung laden" on the first screen restores them.

On iPhone/iPad, add the site to the home screen: Safari may clear a website's data after 7 days without a visit, home-screen apps are exempt. The home-screen app has its own storage, separate from Safari, so load the checklist file and the backup again there.

## Test

Needs the private checklists in `checklists/` (see above).

```
pip install playwright && playwright install chromium
python3 tools/build_data.py && python3 tools/test_app.py
```

To run it in Safari's engine too: `playwright install webkit`, then `BROWSER=webkit python3 tools/test_app.py`.

See `HANDOFF.md` for architecture notes.

## Licence

Code: GPL-3.0, see `LICENSE`.

QR codes: [qrcode-generator](https://github.com/kazuhikoarase/qrcode-generator) 2.0.4 (MIT) and [jsQR](https://github.com/cozmo/jsQR) 1.4.0 (Apache-2.0), in `app/vendor/` with their licences.

Fonts: Barlow and Barlow Condensed by The Barlow Project Authors, SIL Open Font License 1.1 (`app/fonts/OFL.txt`), served with the site.
