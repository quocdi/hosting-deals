from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

BASE_DIR = Path(__file__).resolve().parent.parent
SUPPORTED_LANGUAGES = ("en", "vi", "es", "de", "ja")


def _load_env(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _as_int(val: str | None, default: int) -> int:
    try:
        return int(val) if val not in (None, "") else default
    except ValueError:
        return default


@dataclass
class Settings:
    site_name: str = "VPSPromos.com"
    site_tagline: str = "Hosting, VPS, Cloud & Domain offers collected from published sources"
    site_base_url: str = "https://vpspromos.com"
    languages: List[str] = field(default_factory=lambda: ["en", "vi", "es", "de", "ja"])
    default_lang: str = "en"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    articles_per_run: int = 2
    max_source_age_days: int = 30
    enable_editorial_guides: bool = False
    impact_site_verification: str = "13ed14d2-c048-4fa3-9c06-965ba332b812"

    fb_page_id: str = ""
    fb_page_access_token: str = ""
    fb_graph_version: str = "v27.0"

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    providers_file: Path = BASE_DIR / "config" / "providers.json"
    articles_file: Path = BASE_DIR / "data" / "articles.json"
    output_dir: Path = BASE_DIR / "docs"

    @classmethod
    def load(cls, env_file: Path | None = None) -> "Settings":
        _load_env(env_file or (BASE_DIR / ".env"))
        raw_langs = os.getenv("SITE_LANGUAGES", "").strip() or "en,vi,es,de,ja"
        langs = [
            x.strip().lower()
            for x in raw_langs.split(",")
            if x.strip().lower() in SUPPORTED_LANGUAGES
        ]
        if not langs:
            langs = ["en", "vi", "es", "de", "ja"]

        default_lang = os.getenv("DEFAULT_LANG", langs[0]).strip().lower()
        if default_lang not in langs:
            default_lang = langs[0]

        return cls(
            site_name=os.getenv("SITE_NAME", "").strip() or cls.site_name,
            site_tagline=os.getenv("SITE_TAGLINE", "").strip() or cls.site_tagline,
            site_base_url=(os.getenv("SITE_BASE_URL", "").strip() or cls.site_base_url).rstrip("/"),
            languages=langs,
            default_lang=default_lang,
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
            articles_per_run=min(50, max(0, _as_int(os.getenv("ARTICLES_PER_RUN"), 2))),
            max_source_age_days=min(365, max(1, _as_int(os.getenv("MAX_SOURCE_AGE_DAYS"), 30))),
            enable_editorial_guides=os.getenv("ENABLE_EDITORIAL_GUIDES", "false").lower() == "true",
            impact_site_verification=os.getenv(
                "IMPACT_SITE_VERIFICATION", "13ed14d2-c048-4fa3-9c06-965ba332b812"
            ).strip(),
            fb_page_id=os.getenv("FB_PAGE_ID", "").strip(),
            fb_page_access_token="".join(
                os.getenv("FB_PAGE_ACCESS_TOKEN", "").split()
            ),
            fb_graph_version=os.getenv("FB_GRAPH_VERSION", "v27.0").strip(),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        )
