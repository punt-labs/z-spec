"""z-spec's allow and ask rules in the repo's ``.claude/settings.json``."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from punt_zspec.adapters.host.claude_settings import (
    ZSPEC_RULES,
    SettingsRefusedError,
    SettingsRules,
)
from punt_zspec.enablement_wiring import RepoWiring

_COMMANDS_DIR = Path(__file__).resolve().parents[4] / "plugin" / "commands"


def _settings(root: Path) -> Path:
    return root / ".claude" / "settings.json"


def _write(root: Path, data: object) -> None:
    _settings(root).parent.mkdir(exist_ok=True)
    _settings(root).write_text(json.dumps(data))


def _allow(root: Path) -> list[str]:
    data = json.loads(_settings(root).read_text())
    return list(data["permissions"]["allow"])


_ALLOW = ZSPEC_RULES["allow"]
_ASK = ZSPEC_RULES["ask"]
_ALL = (*_ALLOW, *_ASK)
_RETIRED = (
    "Bash(z-spec -*)",
    "Bash(z-spec enable:*)",
    "Bash(z-spec disable:*)",
    "mcp__plugin_z-spec_zspec__enablement",
    "Skill(z-spec:enable)",
    "Skill(z-spec:disable)",
)


def _tier(root: Path, tier: str) -> list[str]:
    data = json.loads(_settings(root).read_text())
    return list(data["permissions"].get(tier, []))


def test_each_surface_is_allowed_broadly_with_exact_ask_carve_outs() -> None:
    assert _ALLOW == (
        "Bash(z-spec:*)",
        "mcp__plugin_z-spec_zspec__*",
        "Skill(z-spec:*)",
    )
    assert _ASK == ("Bash(z-spec mcp:*)", "Skill(z-spec:setup)")
    assert (_COMMANDS_DIR / "setup.md").is_file()
    assert not any("-dev" in rule for rule in _ALL)


@pytest.mark.parametrize("verb", ["register", "prune"])
@pytest.mark.parametrize("retired", _RETIRED)
def test_both_verbs_strip_a_retired_rule(
    tmp_path: Path, verb: str, retired: str
) -> None:
    others = ["Bash(ls:*)", "Bash(z-spec enable --mine:*)"]
    _write(tmp_path, {"permissions": {"ask": [*others, retired]}})

    changed = getattr(SettingsRules(tmp_path), verb)()

    assert (retired in changed) == (verb == "prune")
    assert retired not in _tier(tmp_path, "ask")
    assert _tier(tmp_path, "ask")[:2] == others


def test_prune_with_nothing_to_remove_leaves_the_file_as_it_was(
    tmp_path: Path,
) -> None:
    _write(tmp_path, {"permissions": {"ask": ["Bash(ls:*)"]}})
    before = _settings(tmp_path).read_bytes()

    assert SettingsRules(tmp_path).prune() == ()
    assert _settings(tmp_path).read_bytes() == before


def test_register_creates_the_file_with_every_rule(tmp_path: Path) -> None:
    assert SettingsRules(tmp_path).register() == _ALL
    assert _allow(tmp_path) == list(_ALLOW)
    assert _tier(tmp_path, "ask") == list(_ASK)


def test_register_keeps_other_settings_and_is_idempotent(tmp_path: Path) -> None:
    _write(
        tmp_path,
        {"model": "x", "permissions": {"allow": ["Read"], "ask": ["Z"], "deny": ["Y"]}},
    )
    rules = SettingsRules(tmp_path)

    rules.register()

    assert rules.register() == ()
    data = json.loads(_settings(tmp_path).read_text())
    assert data["model"] == "x"
    assert data["permissions"]["deny"] == ["Y"]
    assert data["permissions"]["allow"] == ["Read", *_ALLOW]
    assert data["permissions"]["ask"] == ["Z", *_ASK]


def test_prune_removes_exactly_the_owned_rules(tmp_path: Path) -> None:
    _write(
        tmp_path,
        {"permissions": {"allow": ["Read", *_ALLOW, "Bash(x)"], "ask": [*_ASK, "Z"]}},
    )

    assert SettingsRules(tmp_path).prune() == _ALL
    assert _allow(tmp_path) == ["Read", "Bash(x)"]
    assert _tier(tmp_path, "ask") == ["Z"]


def test_prune_adds_no_tier_the_file_lacks(tmp_path: Path) -> None:
    _write(tmp_path, {"permissions": {"allow": ["Read", *_ALLOW]}})

    assert SettingsRules(tmp_path).prune() == _ALLOW
    assert json.loads(_settings(tmp_path).read_text()) == {
        "permissions": {"allow": ["Read"]}
    }


def test_prune_without_a_settings_file_creates_nothing(tmp_path: Path) -> None:
    assert SettingsRules(tmp_path).prune() == ()
    assert not (tmp_path / ".claude").exists()


@pytest.mark.parametrize(
    "content",
    [
        b"{not json",
        b'{"permissions": {"allow": "Read"}}',
        b'{"permissions": {"ask": null}}',
        b'{"a": "\xff"}',
    ],
)
def test_an_unparseable_file_is_refused_untouched(
    tmp_path: Path, content: bytes
) -> None:
    _settings(tmp_path).parent.mkdir()
    _settings(tmp_path).write_bytes(content)

    with pytest.raises(SettingsRefusedError):
        SettingsRules(tmp_path).register()
    assert _settings(tmp_path).read_bytes() == content


def test_a_symlinked_settings_file_is_refused(tmp_path: Path) -> None:
    target = tmp_path / "elsewhere.json"
    target.write_text("{}")
    (tmp_path / ".claude").mkdir()
    _settings(tmp_path).symlink_to(target)

    with pytest.raises(SettingsRefusedError):
        SettingsRules(tmp_path).register()
    assert target.read_text() == "{}"


def test_a_symlinked_claude_dir_is_refused(tmp_path: Path) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (tmp_path / ".claude").symlink_to(elsewhere)

    with pytest.raises(SettingsRefusedError):
        SettingsRules(tmp_path).register()
    assert list(elsewhere.iterdir()) == []


def test_the_home_directory_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))

    with pytest.raises(SettingsRefusedError):
        SettingsRules(tmp_path).register()
    assert not (tmp_path / ".claude").exists()


def test_enable_then_disable_round_trips_the_rules(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    _write(tmp_path, {"permissions": {"allow": ["Read"]}})
    enablement = RepoWiring.for_repo(tmp_path)

    assert enablement.enable() == _ALL
    assert _allow(tmp_path) == ["Read", *_ALLOW]
    assert enablement.disable() == _ALL
    assert _allow(tmp_path) == ["Read"]
    assert _tier(tmp_path, "ask") == []


@pytest.mark.parametrize("permissions", [None, [], "x"])
def test_a_non_object_permissions_value_is_refused(
    tmp_path: Path, permissions: object
) -> None:
    _write(tmp_path, {"permissions": permissions})
    before = _settings(tmp_path).read_bytes()
    with pytest.raises(SettingsRefusedError):
        SettingsRules(tmp_path).register()
    assert _settings(tmp_path).read_bytes() == before


def test_a_refused_disable_leaves_the_repo_enabled(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    repo = RepoWiring.for_repo(tmp_path)
    repo.enable()
    claude_md = (tmp_path / "CLAUDE.md").read_text()
    _settings(tmp_path).write_text("{not json")
    with pytest.raises(SettingsRefusedError):
        repo.disable()
    assert repo.is_enabled()
    assert (tmp_path / "CLAUDE.md").read_text() == claude_md


def test_a_refused_enable_leaves_the_repo_untouched(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    _settings(tmp_path).parent.mkdir()
    _settings(tmp_path).write_text("{not json")
    repo = RepoWiring.for_repo(tmp_path)

    with pytest.raises(SettingsRefusedError):
        repo.enable()
    assert not repo.is_enabled()
    assert not (tmp_path / "CLAUDE.md").exists()


def test_a_symlinked_lock_is_not_followed(tmp_path: Path) -> None:
    victim = tmp_path / "victim"
    victim.write_text("keep me")
    _settings(tmp_path).parent.mkdir()
    (tmp_path / ".claude" / ".settings.json.punt-import.lock").symlink_to(victim)

    with pytest.raises(OSError):
        SettingsRules(tmp_path).register()
    assert victim.read_text() == "keep me"
