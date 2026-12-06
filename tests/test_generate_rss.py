import xml.etree.ElementTree as ET
import scripts.generate_rss as generate_rss


def test_markdown_fallback_escapes_raw_html():
    rendered = generate_rss.markdown_to_html(
        '- Fixed <script>alert("x")</script> & item'
    )
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered


def test_markdown_fallback_strips_unsafe_link_schemes():
    for scheme in ("javascript:alert(1)", "data:text/html,<script>x</script>", "vbscript:x"):
        rendered = generate_rss.markdown_to_html(f"[click]({scheme})")
        assert "href=" not in rendered, rendered
        assert "javascript:" not in rendered.lower()
        assert "data:" not in rendered.lower()
        assert "vbscript:" not in rendered.lower()


def test_markdown_fallback_keeps_safe_links():
    for url in ("https://example.com/rust", "/relative/path", "mailto:dev@example.com"):
        rendered = generate_rss.markdown_to_html(f"[link]({url})")
        assert f'href="{url}"' in rendered


def test_commit_count_is_escaped_in_feed_html(tmp_path, monkeypatch):
    summaries = tmp_path / "summaries.json"
    output = tmp_path / "feed.xml"
    summaries.write_text(
        '{"2026-09-03":{"commit_count":"<img src=x onerror=alert(1)>",'
        '"sections":[],"summary":"Update"}}',
        encoding="utf-8",
    )
    monkeypatch.setattr(generate_rss, "SUMMARY_FILE", summaries)
    monkeypatch.setattr(generate_rss, "OUTPUT_FILE", output)
    generate_rss.main()
    description = ET.parse(output).getroot().findtext("channel/item/description")
    assert "<img src=x" not in description
    assert "&lt;img src=x onerror=alert(1)&gt;" in description


def test_main_tolerates_missing_optional_summary_fields(tmp_path, monkeypatch):
    summaries = tmp_path / "summaries.json"
    output = tmp_path / "feed.xml"
    summaries.write_text(
        '{"2026-09-03":{"sections":[]}}',
        encoding="utf-8",
    )
    monkeypatch.setattr(generate_rss, "SUMMARY_FILE", summaries)
    monkeypatch.setattr(generate_rss, "OUTPUT_FILE", output)
    generate_rss.main()
    ET.parse(output)
    text = output.read_text(encoding="utf-8")
    assert "No significant player-facing updates." in text
