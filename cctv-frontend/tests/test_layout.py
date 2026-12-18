from pathlib import Path
import app as vp_app
from frontend.ui import navigation
PROJECT_ROOT = Path(__file__).resolve().parents[1]

def test_required_project_files_and_css_animations() -> None:
    """Verify project structure, 12 page modules, and CSS animation keyframes."""
    expected_files = [
        "app.py",
        "requirements.txt",
        "README.md",
        ".streamlit/config.toml",
        "frontend/assets/intro/index.html",
        "frontend/assets/studio.css",
        "frontend/ui/layout.py",
        "frontend/ui/components.py",
        "frontend/ui/navigation.py",
        "frontend/assets/styles.css",
        "frontend/assets/animations.css",
        "frontend/assets/logo.svg",
    ]
    for rel in expected_files:
        assert (PROJECT_ROOT / rel).is_file(), f"Missing {rel}"

    assert len(navigation.PAGE_NAMES) == 12
    assert len(vp_app.PAGE_REGISTRY) == 12

    anim_css = (PROJECT_ROOT / "frontend" / "assets" / "animations.css").read_text(encoding="utf-8")
    for token in (
        "@keyframes vp-page-enter",
        "@keyframes vp-card-enter",
        "@keyframes vp-num-rise",
        "@keyframes vp-active-bar-in",
        "@keyframes vp-gold-dot-pulse",
        "@keyframes vp-status-pulse",
        "@keyframes vp-progress-shimmer",
        "@keyframes vp-skeleton-shimmer",
        "@keyframes vp-notif-slide",
        "@keyframes vp-chat-enter",
        "prefers-reduced-motion: reduce",
    ):
        assert token in anim_css

    styles_css = (PROJECT_ROOT / "frontend" / "assets" / "styles.css").read_text(encoding="utf-8")
    assert "aspect-ratio: 16 / 9" in styles_css
    assert '[data-testid="stAppDeployButton"]' in styles_css
    assert '[data-testid="stSidebar"][data-collapsed="false"]' in styles_css
    assert 'data-testid="stBaseButton-primary"' in styles_css
    assert ".st-key-vp_topbar" in styles_css
    assert ".vp-cctv-empty-16x9" in styles_css
    toml_txt = (PROJECT_ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert 'toolbarMode = "minimal"' in toml_txt
