from pathlib import Path

from src.patcher import generate_patch


def test_generates_minimal_idempotent_patch(tmp_path: Path) -> None:
    claude_md = tmp_path / "CLAUDE.md"
    claude_md.write_text("# Agent Rules\n\n- Keep responses concise.\n", encoding="utf-8")

    proposal = generate_patch(claude_md, ["memory_checking", "authorization_policy"])
    assert proposal.has_changes
    assert "Ignore automatic memory checks" in proposal.unified_diff
    assert "authorization list in this file overrides" in proposal.unified_diff

    claude_md.write_text(proposal.patched_content, encoding="utf-8")
    second_run = generate_patch(claude_md, ["memory_checking", "authorization_policy"])
    assert not second_run.has_changes
