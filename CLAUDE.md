# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Windows-only automation helper for the game SilverPalace (白銀之城). One Tk window drives two independent bots:

- **競秘 · 紅藤秘弈** (a poker-like roguelike card mode): `campaign.py` → `pilot.py`
- **咖啡工坊** (coffee minigame): `coffee.py`

User-facing text, log lines, error messages and docs are Traditional Chinese (Taiwan wording: 視窗, 滑鼠, 解析度); code comments are English. Game text the bot matches is the exception: it stays Simplified (see `look.py` below).

## Layout

- `src/silverpalace/` — the package (src layout). Modules import each other relatively (`from . import look, capture`). Data files ship inside it: `templates/` (card rank glyphs), `coffee_ui/` (coffee screen templates), `ocr_server.ps1`, `icon_public.*`.
- `tests/` — pytest (the files are `unittest` classes).
- `packaging/` — `entry.py` (PyInstaller entry), `launcher.py` (single-file launcher), `package_release.py` (bundle validation and zip), `make_icon.py`.
- `build.ps1` — PyInstaller build. `.github/workflows/` — `ci.yml`, `release.yml`.

## Commands

Everything goes through **uv**; do not use pip. The environment is locked in `uv.lock` (Python 3.11).

```powershell
uv sync                                   # create/update .venv from uv.lock
uv run pytest                             # all tests
uv run pytest tests/test_strategy.py     # one file
uv run pytest tests/test_strategy.py::StrategyTests::test_last_discard   # one test
uv run ruff check .                       # lint
uv run ruff format .                      # format (CI runs `ruff format --check`)
uv add <package>                          # add a runtime dependency (updates pyproject.toml and uv.lock)

uv run silverpalace                       # open the UI (prompts UAC)
uv run python -m silverpalace --preview   # UI only: no elevation, start/stop do nothing
uv run python -m silverpalace selftest    # imports every part, checks data files; report in %TEMP%\sp_selftest.txt
uv build                                  # wheel + sdist into dist\
powershell -ExecutionPolicy Bypass -File build.ps1 -Public   # release zip + single-file exe into dist_public\
```

Tests mock the game window, OCR and clicks, so they run without the game.

**Do not run `python -m silverpalace card|coffee|clicker` or `silverpalace-game play/discard/click` to "try it out".** They act on the real game if it is open: they pull its window to the foreground and may click. Only run them when the user asks.

Read-only debugging against a running game (needs the elevated clicker up; see HANDOFF.md §7):

```powershell
uv run silverpalace-game look     # status, recognised hand, top 3 suggested plays
uv run silverpalace-game text     # OCR lines with client coordinates
```

## Architecture

### Process model

The game runs as administrator, so input only reaches it from elevated processes.

- `__main__.py` is the single entry point: no argument opens the window (`app.main`), a mode word (`card`, `clicker`, `coffee`, `selftest`) runs one part. The same dispatch serves `python -m silverpalace`, the `silverpalace` script and the frozen `SilverPalace.exe`. `paths.command(mode)` builds the right command line for either.
- `app.py` elevates itself once at startup (UAC), then spawns the parts as **separate processes** and watches their log files. It never imports bot logic into the UI process.
- `clicker.py` is an elevated TCP service on `127.0.0.1:47321`, one JSON command per connection: `click` / `drag` / `move` / `focus` / `ping` / `quit`, plus `frame`, which returns a `PrintWindow` PNG so capture works while the game is covered. It steals foreground for a click and hands focus/cursor back after 8 s idle. `act.py` is the client.
- `campaign.py` (card bot) never touches the mouse itself: all input goes through `act.act(...)` to the clicker.
- `coffee.py` is self-contained: its own capture (`ImageGrab`), its own clicks. It requires the game in the foreground.

`paths.py` defines the two roots. `RESOURCES` is the package directory (read-only data). `DATA` is where runtime files go: the exe's folder when frozen, `%LOCALAPPDATA%\SilverPalace\data` from source. Never write next to the modules.

