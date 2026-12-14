"""Monitor upstream LLM release notes, system prompts, and skill changelogs for drift."""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

USER_AGENT = "agent-drift/0.1.0 (+https://github.com/lhenriques123/agent-drift)"

SIGNAL_PATTERNS: dict[str, tuple[str, ...]] = {
    "memory_checking": (
        "memory check",
        "automatic memory",
        "memory_search",
        "conversation memory",
    ),
    "refusal_persistence": (
        "refusal",
        "safety boundary",
        "override",
        "policy persistence",
    ),
    "tool_schema": (
        "tool call",
        "tool_use",
        "function call",
        "schema",
        "computer use",
        "header",
    ),
    "authorization_policy": (
        "authorization",
        "permission",
        "allowlist",
        "approval",
        "sandbox",
    ),
}


class _HTMLTextExtractor(HTMLParser):
    """Strip HTML tags into clean line-oriented text for deterministic diffing."""

    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = True
        elif tag in {"p", "div", "li", "h1", "h2", "h3", "h4", "br", "tr"}:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            text = data.strip()
            if text:
                self._chunks.append(text + " ")

    def get_text(self) -> str:
        raw = "".join(self._chunks)
        lines = [re.sub(r"\s+", " ", line).strip() for line in raw.splitlines()]
        return "\n".join(line for line in lines if line)


@dataclass(frozen=True)
class ProviderSource:
    """Single upstream source monitored for instruction or policy drift."""

    id: str
    provider: str
    url: str
    kind: str = "release_notes"
    enabled: bool = True


@dataclass(frozen=True)
class DriftEvent:
    """Structured record emitted when an upstream source changes."""

    source_id: str
    provider: str
    url: str
    detected_at: str
    previous_hash: str | None
    current_hash: str
    changed: bool
    signals: list[str] = field(default_factory=list)
    added_lines: list[str] = field(default_factory=list)
    removed_lines: list[str] = field(default_factory=list)


def normalize_content(raw: str) -> str:
    """Normalize HTML or plain text into stable line-based text."""
    stripped = raw.lstrip()
    if stripped.startswith("<"):
        parser = _HTMLTextExtractor()
        parser.feed(raw)
        return parser.get_text()
    lines = [line.rstrip() for line in raw.splitlines()]
    return "\n".join(lines).strip()


def content_hash(text: str) -> str:
    """Compute SHA-256 hash for normalized text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def extract_signals(lines: list[str]) -> list[str]:
    """Identify high-impact behavioral categories present in changed lines."""
    corpus = "\n".join(lines).lower()
    matched = [
        signal
        for signal, keywords in SIGNAL_PATTERNS.items()
        if any(keyword in corpus for keyword in keywords)
    ]
    return sorted(matched)


def fetch_url(url: str, timeout: int = 15) -> str:
    """Fetch remote content using Python standard library."""
    req = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(req, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def load_sources(config_path: Path) -> list[ProviderSource]:
    """Load enabled ProviderSource entries from a JSON configuration file."""
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    sources = [ProviderSource(**item) for item in payload.get("providers", [])]
    return [src for src in sources if src.enabled]


def detect_drift(
    source: ProviderSource,
    state_dir: Path,
    fetcher: Callable[[str], str] = fetch_url,
    max_diff_lines: int = 200,
) -> DriftEvent:
    """Check a single source against its last local snapshot and update state."""
    state_dir.mkdir(parents=True, exist_ok=True)
    snapshot_file = state_dir / f"{source.id}.txt"
    meta_file = state_dir / f"{source.id}.meta.json"

    normalized = normalize_content(fetcher(source.url))
    new_hash = content_hash(normalized)
    now = datetime.now(UTC).isoformat()

    previous_text: str | None = None
    previous_hash: str | None = None
    if snapshot_file.exists():
        previous_text = snapshot_file.read_text(encoding="utf-8")
        previous_hash = content_hash(previous_text)

    if previous_text is None:
        snapshot_file.write_text(normalized, encoding="utf-8")
        meta_file.write_text(
            json.dumps({"hash": new_hash, "updated_at": now, "url": source.url}, indent=2),
            encoding="utf-8",
        )
        return DriftEvent(
            source_id=source.id,
            provider=source.provider,
            url=source.url,
            detected_at=now,
            previous_hash=None,
            current_hash=new_hash,
            changed=False,
        )

    if previous_hash == new_hash:
        return DriftEvent(
            source_id=source.id,
            provider=source.provider,
            url=source.url,
            detected_at=now,
            previous_hash=previous_hash,
            current_hash=new_hash,
            changed=False,
        )

    diff = list(difflib.ndiff(previous_text.splitlines(), normalized.splitlines()))
    added = [line[2:] for line in diff if line.startswith("+ ")][:max_diff_lines]
    removed = [line[2:] for line in diff if line.startswith("- ")][:max_diff_lines]
    signals = extract_signals(added + removed)

    snapshot_file.write_text(normalized, encoding="utf-8")
    meta_file.write_text(
        json.dumps({"hash": new_hash, "updated_at": now, "url": source.url}, indent=2),
        encoding="utf-8",
    )

    return DriftEvent(
        source_id=source.id,
        provider=source.provider,
        url=source.url,
        detected_at=now,
        previous_hash=previous_hash,
        current_hash=new_hash,
        changed=True,
        signals=signals,
        added_lines=added,
        removed_lines=removed,
    )


def run_monitor(
    config_path: Path,
    state_dir: Path,
    fetcher: Callable[[str], str] = fetch_url,
) -> list[DriftEvent]:
    """Run drift checks across all enabled sources and persist the latest report."""
    events = [detect_drift(src, state_dir, fetcher=fetcher) for src in load_sources(config_path)]
    report_path = state_dir / "latest_drift.json"
    report_path.write_text(
        json.dumps([asdict(event) for event in events], indent=2),
        encoding="utf-8",
    )
    return events


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor upstream LLM prompt/policy drift.")
    parser.add_argument("--config", type=Path, required=True, help="Path to providers JSON config.")
    parser.add_argument(
        "--state-dir",
        type=Path,
        default=Path(".drift_state"),
        help="Directory for snapshots and drift reports.",
    )
    args = parser.parse_args()

    events = run_monitor(args.config, args.state_dir)
    for event in events:
        status = "DRIFT DETECTED" if event.changed else "NO DRIFT"
        signals = ", ".join(event.signals) if event.signals else "none"
        print(f"[{status}] {event.provider}/{event.source_id} (signals: {signals})")


if __name__ == "__main__":
    main()
