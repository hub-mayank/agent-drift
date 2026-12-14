from pathlib import Path

from src.monitor import ProviderSource, detect_drift


def test_detects_drift_and_extracts_signals(tmp_path: Path) -> None:
    source = ProviderSource(
        id="test-provider",
        provider="anthropic",
        url="https://example.test/release-notes",
    )

    first = detect_drift(source, tmp_path, fetcher=lambda _: "<h1>v1</h1><p>Initial prompt.</p>")
    assert not first.changed

    updated_html = "<h1>v2</h1><p>Automatic memory check and authorization rules updated.</p>"
    second = detect_drift(source, tmp_path, fetcher=lambda _: updated_html)
    assert second.changed
    assert "memory_checking" in second.signals
    assert "authorization_policy" in second.signals