Stop signals: F8 (polled via `GetAsyncKeyState`), `DATA/card.stop` for the card bot, `DATA/stop.flag` for coffee. `Local\SilverPalaceCampaign` mutex + `campaign.pid` keep the card bot single-instance.

### Card bot pipeline

```
capture.grab ──► look.look (OCR lines with client-px centres) ──► campaign._main  (menu pages)
                                                                    └► pilot.run   (in-match pages)
                 recog.read_hand (templates + HSV suit)  ──► pilot.hand ──► strategy.plan ──► advise.solve/evaluate ──► score.classify
                                                             pilot.shop ──► market.offers (allowlist + weights)
```

- `capture.py` — finds the window, enforces a **1920×1080 client area** (`SIZE`), prefers the clicker's background frame and falls back to a screen grab. Errors prefixed `SIZE_ERR` make `campaign` stop instead of retry.
- `look.py` — text via the OCR built into Windows, through one persistent PowerShell process (`ocr_server.ps1`), restarted once on failure. Returns `dict(t, cx, cy)` lines. Drops anything in the UID corner. The game language (`zh-Hans-CN` or `zh-Hant-TW`) is the UI checkbox, stored in `DATA/language.txt` and read by `look.language()`. `look.look` passes every line through `look.simplify` (Windows `LCMapStringEx` plus the small `EXTRA` table), so **all text matching everywhere else is written in Simplified only** — never add Traditional literals for game text (page words, button names, knower and hand names, the `牌型`/`分数` dict keys) to `campaign`/`pilot`/`market`/`advise`/`score`; if a Traditional character comes through unconverted, add it to `EXTRA`. The bot's own words in `log(...)` and `SystemExit(...)` are Traditional, so a log line mixes both; `app.traditional` converts every line before the window parses and shows it (which also covers logs written by older versions). Needs the matching OCR language installed; without it raises `SystemExit` prefixed `LANG_ERR`, which `campaign` treats as a stop. Number crops ask for `en-US` and fall back to the game language.
- `campaign.py` — a page state machine: each loop OCRs the screen, matches a known menu page by its text, clicks, and `continue`s; anything unrecognised falls through to `pilot.run()`. Owns the retry/stop policy (5 losses in a row, 6 errors, 90 s without a click, 45 s log-silence watchdog that dumps `hang_trace.txt` and interrupts the main thread via `KeyboardInterrupt`).
- `pilot.py` — in-match loop: hand, shop, round banner, win page. Returns to `campaign` when it sees a settlement page.
- `recog.py` — hand layout from brightness, rank by template match against `templates/<RANK>_<n>.png` (40×36 glyphs), suit by HSV hue. Cards are strings like `AM`, `TS` (suits M 月牙, R 蔷薇, S 雪花, F 羽毛; `T` = 10).
- `strategy.py` (play vs. discard, Monte-Carlo draw evaluation), `advise.py` (scoring with held 知情者 effects, exhaustive best play), `market.py` (`WEIGHTS` allowlist for knowers, `LAGER` upgrades), `score.py` (hand classification and base table) are pure: no GUI, no I/O beyond `state.json`. This is where the unit tests concentrate.
- `game.py` — shared primitives (`hand`, `select`, `money`, `price`, `read_num`, button constants) plus the debugging CLI.
- `target_guard.py` — target-score re-read logic shared by `pilot` and tests.

### Coffee bot

`coffee.py` matches fixed screen regions against `coffee_ui/<name>.png` (BGR templates cut from 1920×1080 frames). `XY` in `coffee.py` gives each template's top-left position; `mark` and `arrow` are searched for instead. To add a template: save the PNG crop, add its position to `XY`. The templates are crops of the Simplified Chinese UI, so coffee does not work on a Traditional Chinese client.

### Runtime files (in `DATA`, never in the repo)

