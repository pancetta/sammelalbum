# Sammelalbum

A small web app for kids to track their football trading card collections: one collection per child, showing what they have, what's missing and what's doubled, with swap lists. The interface is in German.

This is an unofficial fan project, not affiliated with Topps, Panini, UEFA or FIFA. Trademarks belong to their owners.

## Checklists are not included

The card checklists are compiled from third-party sites that don't allow republishing them, so they are **not** in this repository or on the published site. They are kept in a separate private repository and used privately.

- **On a device:** the app asks for a checklist file (`checklists.json`) once, and keeps it in the browser. Einstellungen → Checklisten loads a newer file.
- **Locally:** clone the private checklists into `checklists/` (ignored by git) and run `python3 tools/build_data.py`. That writes `app/data/checklists.json` (also ignored), which the app loads automatically, and which is the file to give to each device.

Checklist format (`checklists/<setId>.txt`, plus set details in `checklists/sets.json`):

```
# <sectionKey>|<Section label>
<code>|<player>|<team>|<optional tag>
```

## Run locally

```
python3 -m http.server -d app 8000
```

Then open http://localhost:8000. Collections are saved in the browser on that device; Einstellungen → Sicherung copies them as text for moving to another device.

## Test

Needs the private checklists in `checklists/` (see above).

```
pip install playwright && playwright install chromium
python3 tools/build_data.py && python3 tools/test_app.py
```

See `HANDOFF.md` for architecture notes.

## Licence

Code: GPL-3.0, see `LICENSE`.
