"""Tests for dev_shelf/run_files.py."""
from __future__ import annotations

from pathlib import Path

import pytest

from dev_shelf.run_files import (
    event_slug,
    is_numbered_file,
    next_sequence,
    numbered_stem,
    resolve_run_dir,
    slugify_fragment,
    write_event,
)


def test_slugify_fragment_normal() -> None:
    """Normal strings, underscores, special chars."""
    assert slugify_fragment("Hello World", default="x") == "hello-world"
    assert slugify_fragment("hello world foo", default="x") == "hello-world-foo"
    assert slugify_fragment("snake_case", default="x") == "snake-case"
    assert slugify_fragment("special!!!chars", default="x") == "special-chars"
    assert slugify_fragment("  leading trailing  ", default="x") == "leading-trailing"
    assert slugify_fragment("UPPERCASE", default="x") == "uppercase"


def test_slugify_fragment_none_returns_default() -> None:
    """None -> default."""
    assert slugify_fragment(None, default="fallback") == "fallback"
    assert slugify_fragment(None, default="item") == "item"


def test_slugify_fragment_empty_returns_default() -> None:
    """Empty string -> default."""
    assert slugify_fragment("", default="fallback") == "fallback"
    assert slugify_fragment("   ", default="fallback") == "fallback"


def test_next_sequence_empty_dir(tmp_path: Path) -> None:
    """Empty dir -> returns 1."""
    d = tmp_path / "empty_events"
    assert next_sequence(d) == 1
    assert d.exists()  # mkdir called by next_sequence


def test_next_sequence_with_files(tmp_path: Path) -> None:
    """Dir with 0001-x.json and 0002-x.json -> returns 3."""
    d = tmp_path / "events"
    d.mkdir(parents=True, exist_ok=True)
    (d / "0001-spec.json").touch()
    (d / "0002-reuse.json").touch()
    assert next_sequence(d) == 3


def test_next_sequence_ignores_non_numbered(tmp_path: Path) -> None:
    """Non-matching files are ignored."""
    d = tmp_path / "mixed"
    d.mkdir(parents=True, exist_ok=True)
    (d / "foo.json").touch()
    (d / "bar.txt").touch()
    (d / "0001-good.json").touch()
    assert next_sequence(d) == 2


def test_is_numbered_file_valid() -> None:
    """Valid numbered files return True."""
    assert is_numbered_file(Path("0001-foo.json"))
    assert is_numbered_file(Path("9999-bar-baz.json"))
    assert is_numbered_file(Path("0001-a.json"))
    assert is_numbered_file(Path("0001-foo_bar.json"))
    assert is_numbered_file(Path("0001-foo-bar.json"))


def test_is_numbered_file_invalid() -> None:
    """Invalid names return False."""
    assert not is_numbered_file(Path("foo.json"))
    assert not is_numbered_file(Path("foo-bar.json"))
    assert not is_numbered_file(Path("0001.json"))
    assert not is_numbered_file(Path("0001-.json"))
    assert not is_numbered_file(Path("0001-foo"))


def test_numbered_stem_with_sequence(tmp_path: Path) -> None:
    """Explicit sequence -> f'{seq:04d}-{slug}'."""
    stem = numbered_stem(tmp_path, "my-slug", sequence=5)
    assert stem == "0005-my-slug"


def test_numbered_stem_auto_sequence(tmp_path: Path) -> None:
    """No sequence -> auto-increments."""
    d = tmp_path / "auto_seq"
    d.mkdir(parents=True, exist_ok=True)
    (d / "0001-foo.json").touch()
    (d / "0003-bar.json").touch()
    stem = numbered_stem(d, "my-slug")
    assert stem == "0004-my-slug"


def test_event_slug_artifact_status() -> None:
    """Produces 'artifact_id-status' pattern."""
    slug = event_slug(
        {
            "event_type": "artifact_status_changed",
            "artifact_id": "spec",
            "artifact_status": "approved",
        }
    )
    assert slug == "spec-approved"


def test_event_slug_gate_status() -> None:
    """Produces 'gate_id-status' pattern."""
    slug = event_slug(
        {
            "event_type": "gate_status_changed",
            "gate_id": "workspace_approval",
            "gate_status": "approved",
        }
    )
    assert slug == "workspace-approval-approved"


def test_event_slug_stage_entered() -> None:
    """Produces 'enter-stage' pattern."""
    slug = event_slug(
        {
            "event_type": "stage_entered",
            "stage": "spec_drafting",
        }
    )
    assert slug == "enter-spec-drafting"


def test_event_slug_rollback() -> None:
    """Produces 'rollback-target' pattern."""
    slug = event_slug(
        {
            "event_type": "rollback_requested",
            "rollback_to": "requirement_confirmation",
        }
    )
    assert slug == "rollback-requirement-confirmation"


def test_event_slug_task_type() -> None:
    """Produces 'task-type-...' pattern."""
    slug = event_slug(
        {
            "event_type": "task_type_classified",
            "task_type_status": "confirmed",
            "task_type": "feature",
        }
    )
    assert slug == "task-type-confirmed-feature"

    slug2 = event_slug(
        {
            "event_type": "task_type_classified",
            "task_type_status": "tentative",
            "suggested_task_type": "bugfix",
        }
    )
    assert slug2 == "task-type-tentative-bugfix"


def test_event_slug_unknown_type() -> None:
    """Unknown type -> slugified event_type or 'event'."""
    slug = event_slug({"event_type": "some_custom_event"})
    assert slug == "some-custom-event"

    slug2 = event_slug({"event_type": "custom with spaces"})
    assert slug2 == "custom-with-spaces"

    # Missing event_type -> 'event'
    slug3 = event_slug({})
    assert slug3 == "event"


def test_write_event_creates_file(tmp_run_dir: Path) -> None:
    """Writes event to tmp_run_dir, checks file exists and content."""
    event = {
        "event_type": "stage_entered",
        "stage": "spec_drafting",
    }
    result_path = write_event(tmp_run_dir, event)
    assert result_path.exists()
    assert result_path.parent == tmp_run_dir / "events"
    assert result_path.suffix == ".json"

    content = result_path.read_text(encoding="utf-8")
    assert '"stage_entered"' in content

    # A second write auto-increments the sequence
    result_path2 = write_event(tmp_run_dir, event)
    assert result_path2.exists()
    assert result_path2.name != result_path.name  # different sequence number


def test_resolve_run_dir_valid() -> None:
    """Path ending in run-state.json -> parent dir."""
    p = Path("/some/path/run-state.json")
    result = resolve_run_dir(p)
    assert result == Path("/some/path")


def test_resolve_run_dir_invalid() -> None:
    """Path not ending in run-state.json -> None."""
    p1 = Path("/some/path/other.json")
    assert resolve_run_dir(p1) is None

    p2 = Path("/some/path/run-state.md")
    assert resolve_run_dir(p2) is None
