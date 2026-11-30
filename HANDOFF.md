# Handover: Sammelalbum (trading-card collection tracker)

You are picking up a small web app that Robert (GitHub: `pancetta`) built with Claude in the claude.ai app on 2026-11-29. He now wants it in a GitHub repository under his account and will continue developing it with you in Claude Code. Read this file first, then `app/index.html`.

## What it is

A mobile-first web app (German interface) that lets Robert's kids keep track of their football trading cards: one separate collection per child. For each card set it shows what they have, what's missing and what they have doubled, and it makes swap lists. Two sets are included:

| Set id | Set | Cards | Sources for the checklist |
|---|---|---|---|
| `ma2627` | Topps Match Attax UEFA Club Competitions 2026/27 | 559 | diamondcardsonline.com checklist (15 Sep 2026), cross-checked with checklistinsider.com |
| `ax2027` | Panini Adrenalyn XL FIFA 365 2027 | 877 | faltan.app checklist (877 cards in 23 sections), swapio.eu for card names 1–477 |

The users are children on an iPhone and an iPad. Speed of entry beats features: the main path is typing card numbers after opening a pack.

## Current state

- **Live version:** published as a claude.ai artifact, private to Robert: https://claude.ai/artifact/J3qWgSQYpoRUeCg1411PBw (slug `8a10bdbd-6da1-4c42-9ec5-9c72513cd6f2`). The kids may already have entered cards there; see "Moving existing data" below.
- **Tested:** in headless Chrome with a fake claude.ai runtime (`tools/test_app.py`). **Not yet tested:** on a real iPhone or iPad, and photo scanning with real card photos.
- **Since moved to Claude Code (2026-11-29):** public repo `pancetta/sammelalbum` (GPL-3.0), GitHub Pages serves `app/` via `.github/workflows/pages.yml`.
- **Checklists are private.** The source sites don't permit republishing (Checklist Insider and Faltan forbid copying; Swapio and Diamond Cards give no permission), so `checklists/` and `app/data/` are gitignored, kept in a private repo, and the Pages workflow deletes `app/data` before deploying. The app loads `data/checklists.json` if present, otherwise asks each device for the file once and keeps it in `localStorage` (`sa-sets`).
- **Decided:** no sync between devices (local storage plus backup/restore for moving to a new device); photo scanning off claude.ai: Tesseract.js was tried on real card photos and rejected (missed the number on a foil card, many false numbers, slow). Instead the app shows a hint on iPhone/iPad to use iOS's built-in "Text scannen" in the entry field. The claude.ai scan (`use('sample')`) stays for when the app runs there.

## Repository layout

```
app/index.html          the whole app: HTML, CSS and JS in one file (~450 lines, no build step)
app/data/checklists.json  generated, all sets in one file (gitignored, private)
checklists/             private repo: sets.json (set details, colour, credit) and <setId>.txt
tools/build_data.py     txt -> JSON; checks the card count and that no two codes collide
tools/test_app.py       Playwright end-to-end test with a mocked window.claude (db + sample)
```

Rebuild the data with `python3 tools/build_data.py`. Run the test with `pip install playwright && playwright install chromium && python3 tools/test_app.py`, or set `CHROME_PATH` to use an installed Chrome. The test writes screenshots to `shots/`, which is in `.gitignore`. The one expected console error is a 404 for the favicon.

### Checklist format (`checklists/*.txt`)

```
# <sectionKey>|<Section label>
<code>|<player>|<team>|<optional tag>
```