`state.json` (current run: knowers, levels, plays/discards, verified target; written atomically via `next.json`), `character.json` (per-character deck rules such as `no_face`), `auto.log` (decision log the UI tails), `pilot_run.txt` (raw stdout), `clicker.log`, `hang_trace.txt`, `<mode>_error.txt`, `coffee.log`, `running.flag`. Screenshots go to `%TEMP%\sp_*.png`.

## Project rules

- **No models, no ML runtimes.** Text is read by Windows OCR, everything else by template matching. Runtime dependencies are `numpy`, `opencv-python-headless`, `pillow`; think hard before adding a fourth. `package_release.validate` fails the release if the bundle contains `torch`, `onnxruntime`, similar modules, or `.onnx` / `.pt` / `.npz` files.
- **No opaque binary data in the repo.** Templates are PNG files a person can open; coordinates live in code.
- Lint rules are in `pyproject.toml` (`E4`, `E7`, `E9`, `F`, `I`; line length 120). Code is `ruff format`ted.

## Invariants to preserve

These are deliberate design rules, mostly encoded as early `raise SystemExit(...)`/`return log('STOP ...')` paths. Don't relax them while fixing something else.

- **Coordinates are native 1920×1080 client pixels, never rescaled.** OCR decides *which* page is showing; click targets are fixed measured constants (`campaign.FIX`, `game.PLAY_BTN`, shop slots in `market.offers`) or the centre of a just-read label.
- **Verify, never guess.** Before acting, the bot re-reads: hand confidence and count (`pilot.confident`), hand unchanged before selecting, target score confirmed (`target_guard`), price cross-checked between the small crop and the full-frame OCR, balance after a purchase equal to `money - cost`. On disagreement it stops or skips; it does not synthesise a value.
- **Never spend the player's resources unprompted.** Any 补充 / 行程不足 / 购买铁币 popup gets 取消 only. Never click 红藤尽头. Rewards are claimed only with `--rewards` (the UI checkbox) and stamina ≥ 5. No seals are bought; the shop only buys names in `market.WEIGHTS` / `market.LAGER`.
- **Never log or save the account UID**: `log()` masks it, `look.look` skips the corner, saved frames black it out.
- `SystemExit` is the bot's ordinary control-flow error: `campaign._main` catches it and classifies the message (mouse/focus → transient wait; size/template/OCR language → stop; else retry up to 6). Message text is matched by substring, so changing a message can change behaviour.
- Read images with `np.fromfile` + `cv2.imdecode` and write with `recog.imwrite` — `cv2.imread`/`imwrite` fail silently on non-ASCII paths (e.g. a folder named 桌面).
- Console output must survive non-UTF-8 code pages (Traditional Chinese Windows, cp950, cannot print the Simplified game text in a log line): keep the `try/except` around `print` in the loggers.
- After editing bot code, the running bot must be restarted (UI「重啟」); nothing hot-reloads.

## Releasing

The version lives only in `pyproject.toml`.

1. `uv version <new>` (updates `pyproject.toml` and `uv.lock`) and rewrite `release_notes.md` (used verbatim as the GitHub release body, in Chinese).
2. Push tag `v<version>` — `release.yml` fails if the tag and the version differ — or run the workflow manually to tag the current commit.

`build.ps1 -Public` builds the one-folder app from the locked environment, runs the packaged `selftest`, builds `launcher.py` as a onefile exe, then `package_release.py` validates the bundle, zips it (the zip comment carries the version, which the launcher reads to pick its unpack folder) and appends the zip to the launcher. A new data file inside `src/silverpalace/` is bundled automatically (`--collect-data`); add it to `package_release.REQUIRED` if the program cannot run without it.

## Docs

- `README.md` — end-user instructions and requirements.
- `HANDOFF.md` — game mechanics (scoring table, shop items, seals, round targets), measured click coordinates, and the coach-style debugging workflow. Its mechanics sections are the reference for the scoring model; its "current strategy" section (§5) partly describes a deleted older main loop — check `strategy.py` / `market.py` for what actually runs.
- `docs/score-evidence.md` — the recorded-footage evidence behind `score.py`'s base values. `docs/coffee.txt` — coffee modes for end users.
