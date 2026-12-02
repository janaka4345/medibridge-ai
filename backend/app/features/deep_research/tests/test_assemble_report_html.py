"""Unit tests for assemble_report_html (theme packs, sanitize, self-contained)."""

from app.features.deep_research.report_html import assemble_report_html


def _assemble(**overrides: object) -> str:
    kwargs: dict[str, object] = {
        "title": "Sample Report",
        "sections_html": "<h2>Findings</h2><p>Body.</p>",
        "report_theme": "neutral",
        "project_label": "Project A",
        "run_label": "Run 1",
        "brief_label": "Brief v1",
        "generated_at": "2026-08-01T12:00:00Z",
        "sources_html": "",
    }
    kwargs.update(overrides)
    return assemble_report_html(**kwargs)  # type: ignore[arg-type]


def test_known_theme_is_selected() -> None:
    html = _assemble(report_theme="policy")
    assert 'data-report-theme="policy"' in html


def test_unknown_theme_falls_back_to_neutral() -> None:
    html = _assemble(report_theme="neon-cyberpunk")
    assert 'data-report-theme="neutral"' in html


def test_missing_theme_falls_back_to_neutral() -> None:
    html = _assemble(report_theme=None)
    assert 'data-report-theme="neutral"' in html


def test_sanitize_strips_disallowed_tags_and_styles() -> None:
    dirty = (
        "<h2>Safe</h2>"
        '<p style="color:red">Styled</p>'
        "<script>alert(1)</script>"
        "<style>.x{}</style>"
        '<a href="https://example.com" onclick="evil()">Link</a>'
        '<blockquote class="callout">Keep callout</blockquote>'
        '<p class="free-class">No free class</p>'
        '<ul class="source-list"><li>Src</li></ul>'
    )
    html = _assemble(sections_html=dirty)
    main_start = html.index("<main>")
    main_end = html.index("</main>")
    main = html[main_start:main_end]
    assert "<script" not in main.lower()
    assert "<style" not in main.lower()
    assert "style=" not in main.lower()
    assert "onclick=" not in main.lower()
    assert "alert(1)" not in main
    assert 'class="callout"' in main
    assert 'class="source-list"' in main
    assert "free-class" not in main
    assert "Safe" in main
    assert "Styled" in main
    assert 'href="https://example.com"' in main


def test_heading_ids_injected_and_toc_when_three_or_more() -> None:
    sections = (
        "<h2>Alpha</h2><p>a</p>"
        "<h2>Beta</h2><p>b</p>"
        "<h3>Gamma Detail</h3><p>c</p>"
    )
    html = _assemble(sections_html=sections)
    assert 'id="alpha"' in html
    assert 'id="beta"' in html
    assert 'id="gamma-detail"' in html
    assert 'nav class="toc"' in html or 'class="toc"' in html
    assert 'href="#alpha"' in html
    assert 'href="#beta"' in html
    assert 'href="#gamma-detail"' in html


def test_heading_preserves_nested_inline_markup() -> None:
    sections = (
        "<h2>Hello <em>world</em></h2><p>a</p>"
        "<h2>Second</h2><p>b</p>"
        "<h2>Third</h2><p>c</p>"
    )
    html = _assemble(sections_html=sections)
    main_start = html.index("<main>")
    main_end = html.index("</main>")
    main = html[main_start:main_end]
    assert '<h2 id="hello-world">Hello <em>world</em></h2>' in main
    assert main.count("<em>") == 1
    assert main.count("</em>") == 1


def test_toc_omitted_when_fewer_than_three_headings() -> None:
    sections = "<h2>Only One</h2><p>x</p><h2>Only Two</h2><p>y</p>"
    html = _assemble(sections_html=sections)
    assert 'id="only-one"' in html
    assert 'id="only-two"' in html
    assert "class=\"toc\"" not in html
    assert "class='toc'" not in html


def test_output_is_self_contained_without_network() -> None:
    html = _assemble(report_theme="technical")
    assert "<style>" in html
    assert "--bg:" in html
    assert "--accent:" in html
    assert "@font-face" in html
    assert "Source Serif" in html or "source-serif" in html.lower()
    assert "url(http://" not in html.lower()
    assert "url(https://" not in html.lower()
    assert "fonts.googleapis" not in html.lower()
    assert "fonts.gstatic" not in html.lower()
    assert 'rel="stylesheet"' not in html.lower()


def test_every_report_theme_pack_assembles() -> None:
    from app.features.deep_research.agent.scoping.state import REPORT_THEMES

    accents: set[str] = set()
    for theme in sorted(REPORT_THEMES):
        html = _assemble(report_theme=theme)
        assert f'data-report-theme="{theme}"' in html
        assert "--bg:" in html
        # Capture accent token value for distinctness across packs
        marker = "--accent:"
        start = html.index(marker) + len(marker)
        end = html.index(";", start)
        accents.add(html[start:end].strip())
    assert len(accents) == len(REPORT_THEMES)