- `checklists/sets.json` sets `expect` per set (559 / 877). If you add or remove cards, update `expect`.
- In the JSON, each card is a row: `[code, name, team, sectionIndex, tag?]`. `checklists/sets.json` adds `title`, `short`, `maker`, `color`, `credit`, `parallels`, and `off` (sections that don't count toward progress by default).
- **Code normalisation**, the same in Python and JS (`norm()`): uppercase, remove spaces, `-`, `_` and `.`, and strip leading zeros from runs of digits. So `XXL-007`, `xxl7` and `XXL 7` all match the same card. The build fails if two codes in one set would normalise to the same key.

## How the app works (`app/index.html`)

- **State:** `kids` is an array of `{id, name, created, sets: {<setId>: {c: {code: count}, p: {code: [parallel…]}, off: [sectionKey…]}}}`. Only counts above 0 are stored. `p` holds the rare colour versions (Match Attax base cards only: aqua, yellow, pink, gold, black).
- **Saving (the part that has to change for GitHub):** it uses claude.ai artifact capabilities through `window.claude.use(...)`:
  - `use('db')`: a collection `kids`, one document per child. It listens with `onSnapshot` and writes with `doc('kids/<id>').set(...)`, debounced by 700 ms with one write in flight per document. It also flushes on `visibilitychange` and `pagehide`. The `docsOf()` helper accepts more than one snapshot shape, because the exact API shape wasn't documented.
  - If `db` is missing (the page is signed out, or not running on claude.ai), it falls back to `localStorage` key `sa-kids` and shows "Nur auf diesem Gerät gespeichert" (only saved on this device). UI choices are stored in `sa-ui`.
  - `use('sample')`: photo scanning. It sends a downscaled JPEG (max 1600 px) plus a prompt to Claude and expects back `{"cards":[{code,name,team,variant}]}`. The app matches each result by code, or by surname if there's no code, and shows a confirmation dialog before adding anything.
- **Entry parsing (`parseCodes`):** splits on whitespace, commas and semicolons. A purely numeric `a-b` is a range, capped at 100 cards. A letters-only token joins with the next one, so `GH 1` becomes `GH1`. The +/− buttons switch between adding and removing.
- **Views:** Sammlung (grid by section; big sections are grouped by team; filter and search), Tauschen (want/have list to copy, plus a sibling view of who can give what to whom), Einstellungen (which sections count, rename/delete a child, backup to text and restore).
- **Constraints from the artifact sandbox** that no longer apply off claude.ai: no `alert`/`confirm` (confirmations are built into the page), no downloads, no camera API (it uses `<input type=file capture>`), and network access only to allowlisted CDNs.

## Decisions to make with Robert before building

Ask Robert about these; don't pick for him:

1. **Repository name and visibility.** Suggested name: `sammelalbum`. Public or private? If public, keep the kids' real data and names out of the repo; the code has none at the moment, and the test uses made-up names.
2. **Hosting.** GitHub Pages works as is for the static files.
3. **Syncing between devices once off claude.ai.** `window.claude` won't exist, so the app falls back to saving only on each device. Options: (a) one device per child with only local saving plus the text backup; (b) a small backend such as Supabase, Firebase or PocketBase on his NAS, with a simple family login; (c) keep the claude.ai artifact as the place the family uses, and treat GitHub as source and backup. The storage code is in one place (the `store` object, `initStore`, `persist`, `flush`, `removeKid`), so a pluggable adapter is a small refactor.
4. **Photo scanning once off claude.ai.** `use('sample')` won't exist. Options: on-device text recognition (for example Tesseract.js, which struggles with foil cards), or a small proxy holding the API key (for example a Cloudflare Worker, or something on his NAS) that calls a vision model. Never put an API key in the client. The research center's model endpoint exists, but personal use of it would need checking first.
5. **Licence** for the code. The checklists are compiled from third-party sites: keep the attribution in the page footer and in the README, and don't add card images.

## Moving existing data

If the kids have used the claude.ai version: in that version, go to Einstellungen → Sicherung kopieren, which copies `{"v":1,"kids":[…]}`. In the new version, paste it under Einstellungen → Wiederherstellen. The GitHub version also saves and loads the same format as a file (Einstellungen → Sicherung, or "Sicherung laden" on the welcome screen), and shows "Sicherung machen!" in the status line when there are cards and no backup for 14 days. Keep this format, or write a converter, if the schema changes.

## Known gaps and ideas, roughly in priority order

- Test on a real iPhone and iPad (Safari): `<dialog>`, the file input with `capture`, and typing on the numeric keypad.
- Check the corrected card numbers against real cards. The source listed 339 and 447 twice and had no 338 or 446; the app has 338 Nuno Mendes (Attax Master), 339 João Neves, 446 Bremer and 447 Khéphren Thuram.
- Match Attax has Mirror Foil and Rainbow Foil versions, which aren't modelled. Adrenalyn 2027 rare versions aren't modelled either, because no list was found.
- More sets will come during the season (Match Attax Extra in spring, Adrenalyn updates). Adding one means a new `checklists/<id>.txt`, and an entry in `checklists/sets.json`; the app picks up whatever sets the file contains.
- Done: team colours (band on each tile, swatch in team headers), emoji flags for national teams (`checklists/teams.json`, built into `checklists.json` as `teams`), rarity styling per section (`rarity` 1 besonders / 2 selten / 3 super selten and a short `note` such as pack odds or "nur in Mega Tins" in `sets.json`; only sourced sections get a tier, except Adrenalyn XXL/Premium/Premium Gold, which are estimates; sources in the checklists README), a glow for new cards and confetti when a section is complete. Card images are deliberately not used (copyright).
- Done: pack opening (dialog, cards flip with NEU!/DOPPELT, entered at once so undo works), album view (`st.lay`, pages of 9 per section, scroll-snap swipe), Erfolge tab (achievements in `ACH`, unlocked ids stored per child in `k.ach[setId]` so each is celebrated once; first check after load is silent; team progress rings), swapping with friends (`swapCode`/`readSwap`: `SA1|set|cardCount|name|haveBits|dupBits`, base64url; shown as QR via vendored qrcode-generator, read with vendored jsQR from the camera, or pasted as text; each side enters its own half), offline start (`app/sw.js`, cache-first with background refresh; bump `CACHE` when the file list changes). Updates: the service worker compares the stored page with the server's and posts `update`; the app then shows "Neue Version da · Jetzt laden". It checks on start, when it comes back to the foreground, and via Einstellungen → App → "Nach Update suchen". Don't use `content-visibility` on the sections: every tap re-renders the list, and the placeholder heights made the page jump (test covers it). Tile names come from `shortName()`: surname with particles, "Vini Jr.", or `cardname` in `sets.json`. The test covers all of these; the camera itself and the offline start in WebKit are not covered by automated tests.
- Done: on iPhone/iPad in Safari (not as home-screen app) a notice asks to add the app to the home screen, because Safari deletes website data after 7 days without a visit and home-screen apps are exempt; it offers a backup first (the home-screen app has separate storage). A failed save on the device shows in the status line. Tests run in Chromium and WebKit (`BROWSER=webkit`).
- Done: fonts are self-hosted in `app/fonts/` (latin and latin-ext subsets, OFL), so the page contacts no third-party host; the test fails if it does. Favicon, icons and web-app manifest are in `app/`.
- A few checklist names were fixed by hand where the sources had obvious typos, and a few teams are blank (World Cup 2026 Stars and other insert sections). Fine for now.

## Working preferences

- Robert is a research software engineer and comfortable with git, Python and the command line. Talk to him in English; the app's screens stay German for the kids.
- Commit or push only when he asks. Use `gh` for GitHub.
