"""test_config — proves config.load() reads a TOML file from disk.

Every test redirects XDG_CONFIG_HOME to tmp_path so the real
~/.config/monlet/ is never touched.
"""

from __future__ import annotations

import pytest

from monlet import config, paths


@pytest.fixture(autouse=True)
def redirect_config_home(tmp_path, monkeypatch):
    """Point XDG_CONFIG_HOME at tmp_path so we never touch the real dir."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))


def _write_config(tmp_path, content: str | bytes):
    """Create config.toml under the redirected XDG_CONFIG_HOME."""
    cfg_dir = paths.config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.toml"
    if isinstance(content, bytes):
        cfg_path.write_bytes(content)
    else:
        cfg_path.write_text(content)
    return cfg_path


# ----------------------------------------------------------------- Test #1
# No config file exists -> return Config() (all defaults), no warning.


def test_no_file_returns_defaults(capsys):
    cfg = config.load()

    assert cfg == config.Config()
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


# ----------------------------------------------------------------- Test #2
# Partial file — one key only -> that key is set, all others default.


def test_single_key_partial_file(tmp_path, capsys):
    _write_config(tmp_path, "port = 9999\n")

    cfg = config.load()

    assert cfg.port == 9999
    assert cfg.fallback_width == 1920  # default
    assert cfg.quality == 6  # default
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


# ----------------------------------------------------------------- Test #3
# Unknown key -> warned + skipped; result is all defaults.


def test_unknown_key_warned_and_skipped(tmp_path, capsys):
    _write_config(tmp_path, "banana = 1\n")

    cfg = config.load()

    assert cfg == config.Config()
    out, err = capsys.readouterr()
    assert out == ""
    assert "banana" in err


# ----------------------------------------------------------------- Test #4
# Wrong type — int got str -> warned + default used for that key.


def test_wrong_type_warned_and_default_used(tmp_path, capsys):
    _write_config(tmp_path, 'port = "banana"\n')

    cfg = config.load()

    assert cfg.port == 7842  # default, not "banana"
    out, err = capsys.readouterr()
    assert out == ""
    assert "port" in err


# ----------------------------------------------------------------- Test #5
# Malformed TOML -> warned, all defaults returned.


def test_malformed_toml_returns_defaults(tmp_path, capsys):
    _write_config(tmp_path, "{{{\n")

    cfg = config.load()

    assert cfg == config.Config()
    out, err = capsys.readouterr()
    assert err != ""


# ----------------------------------------------------------------- Test #6
# File not UTF-8 -> warned, all defaults returned.


def test_non_utf8_returns_defaults(tmp_path, capsys):
    _write_config(tmp_path, b"\xff\xfe\x00\x00")

    cfg = config.load()

    assert cfg == config.Config()
    out, err = capsys.readouterr()
    assert err != ""


# ----------------------------------------------------------------- Test #7
# Bool and int fields all work — values round-trip correctly.


def test_bool_and_int_fields_round_trip(tmp_path, capsys):
    _write_config(
        tmp_path,
        "remember_device = false\nwake_lock = false\nquality = 8\n",
    )

    cfg = config.load()

    assert cfg.remember_device is False
    assert cfg.wake_lock is False
    assert cfg.quality == 8
    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


# ----------------------------------------------------------------- Test #8
# Mixed: a valid key + an unknown key.  Valid is applied,
# unknown is warned, everything else stays default.


def test_valid_key_still_applied_with_unknown_present(tmp_path, capsys):
    _write_config(tmp_path, "port = 8080\nbanana = 1\n")

    cfg = config.load()

    assert cfg.port == 8080
    assert cfg.quality == 6  # default
    out, err = capsys.readouterr()
    assert out == ""
    assert "banana" in err
