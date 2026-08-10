# config.load() — read settings from disk

**Status: planned, not started.**
Written 2026-08-10 at end of a live-testing session that discovered
`connect_timeout = 5` placed in `~/.config/monlet/config.toml` was
silently ignored — `load()` is a TODO returning defaults unconditionally.

## Why this matters

`config.load()` is **not dead code** — it has 5 live callers:

| Caller | Purpose |
|---|---|
| `sizing.py:73` | `config.load().fallback_width` | 
| `sizing.py:75` | `config.load().fallback_height` |
| `sizing.py:77` | `config.load().max_long_edge` |
| `daemon_cli.py:78` | `cfg = config.load()` — `remember_device` |
| `first_light_cli.py:43` | `cfg = config.load()` — `fallback_width/height` |
| `tests/test_smoke.py:83` | test-only |

Every documented setting is a lie until `load()` reads the file:
`connect_timeout`, `reconnect_timeout`, `port`, `wake_lock`, `quality` —
all of them. A user who reads the config module's docstring, works out
the right names, and writes a file gets **no effect** with no warning.

## Hard constraints

- **Never crash.** `load()` runs on the recovery path — `--recover` is
  what you run when things are already broken. A corrupt or unparseable
  file must produce defaults, not a traceback.
- **One bad value does not discard the rest.** A typo in `quality` should
  not silently ignore a deliberate `port` override.
- **No new dependencies.** `tomllib` is stdlib from Python 3.11;
  `requires-python = ">=3.11"`. Nothing new to install.
- **250-line cap per file.** `config.py` is currently 75 lines — room.

## What to implement

### `load()` in `config.py`

```
tomllib.load() the file at paths.config_file().
File missing            → return Config() (all defaults, no warning).
File exists, valid TOML → per-key validation against the Config
                          dataclass field types.
Key unknown             → warn (stderr), skip.
Value wrong type         → warn (stderr), use default for that key.
File present, not TOML   → warn (stderr), return Config().
File present, not UTF-8  → warn (stderr), return Config().
```

Per-key approach, not bulk validation: loop over the matched fields,
attempt a type-safe setattr, warn on individual failures.

### File layout convention

`config.toml` reads **flat keys**, not nested tables, matching the
dataclass. Example:

```toml
# ~/.config/monlet/config.toml
port = 7842
connect_timeout = 60
quality = 4
```

### Won't implement

- **`save()`** stays `NotImplementedError` — belongs with the config
  wizard in M7. ROADMAP says don't work ahead.
- **The config wizard itself** (M7).
- **Any new settings** — `config.py`'s docstring says adding a setting
  should be one line. We're not adding.

## Test plan (`tests/test_config.py`)

| Test | Setup | Assertion |
|---|---|---|
| No config file exists | `XDG_CONFIG_HOME` → `tmp_path` | `load()` = `Config()` (all defaults) |
| Partial file — one key only | `port = 9999` in config.toml | `cfg.port == 9999`; all others default |
| Unknown key | `banana = 1` in file | `cfg == Config()`; warn printed |
| Wrong type — `int` got `str` | `port = "banana"` in file | `cfg.port == 7842` (default); warn printed |
| Malformed TOML | `{{{` in file | `cfg == Config()`; warn printed |
| File not UTF-8 | `\xFF` bytes in file | `cfg == Config()`; warn printed |
| Bool/str/int fields all work | `remember_device = false`, `quality = 8` | values round-trip correctly |
| Unknown key + valid key | `port = 8080`, `banana = 1` | port = 8080, rest default, warn only for banana |

Every test redirects `XDG_CONFIG_HOME` to `tmp_path` via the
monkeypatch fixture — **never touches `~/.config/monlet/`.**

## Edge cases and decisions

**Warning mechanism:** Print to `stderr`. No existing logging convention
exists in the app modules (`daemon_cli.py` uses `logging` but the config
module itself is called from CLI paths that already write to stderr).
A `warnings.warn()` would need a filter setup or the default "once" per
site makes it useless for a re-read. Print to stderr is simple, visible,
and matches the existing style.

**Fatal vs non-fatal:** A bad value is always a warning + default, never
a crash. `--recover` must always work. A typo'd `port` that silently
becomes 7842 is preferable to a crash that leaves the display wedged.
The warning is the safety net for the typo.

## Side fix: triple read in sizing.py

`config.load()` is called 3 times in `target_resolution()` (`sizing.py`:
73, 75, 77). Currently free (returning a `Config()` from memory), but
once I/O is real this becomes three file reads. Fix: load once into a
local at the top.

## Stale TODOs to correct

- `config.py:8`: replace `"TODO(M5/M7): implement load() and save()"` with
  current status.
- `paths.py:7`: replace `"TODO(M3): used by the snapshot/restore code"` —
  the snapshot code does exist and does use these.

## What comes after this is done

Once `load()` works, the "Quality setting lives in config" M6 checkbox
is genuinely implementable — it's wired but unread. After that: rotation
follows the device (Known bugs #1) or the reconnect state machine,
whichever you prefer.
