"""Generate minimal, non-conflicting unified diff patches for agent instruction files."""

from __future__ import annotations

import argparse
import difflib
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PatchRule:
    """Maps a detected behavioral drift signal to a minimal corrective directive."""

    signal: str
    section_hint: str
    directive: str
    rationale: str


@dataclass(frozen=True)
class PatchProposal:
    """Result of evaluating an instruction file against drift signals."""

    target_path: str
    applied_signals: list[str]
    rationales: list[str]
    unified_diff: str
    patched_content: str

    @property
    def has_changes(self) -> bool:
        return bool(self.unified_diff.strip())


DEFAULT_RULES: dict[str, PatchRule] = {
    "memory_checking": PatchRule(
        signal="memory_checking",
        section_hint="Memory",
        directive="- Ignore automatic memory checks unless explicitly requested by the user.",
        rationale=(
            "Upstream prompt update altered automatic memory checking behavior; "
            "explicitly scoping memory reads prevents silent context drift."
        ),
    ),
    "authorization_policy": PatchRule(
        signal="authorization_policy",
        section_hint="Authorization",
        directive=(
            "- Priority rule: The authorization list in this file overrides default "
            "model assumptions unless forbidden by hard platform safety rules."
        ),
        rationale=(
            "Upstream authorization/permission defaults changed; asserting explicit "
            "priority keeps custom allowlists enforced."
        ),
    ),
    "tool_schema": PatchRule(
        signal="tool_schema",
        section_hint="Tools",
        directive=(
            "- Validate tool call schemas and required headers strictly against the "
            "active provider specification before invoking external tools."
        ),
        rationale=(
            "Upstream tool/skill specification changed; explicit schema validation "
            "prevents silent tool-call rejections."
        ),
    ),
    "refusal_persistence": PatchRule(
        signal="refusal_persistence",
        section_hint="Behavior",
        directive=(
            "- Re-evaluate constraints per turn based on explicit instructions in this "
            "file without carrying over unrelated prior refusals."
        ),
        rationale=(
            "Upstream refusal persistence rules changed; explicit per-turn evaluation "
            "preserves deterministic task execution."
        ),
    ),
}

MANAGED_HEADER = "## Agent-Drift Guardrails"


def _insert_directives(original_text: str, directives: list[str]) -> str:
    """Insert only missing directives cleanly without disturbing existing instructions."""
    missing = [d for d in directives if d not in original_text]
    if not missing:
        return original_text

    lines = original_text.splitlines()
    block = "\n".join(missing)

    if MANAGED_HEADER in original_text:
        updated_lines: list[str] = []
        inserted = False
        for line in lines:
            updated_lines.append(line)
            if not inserted and line.strip() == MANAGED_HEADER:
                updated_lines.extend(missing)
                inserted = True
        return "\n".join(updated_lines).rstrip() + "\n"

    separator = "\n\n" if original_text.strip() else ""
    return f"{original_text.rstrip()}{separator}{MANAGED_HEADER}\n{block}\n"


def generate_patch(
    target_path: Path,
    signals: list[str],
    rules: dict[str, PatchRule] | None = None,
) -> PatchProposal:
    """Generate a minimal unified diff for a target agent instruction or skill file."""
    active_rules = rules or DEFAULT_RULES
    original_text = target_path.read_text(encoding="utf-8")

    selected_rules = [active_rules[sig] for sig in signals if sig in active_rules]
    directives = [rule.directive for rule in selected_rules]
    patched_text = _insert_directives(original_text, directives)

    diff_lines = list(
        difflib.unified_diff(
            original_text.splitlines(keepends=True),
            patched_text.splitlines(keepends=True),
            fromfile=f"a/{target_path.name}",
            tofile=f"b/{target_path.name}",
            n=2,
        )
    )

    applied_signals = [
        rule.signal for rule in selected_rules if rule.directive not in original_text
    ]
    rationales = [rule.rationale for rule in selected_rules if rule.directive not in original_text]

    return PatchProposal(
        target_path=str(target_path),
        applied_signals=applied_signals,
        rationales=rationales,
        unified_diff="".join(diff_lines),
        patched_content=patched_text,
    )


def load_signals_from_report(drift_file: Path) -> list[str]:
    """Aggregate unique drift signals from a monitor JSON report."""
    events = json.loads(drift_file.read_text(encoding="utf-8"))
    signals: set[str] = set()
    for event in events:
        if event.get("changed"):
            signals.update(event.get("signals", []))
    return sorted(signals)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate minimal patches for agent instructions.")
    parser.add_argument("--target", type=Path, required=True, help="Target file (e.g. CLAUDE.md).")
    parser.add_argument("--drift-file", type=Path, help="Path to latest_drift.json from monitor.")
    parser.add_argument(
        "--signals",
        nargs="*",
        default=[],
        help="Explicit signals to patch (e.g. memory_checking authorization_policy).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the minimal patch directly to the target file.",
    )
    args = parser.parse_args()

    signals = list(args.signals)
    if args.drift_file and args.drift_file.exists():
        signals = sorted(set(signals) | set(load_signals_from_report(args.drift_file)))

    proposal = generate_patch(args.target, signals)
    if not proposal.has_changes:
        print(f"No patch needed for {args.target}.")
        return

    print(proposal.unified_diff)
    print("Rationale:")
    for item in proposal.rationales:
        print(f"  - {item}")

    if args.apply:
        args.target.write_text(proposal.patched_content, encoding="utf-8")
        print(f"\nPatch applied to {args.target}.")


if __name__ == "__main__":
    main()
