#!/usr/bin/env python3
"""
Static Programmatic SEO Guide Builder for Alcohol Free Tracker Website.
Compiles JSON guide definitions in guides/posts/*.json into:
  1. guides/<slug>.html (en) and <lang>/alcohol-free-tracker/guides/<slug>.html (de/fr/es/ja)
  2. guides/index.html (en) and <lang>/alcohol-free-tracker/guides/index.html
  3. index.html (#home-guides-list preview cards, EN only)
  4. sitemap.xml (local + master /Users/louisliu/Documents/repo/liuys_website/sitemap.xml)
  5. guides/published_manifest.json
"""
from __future__ import annotations

import glob
import html
import json
import os
import re
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MONOREPO_ROOT = os.path.dirname(ROOT_DIR)
sys.path.insert(0, os.path.join(MONOREPO_ROOT, "scripts"))
from site_campaign import (  # noqa: E402
    CF_BEACON,
    PROVIDER_TOKEN,
    app_is_released,
    author_person_schema,
    banner_ct,
    guide_ct,
    guides_hub_head_extras,
    guides_index_ct,
    make_asc_url,
    medical_disclaimer_html,
    normalize_body_ct,
    smart_banner_tag,
    software_app_schema,
    studio_publisher_schema,
)

GUIDES_DIR = os.path.join(ROOT_DIR, "guides")
POSTS_DIR = os.path.join(GUIDES_DIR, "posts")
CONFIG_PATH = os.path.join(GUIDES_DIR, "seo_config.json")

SUPPORTED_LANGS = ["en", "de", "fr", "es", "ja"]

GUIDE_UI_I18N = {
    "en": {
        "html_lang": "en",
        "og_locale": "en_US",
        "lang_label": "English",
        "nav_features": "Features",
        "nav_screens": "Screens",
        "nav_guides": "Guides",
        "nav_support": "Support",
        "nav_download": "Download",
        "breadcrumb_home": "Home",
        "breadcrumb_guides": "Guides",
        "published_label": "Published",
        "series_label": "100% Private Sobriety & Recovery Series",
        "lang_bar_label": "Languages",
        "toc_eyebrow": "On This Page",
        "toc_title": "Table of Contents",
        "related_eyebrow": "Related Guides",
        "related_title": "Keep reading",
        "faq_eyebrow": "Frequently Asked Questions",
        "faq_title": "Frequently asked questions",
        "cta_eyebrow": "100% Private on iPhone & iPad",
        "cta_h2": "Track your alcohol-free days without judgment.",
        "cta_p": "Follow your physiological body recovery, calm cravings in 3 minutes, and watch your savings grow.",
        "store_kicker": "Download on the",
        "store_name": "App Store",
        "download_aria": "Download CalmDry (Alcohol Free Tracker) on the App Store",
        "footer_copy": "CalmDry (Alcohol Free Tracker) is a private, local-first tracker for alcohol-free days, general recovery milestones, mindful drinking, and quiet reflection.",
        "footer_guides": "Guides",
        "footer_support": "Support",
        "footer_privacy": "Privacy",
        "footer_terms": "Terms",
        "copyright_note": "CalmDry (Alcohol Free Tracker). Educational content only; not medical advice or a substitute for professional care.",
        "read_guide": "Read guide",
        "hub_title": "Sobriety, Body Recovery & Mindful Drinking Guides | CalmDry",
        "hub_description": "Guides on alcohol recovery timelines, 3-minute urge surfing for evening cravings, hangover anxiety relief, and mindful drinking from CalmDry.",
        "hub_eyebrow": "Guide library",
        "hub_h1": "Guides for alcohol-free recovery & mindful drinking.",
        "hub_lede": "Recovery timelines, craving tools and judgment-free strategies for cutting back or staying sober.",
        "hub_home": "Home",
        "hub_footer_note": "CalmDry (Alcohol Free Tracker). Not medical advice or a substitute for professional care.",
        "software_desc": "100% private, local-first sobriety and alcohol-free tracker for iPhone and iPad with urge surfing and zero-account design.",
    },
    "de": {
        "html_lang": "de",
        "og_locale": "de_DE",
        "lang_label": "Deutsch",
        "nav_features": "Funktionen",
        "nav_screens": "Screenshots",
        "nav_guides": "Leitfäden",
        "nav_support": "Support",
        "nav_download": "Laden",
        "breadcrumb_home": "Startseite",
        "breadcrumb_guides": "Leitfäden",
        "published_label": "Veröffentlicht",
        "series_label": "100 % privates Nüchtern-Tracking",
        "lang_bar_label": "Sprachen",
        "toc_eyebrow": "Auf dieser Seite",
        "toc_title": "Inhaltsverzeichnis",
        "related_eyebrow": "Weitere Leitfäden",
        "related_title": "Weiterlesen",
        "faq_eyebrow": "Häufige Fragen",
        "faq_title": "Häufig gestellte Fragen",
        "cta_eyebrow": "100 % privat auf iPhone & iPad",
        "cta_h2": "Alkoholfreie Tage ohne Druck und Wertung zählen.",
        "cta_p": "Verfolgen Sie allgemeine Erholungsmeilensteine, überbrücken Sie Verlangen in 3 Minuten und behalten Sie Ihre Ersparnis im Blick.",
        "store_kicker": "Laden im",
        "store_name": "App Store",
        "download_aria": "Alcohol Free Tracker (CalmDry) im App Store laden",
        "footer_copy": "Ein privater, lokal arbeitender Tracker für alkoholfreie Tage, allgemeine Erholungsschritte und achtsames Trinken.",
        "footer_guides": "Leitfäden",
        "footer_support": "Support",
        "footer_privacy": "Datenschutz",
        "footer_terms": "Nutzungsbedingungen",
        "copyright_note": "Alcohol Free Tracker (CalmDry). Nur zu Informationszwecken; keine medizinische Beratung.",
        "read_guide": "Leitfaden lesen",
        "hub_title": "Leitfäden für alkoholfreies Leben & App-Vergleiche | CalmDry",
        "hub_description": "Objektive Vergleiche von Nüchtern-Apps und Leitfäden für alkoholfreie Tage ohne Kontozwang oder sozialen Druck.",
        "hub_eyebrow": "Bibliothek",
        "hub_h1": "Leitfäden für alkoholfreies Leben & achtsames Trinken.",
        "hub_lede": "Transparente App-Vergleiche, Strategien gegen abendliches Verlangen und Tracking ohne Serien-Shaming.",
        "hub_home": "Startseite",
        "hub_footer_note": "Alcohol Free Tracker (CalmDry). Keine medizinische Beratung.",
        "software_desc": "100 % privater, lokal gespeicherter Alkohol-Tracker (CalmDry) für iPhone und iPad ohne Registrierung oder soziale Feeds.",
        "disclaimer_title": "Medizinischer Hinweis",
        "disclaimer_body": "Dieser Leitfaden dient nur der allgemeinen Information und ersetzt keine ärztliche Beratung. Alkoholentzug kann gefährlich sein — suchen Sie bei starkem Zittern, Krampfanfällen, Verwirrtheit oder Halluzinationen umgehend medizinische Hilfe auf. Im Notfall wählen Sie den örtlichen Notruf.",
        "disclaimer_reviewed": "Zuletzt geprüft",
    },
    "fr": {
        "html_lang": "fr",
        "og_locale": "fr_FR",
        "lang_label": "Français",
        "nav_features": "Fonctionnalités",
        "nav_screens": "Aperçus",
        "nav_guides": "Guides",
        "nav_support": "Aide",
        "nav_download": "Télécharger",
        "breadcrumb_home": "Accueil",
        "breadcrumb_guides": "Guides",
        "published_label": "Publié le",
        "series_label": "Suivi sobre 100 % privé",
        "lang_bar_label": "Langues",
        "toc_eyebrow": "Sur cette page",
        "toc_title": "Sommaire",
        "related_eyebrow": "Guides associés",
        "related_title": "Continuer la lecture",
        "faq_eyebrow": "Questions fréquentes",
        "faq_title": "Questions fréquentes",
        "cta_eyebrow": "100 % privé sur iPhone et iPad",
        "cta_h2": "Suivez vos jours sans alcool sans jugement.",
        "cta_p": "Consultez des repères généraux, apaisez les envies en 3 minutes et suivez vos économies en local.",
        "store_kicker": "Télécharger dans",
        "store_name": "l'App Store",
        "download_aria": "Télécharger Alcohol Free Tracker (CalmDry) sur l'App Store",
        "footer_copy": "Un suivi local et confidentiel des jours sans alcool, des économies réalisées et d'une consommation plus consciente.",
        "footer_guides": "Guides",
        "footer_support": "Aide",
        "footer_privacy": "Confidentialité",
        "footer_terms": "Conditions",
        "copyright_note": "Alcohol Free Tracker (CalmDry). Contenu informatif uniquement ; ne remplace pas un avis médical.",
        "read_guide": "Lire le guide",
        "hub_title": "Guides sans alcool & comparatifs d'applications | CalmDry",
        "hub_description": "Comparatifs objectifs d'applications sans alcool et guides pratiques pour tenir le Défi de Janvier sans compte ni forum public.",
        "hub_eyebrow": "Bibliothèque",
        "hub_h1": "Guides pour une vie sans alcool et plus consciente.",
        "hub_lede": "Comparatifs transparents d'applications, outils contre les envies et suivi privé sans culpabilisation.",
        "hub_home": "Accueil",
        "hub_footer_note": "Alcohol Free Tracker (CalmDry). Ne constitue pas un avis médical.",
        "software_desc": "Application iPhone et iPad 100 % privée et locale (CalmDry) pour compter les jours sans alcool, sans compte ni réseau social.",
        "disclaimer_title": "Avertissement médical",
        "disclaimer_body": "Ce guide est fourni à titre informatif et ne remplace pas un professionnel de santé. Le sevrage alcoolique peut être dangereux : consultez un médecin en cas de tremblements sévères, confusion, convulsions ou hallucinations. En cas d'urgence, appelez les secours locaux.",
        "disclaimer_reviewed": "Dernière révision",
    },
    "es": {
        "html_lang": "es",
        "og_locale": "es_ES",
        "lang_label": "Español",
        "nav_features": "Funciones",
        "nav_screens": "Capturas",
        "nav_guides": "Guías",
        "nav_support": "Soporte",
        "nav_download": "Descargar",
        "breadcrumb_home": "Inicio",
        "breadcrumb_guides": "Guías",
        "published_label": "Publicado",
        "series_label": "Seguimiento 100 % privado",
        "lang_bar_label": "Idiomas",
        "toc_eyebrow": "En esta página",
        "toc_title": "Índice",
        "related_eyebrow": "Guías relacionadas",
        "related_title": "Seguir leyendo",
        "faq_eyebrow": "Preguntas frecuentes",
        "faq_title": "Preguntas frecuentes",
        "cta_eyebrow": "100 % privado en iPhone y iPad",
        "cta_h2": "Cuenta tus días sin alcohol sin presión ni juicios.",
        "cta_p": "Consulta hitos generales, calma los antojos en 3 minutos y calcula lo que ahorras de forma local.",
        "store_kicker": "Descárgalo en el",
        "store_name": "App Store",
        "download_aria": "Descargar Alcohol Free Tracker (CalmDry) en el App Store",
        "footer_copy": "Un registro privado y local para contar días sin alcohol, consultar hitos generales y llevar un control consciente.",
        "footer_guides": "Guías",
        "footer_support": "Soporte",
        "footer_privacy": "Privacidad",
        "footer_terms": "Términos",
        "copyright_note": "Alcohol Free Tracker (CalmDry). Solo contenido informativo; no sustituye el consejo médico profesional.",
        "read_guide": "Leer guía",
        "hub_title": "Guías sin alcohol y comparativas de apps | CalmDry",
        "hub_description": "Comparativas objetivas de aplicaciones para dejar el alcohol y guías de seguimiento privado sin cuentas ni foros públicos.",
        "hub_eyebrow": "Biblioteca",
        "hub_h1": "Guías para reducir el alcohol y vivir sin presión.",
        "hub_lede": "Comparativas claras de aplicaciones, respiración guiada para antojos y seguimiento local sin reiniciar tu progreso por culpa.",
        "hub_home": "Inicio",
        "hub_footer_note": "Alcohol Free Tracker (CalmDry). No constituye asesoramiento médico.",
        "software_desc": "Rastreador privado y 100 % local (CalmDry) para iPhone y iPad para contar días sin alcohol sin crear cuenta ni foros sociales.",
        "disclaimer_title": "Aviso médico",
        "disclaimer_body": "Esta guía es solo informativa y no constituye consejo médico ni sustituye a un profesional de la salud. La abstinencia de alcohol puede ser peligrosa; busca atención médica ante temblores graves, convulsiones, confusión o alucinaciones. En una emergencia, llama al número de urgencias local.",
        "disclaimer_reviewed": "Última revisión",
    },
    "ja": {
        "html_lang": "ja",
        "og_locale": "ja_JP",
        "lang_label": "日本語",
        "nav_features": "機能",
        "nav_screens": "画面",
        "nav_guides": "ガイド",
        "nav_support": "サポート",
        "nav_download": "ダウンロード",
        "breadcrumb_home": "ホーム",
        "breadcrumb_guides": "ガイド",
        "published_label": "公開日",
        "series_label": "100%プライベート禁酒記録",
        "lang_bar_label": "言語",
        "toc_eyebrow": "このページの内容",
        "toc_title": "目次",
        "related_eyebrow": "関連ガイド",
        "related_title": "あわせて読む",
        "faq_eyebrow": "よくある質問",
        "faq_title": "よくある質問",
        "cta_eyebrow": "iPhone・iPadで完全ローカル保存",
        "cta_h2": "人の目を気にせず、禁酒の日数を静かに記録。",
        "cta_p": "一般的な回復の目安を確認し、3分の呼吸法で飲酒欲求をやり過ごし、節約額も自動で記録できます。",
        "store_kicker": "App Storeから",
        "store_name": "ダウンロード",
        "download_aria": "Alcohol Free Tracker (CalmDry) をApp Storeでダウンロード",
        "footer_copy": "アカウント登録やSNSなしで、禁酒日数・節約額・穏やかな習慣管理を端末内に保存できるプライベートアプリです。",
        "footer_guides": "ガイド",
        "footer_support": "サポート",
        "footer_privacy": "プライバシー",
        "footer_terms": "利用規約",
        "copyright_note": "Alcohol Free Tracker (CalmDry). 一般的な参考情報であり、医療上の助言ではありません。",
        "read_guide": "ガイドを読む",
        "hub_title": "禁酒アプリ比較・実践ガイド一覧 | CalmDry",
        "hub_description": "海外人気アプリの比較や、アカウント不要・広告なしで続けられる禁酒記録の方法をわかりやすくまとめています。",
        "hub_eyebrow": "ガイド一覧",
        "hub_h1": "自分のペースで続ける禁酒・減酒ガイド。",
        "hub_lede": "SNS疲れのない禁酒アプリ比較や、夜の欲求をやり過ごす呼吸法、プライバシー重視の記録方法を紹介しています。",
        "hub_home": "ホーム",
        "hub_footer_note": "Alcohol Free Tracker (CalmDry). 医療上の助言に代わるものではありません。",
        "software_desc": "アカウント登録不要・端末内完結のiPhone/iPad向け禁酒・減酒トラッカー（CalmDry）。呼吸ガイドや節約計算に対応。",
        "disclaimer_title": "医療上の免責事項",
        "disclaimer_body": "本ガイドは一般的な情報提供を目的としており、医師等による医療上の助言に代わるものではありません。アルコールの離脱症状は重篤化する可能性があるため、強い震え・けいれん・錯乱・幻覚がある場合は速やかに医療機関を受診してください。緊急時は地域の救急番号へ連絡してください。",
        "disclaimer_reviewed": "最終確認日",
    },
}


def load_config() -> dict:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def post_lang(post: dict) -> str:
    lang = (post.get("lang") or "en").lower()
    return lang if lang in GUIDE_UI_I18N else "en"


def post_url(post: dict, cfg: dict) -> str:
    slug = post["slug"]
    lang = post_lang(post)
    if lang == "en":
        return f"{cfg['site_url'].rstrip('/')}/guides/{slug}.html"
    return f"https://ysliustudio.com/{lang}/alcohol-free-tracker/guides/{slug}.html"


def hub_url(lang: str, cfg: dict) -> str:
    if lang == "en":
        return f"{cfg['site_url'].rstrip('/')}/guides/"
    return f"https://ysliustudio.com/{lang}/alcohol-free-tracker/guides/"


def post_disk_path(post: dict) -> str:
    slug = post["slug"]
    lang = post_lang(post)
    if lang == "en":
        return os.path.join(GUIDES_DIR, f"{slug}.html")
    return os.path.join(MONOREPO_ROOT, lang, "alcohol-free-tracker", "guides", f"{slug}.html")


def hub_disk_path(lang: str) -> str:
    if lang == "en":
        return os.path.join(GUIDES_DIR, "index.html")
    return os.path.join(MONOREPO_ROOT, lang, "alcohol-free-tracker", "guides", "index.html")


def get_full_title(post: dict) -> str:
    sub = post.get("subtitle", "").strip()
    if sub:
        if post["title"].endswith("?") or post["title"].endswith("!") or post["title"].endswith("？"):
            return f"{post['title']} {sub}"
        return f"{post['title']}: {sub}"
    return post["title"]


def get_seo_title(post: dict) -> str:
    """<title> tag: keyword-first post title, brand suffix only if it fits in 60 chars."""
    lang = post_lang(post)
    base = (post.get("seo_title") or post["title"]).strip()
    suffix = "Alcohol Free Tracker" if lang == "en" else "CalmDry"
    branded = f"{base} | {suffix}"
    return branded if len(branded) <= 60 else base


def localized_medical_disclaimer(lang: str, reviewed_date: str | None) -> str:
    if lang == "en":
        return medical_disclaimer_html("alcohol-free-tracker", reviewed_date=reviewed_date)
    ui = GUIDE_UI_I18N[lang]
    reviewed = ""
    if reviewed_date:
        reviewed = (
            f'<p class="guide-disclaimer-reviewed">'
            f'{html.escape(ui["disclaimer_reviewed"])}: {html.escape(reviewed_date)}</p>'
        )
    return (
        f'<aside class="guide-callout guide-medical-disclaimer" role="note" '
        f'aria-label="{html.escape(ui["disclaimer_title"])}">'
        f'<strong>{html.escape(ui["disclaimer_title"])}</strong>'
        f'<p>{html.escape(ui["disclaimer_body"])}</p>'
        f'{reviewed}'
        f'</aside>'
    )


def build_group_map(posts: list, cfg: dict) -> dict:
    groups = {}
    for p in posts:
        gid = (p.get("translation_group") or "").strip()
        if not gid:
            continue
        groups.setdefault(gid, {})[post_lang(p)] = post_url(p, cfg)
    return groups


def render_guide_card(p: dict, link_prefix: str = "", lang: str = "en") -> str:
    ui = GUIDE_UI_I18N.get(lang, GUIDE_UI_I18N["en"])
    slug = p["slug"]
    cat = p.get("category", "Guide")
    title = html.escape(p["title"])
    subtitle = html.escape(p.get("subtitle", ""))
    excerpt = html.escape(p.get("summary_excerpt", p.get("meta_description", "")))
    reading_time = html.escape(p.get("reading_time", "5 min read"))
    link = f"{link_prefix}{slug}.html"

    subtitle_html = f'\n              <p class="guide-card-subtitle">{subtitle}</p>' if subtitle else ""

    return f"""            <article class="guide-card">
              <div class="guide-card-meta">
                <span class="guide-tag">{html.escape(cat)}</span>
                <span class="guide-reading-time">{reading_time}</span>
              </div>
              <h3 class="guide-card-title"><a href="{link}">{title}</a></h3>{subtitle_html}
              <p class="guide-card-excerpt">{excerpt}</p>
              <div class="guide-card-footer">
                <a class="guide-read-link" href="{link}">{html.escape(ui["read_guide"])} &rarr;</a>
              </div>
            </article>"""


def render_guide_html(post: dict, cfg: dict, all_posts: list, group_map: dict) -> str:
    lang = post_lang(post)
    ui = GUIDE_UI_I18N[lang]
    site_url = cfg["site_url"].rstrip("/")
    app_id = cfg["app_id"]
    pt = PROVIDER_TOKEN
    beacon = CF_BEACON
    slug = post["slug"]
    canonical_url = post_url(post, cfg)
    page_ct = guide_ct(slug, "card", lang)
    full_title = get_full_title(post)

    # Paths by locale
    if lang == "en":
        home_href = "../index.html"
        features_href = "../index.html#features"
        screens_href = "../index.html#gallery"
        guides_href = "index.html"
        support_href = "../index.html#support"
        privacy_href = "../privacy.html"
        terms_href = "../terms.html"
        icon_href = "../assets/app-icon.png"
        css_href = "../styles.css"
        js_href = "../script.js"
        pitch_screen = post.get("pitch_screen", "02-body-recovery.webp")
        image_url = f"{site_url}/assets/appstore/{pitch_screen}"
        app_landing_url = f"{site_url}/"
    else:
        home_href = f"/{lang}/alcohol-free-tracker/"
        features_href = f"/{lang}/alcohol-free-tracker/#compare"
        screens_href = f"/{lang}/alcohol-free-tracker/#gallery"
        guides_href = "index.html"
        support_href = f"/{lang}/alcohol-free-tracker/#support"
        privacy_href = "/alcohol-free-tracker/privacy.html"
        terms_href = "/alcohol-free-tracker/terms.html"
        icon_href = "/alcohol-free-tracker/assets/app-icon.png"
        css_href = "/alcohol-free-tracker/styles.css"
        js_href = "/alcohol-free-tracker/script.js"
        pitch_screen = post.get("pitch_screen", "01-calm-progress.webp")
        image_url = f"{site_url}/assets/screenshots_localized/{lang}/{pitch_screen}"
        app_landing_url = f"https://ysliustudio.com/{lang}/alcohol-free-tracker/"

    publisher_logo = f"{site_url}/assets/app-icon.png"
    url_nav = make_asc_url(app_id, pt, guide_ct(slug, "nav", lang))
    url_footer = make_asc_url(app_id, pt, guide_ct(slug, "foot", lang))

    # Hreflang + in-page language links for translation groups
    gid = (post.get("translation_group") or "").strip()
    siblings = group_map.get(gid, {}) if gid else {}
    hreflang_tags = []
    lang_bar_html = ""
    if len(siblings) > 1:
        x_default_url = siblings.get("en") or next(iter(siblings.values()))
        hreflang_tags.append(f'    <link rel="alternate" hreflang="x-default" href="{x_default_url}" />')
        nav_lang_links = []
        for lc in SUPPORTED_LANGS:
            if lc not in siblings:
                continue
            target_u = siblings[lc]
            hreflang_tags.append(f'    <link rel="alternate" hreflang="{lc}" href="{target_u}" />')
            label = html.escape(GUIDE_UI_I18N[lc]["lang_label"])
            if lc == lang:
                nav_lang_links.append(f'<strong style="font-weight:600;">{label}</strong>')
            else:
                nav_lang_links.append(f'<a href="{target_u}">{label}</a>')
        sep = ' <span aria-hidden="true">&middot;</span> '
        lang_bar_html = (
            f'\n          <div class="guide-meta" style="margin-top: 10px;">'
            f'<span>{html.escape(ui["lang_bar_label"])}:</span>'
            f'<span>{sep.join(nav_lang_links)}</span>'
            f'</div>'
        )
    hreflang_block = ("\n" + "\n".join(hreflang_tags)) if hreflang_tags else ""
    og_locale_tag = f'\n    <meta property="og:locale" content="{ui["og_locale"]}">' if lang != "en" else ""

    faqs = post.get("faqs", [])
    faq_schema_entities = [
        {
            "@type": "Question",
            "name": item["question"],
            "acceptedAnswer": {
                "@type": "Answer",
                "text": item["answer"],
            },
        }
        for item in faqs
    ]

    schema_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": full_title,
                "description": post["meta_description"],
                "inLanguage": ui["html_lang"],
                "datePublished": post["published_date"],
                "dateModified": post.get("updated_date", post["published_date"]),
                "mainEntityOfPage": canonical_url,
                "image": image_url,
                "author": author_person_schema(),
                "publisher": studio_publisher_schema(publisher_logo),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": ui["breadcrumb_home"], "item": app_landing_url},
                    {"@type": "ListItem", "position": 2, "name": ui["breadcrumb_guides"], "item": hub_url(lang, cfg)},
                    {"@type": "ListItem", "position": 3, "name": post["title"], "item": canonical_url},
                ],
            },
            software_app_schema(
                name="Alcohol Free Tracker (CalmDry)",
                app_id=app_id,
                canonical_app_url=app_landing_url,
                category="HealthApplication",
                description=ui["software_desc"],
                download_ct=guide_ct(slug, "foot", lang),
            ),
        ],
    }
    if faq_schema_entities:
        schema_graph["@graph"].append({
            "@type": "FAQPage",
            "mainEntity": faq_schema_entities,
        })

    yt_short = post.get("youtube_short")
    video_card_html = ""
    if isinstance(yt_short, dict) and yt_short.get("id"):
        vid = re.sub(r"[^A-Za-z0-9_-]", "", str(yt_short["id"]))
        vtitle = str(yt_short.get("title") or post["title"]).strip()
        vdesc = str(yt_short.get("description") or post["meta_description"]).strip()
        vdate = str(yt_short.get("published_at") or post["published_date"]).strip()
        thumb_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        shorts_url = f"https://www.youtube.com/shorts/{vid}"
        embed_url = f"https://www.youtube-nocookie.com/embed/{vid}"
        schema_graph["@graph"].append({
            "@type": "VideoObject",
            "name": vtitle,
            "description": vdesc,
            "thumbnailUrl": [thumb_url],
            "uploadDate": vdate,
            "contentUrl": shorts_url,
            "embedUrl": embed_url,
            "publisher": studio_publisher_schema(publisher_logo),
        })
        video_card_html = f"""
            <div class="support-card" style="margin-top: 28px; padding: 20px 22px;">
              <p class="eyebrow">30-Second Video Summary · @calmdry</p>
              <h3 style="margin: 4px 0 12px; font-size: 1.12rem;">{html.escape(vtitle)}</h3>
              <div class="yt-facade" data-vid="{html.escape(vid)}" style="position:relative;max-width:340px;border-radius:12px;overflow:hidden;background:#173f3d;cursor:pointer;" onclick="this.innerHTML='<iframe width=\\'340\\' height=\\'604\\' style=\\'width:100%;aspect-ratio:9/16;border:0;display:block;\\' src=\\'https://www.youtube-nocookie.com/embed/{html.escape(vid)}?autoplay=1&rel=0\\' title=\\'{html.escape(vtitle)}\\' allow=\\'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture\\' allowfullscreen></iframe>';">
                <img src="{thumb_url}" alt="{html.escape(vtitle)}" width="480" height="360" loading="lazy" decoding="async" style="width:100%;height:auto;display:block;opacity:0.92;">
                <span style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;">
                  <span style="background:rgba(23,63,61,0.88);color:#fffdfa;padding:10px 18px;border-radius:999px;font-weight:600;font-size:0.9rem;">&#9654; Watch Short</span>
                </span>
              </div>
              <p style="margin: 10px 0 0; font-size: 0.86rem; opacity: 0.8;">From the <a href="{shorts_url}" target="_blank" rel="noopener">CalmDry YouTube channel (@calmdry)</a>.</p>
            </div>"""

    faq_html_items = []
    for item in faqs:
        q = html.escape(item["question"])
        a = html.escape(item["answer"])
        faq_html_items.append(f"""
              <details open>
                <summary>{q}</summary>
                <p>{a}</p>
              </details>""")
    faq_section_html = ""
    if faq_html_items:
        faq_section_html = f"""
            <div class="support-card faq" style="margin-top: 42px;">
              <p class="eyebrow">{html.escape(ui["faq_eyebrow"])}</p>
              <h2>{html.escape(ui["faq_title"])}</h2>
              {''.join(faq_html_items)}
            </div>"""

    # Same-language related guides
    related = [p for p in all_posts if post_lang(p) == lang and p["slug"] != slug][:3]
    related_links_html = ""
    if related:
        items = "".join(
            f'<li><a href="{p["slug"]}.html">{html.escape(p["title"])}</a></li>'
            for p in related
        )
        related_links_html = f"""
            <div class="sidebar-card">
              <p class="eyebrow">{html.escape(ui["related_eyebrow"])}</p>
              <h3>{html.escape(ui["related_title"])}</h3>
              <ul style="padding-left: 18px; margin: 0; font-size: 0.9rem;">{items}</ul>
            </div>"""

    # Generate Table of Contents from h2 tags and inject anchor IDs (ASCII + fallback for non-Latin)
    headings = []
    used_ids = set()

    def inject_h2(match):
        raw_text = match.group(1)
        plain_text = html.unescape(re.sub(r"<[^>]+>", "", raw_text)).strip()
        base_id = re.sub(r"[^a-z0-9]+", "-", plain_text.lower()).strip("-")
        if not base_id:
            base_id = f"section-{len(headings) + 1}"
        slug_id = base_id
        suffix = 2
        while slug_id in used_ids:
            slug_id = f"{base_id}-{suffix}"
            suffix += 1
        used_ids.add(slug_id)
        headings.append((slug_id, plain_text))
        return f'<h2 id="{slug_id}">{raw_text}</h2>'

    rendered_body = re.sub(r"<h2>(.*?)</h2>", inject_h2, normalize_body_ct(post["body_html"], slug, lang))

    toc_html = ""
    if headings:
        toc_items = "".join(
            f'<li><a href="#{hid}">{html.escape(htext)}</a></li>'
            for hid, htext in headings
        )
        toc_html = f"""
            <div class="sidebar-card toc-card">
              <p class="eyebrow">{html.escape(ui["toc_eyebrow"])}</p>
              <h3>{html.escape(ui["toc_title"])}</h3>
              <ul class="toc-list">
                {toc_items}
              </ul>
            </div>"""

    disclaimer_html = localized_medical_disclaimer(
        lang,
        reviewed_date=post.get("updated_date", post["published_date"]),
    )

    subtitle_block = (
        f'<p class="guide-hero-subtitle">{html.escape(post["subtitle"])}</p>'
        if post.get("subtitle")
        else ""
    )
    brand_title_suffix = "CalmDry"

    return f"""<!doctype html>
<html lang="{ui['html_lang']}">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="referrer" content="origin-when-cross-origin">
    <meta name="apple-itunes-app" content="app-id={app_id}, affiliate-data=pt={pt}&ct={banner_ct('g', slug, lang)}, app-argument={canonical_url}">
    <meta name="description" content="{html.escape(post['meta_description'])}">
    <meta name="theme-color" content="#F7F4EE">
    <link rel="canonical" href="{canonical_url}">{hreflang_block}
    <link rel="alternate" type="text/plain" title="LLMs.txt" href="https://ysliustudio.com/llms.txt">
    <meta property="og:type" content="article">
    <meta property="og:url" content="{canonical_url}">{og_locale_tag}
    <meta property="og:title" content="{html.escape(full_title)} — {brand_title_suffix}">
    <meta property="og:description" content="{html.escape(post['meta_description'])}">
    <meta property="og:image" content="{image_url}">
    <title>{html.escape(get_seo_title(post))}</title>
    <link rel="icon" href="{icon_href}">
    <link rel="apple-touch-icon" href="{icon_href}">
    <link rel="stylesheet" href="{css_href}">
    <script type="application/ld+json">
{json.dumps(schema_graph, ensure_ascii=False, indent=2)}
    </script>
  </head>
  <body class="guide-page">
    <header class="site-header">
      <nav class="nav container" aria-label="Primary navigation">
        <a class="brand" href="{home_href}" aria-label="CalmDry Alcohol Free Tracker home">
          <img src="{icon_href}" alt="" width="512" height="512" decoding="async">
          <span>CalmDry</span>
        </a>
        <div class="nav-links">
          <a href="{features_href}">{html.escape(ui["nav_features"])}</a>
          <a href="{screens_href}">{html.escape(ui["nav_screens"])}</a>
          <a href="/alcohol-free-tracker/tools/dry-january-calculator/">Dry Jan Calculator</a>
          <a href="{guides_href}">{html.escape(ui["nav_guides"])}</a>
          <a href="{support_href}">{html.escape(ui["nav_support"])}</a>
          <a class="nav-download" data-campaign="{page_ct}" href="{html.escape(url_nav)}" target="_blank" rel="noopener">{html.escape(ui["nav_download"])}</a>
        </div>
      </nav>
    </header>

    <main>
      <section class="guide-hero">
        <div class="container">
          <div class="guide-breadcrumb">
            <a href="{home_href}">{html.escape(ui["breadcrumb_home"])}</a> &rsaquo; <a href="{guides_href}">{html.escape(ui["breadcrumb_guides"])}</a> &rsaquo; <span>{html.escape(post.get('category', 'Guide'))}</span>
          </div>
          <span class="guide-tag">{html.escape(post.get('category', 'Guide'))}</span>
          <h1 class="guide-hero-title">{html.escape(post['title'])}</h1>
          {subtitle_block}
          <div class="guide-meta">
            <span>{html.escape(ui["published_label"])} {html.escape(post['published_date'])}</span>
            <span>&middot;</span>
            <span>{html.escape(post.get('reading_time', '5 min read'))}</span>
            <span>&middot;</span>
            <span>{html.escape(ui["series_label"])}</span>
          </div>{lang_bar_html}
        </div>
      </section>

      <div class="container guide-layout">
        <div>
          <article class="guide-article">
            {rendered_body}
          </article>
          {video_card_html}
          {disclaimer_html}
          {faq_section_html}
        </div>

        <aside class="guide-sidebar" aria-label="Table of contents and related guides">
          {toc_html}
          {related_links_html}
        </aside>
      </div>

      <section class="cta-section">
        <div class="container">
          <div class="cta-card">
            <div>
              <p class="eyebrow">{html.escape(ui["cta_eyebrow"])}</p>
              <h2>{html.escape(ui["cta_h2"])}</h2>
              <p>{html.escape(ui["cta_p"])}</p>
            </div>
            <a class="button button-light app-store-button" data-campaign="{page_ct}" href="{html.escape(url_footer)}" target="_blank" rel="noopener" aria-label="{html.escape(ui['download_aria'])}">
              <span class="store-kicker">{html.escape(ui["store_kicker"])}</span>
              <span class="store-name">{html.escape(ui["store_name"])}</span>
            </a>
          </div>
        </div>
      </section>
    </main>

    <footer class="site-footer">
      <div class="container">
        <div class="footer-grid">
          <div>
            <a class="brand" href="{home_href}"><img src="{icon_href}" alt="" width="512" height="512" decoding="async"><span>Alcohol Free Tracker</span></a>
            <p class="footer-copy">{html.escape(ui["footer_copy"])}</p>
          </div>
          <div class="footer-links">
            <a href="{guides_href}">{html.escape(ui["footer_guides"])}</a>
            <a href="{support_href}">{html.escape(ui["footer_support"])}</a>
            <a href="{privacy_href}">{html.escape(ui["footer_privacy"])}</a>
            <a href="{terms_href}">{html.escape(ui["footer_terms"])}</a>
          </div>
        </div>
        <p class="copyright">&copy; <span data-year>2026</span> {html.escape(ui["copyright_note"])}</p>
      </div>
    </footer>

    <script src="{js_href}"></script>
  {beacon}
</body>
</html>
"""


def render_guides_index_html(posts: list, cfg: dict, lang: str = "en", hub_langs: list = None) -> str:
    ui = GUIDE_UI_I18N[lang]
    en_site_url = cfg["site_url"].rstrip("/")
    locale_site_url = en_site_url if lang == "en" else f"https://ysliustudio.com/{lang}/alcohol-free-tracker"
    app_id = cfg["app_id"]
    pt = PROVIDER_TOKEN
    beacon = CF_BEACON
    canonical_url = hub_url(lang, cfg)
    index_ct = guides_index_ct("alcohol-free-tracker", lang=lang)
    url_nav = make_asc_url(app_id, pt, index_ct)

    if lang == "en":
        home_href = "../index.html"
        features_href = "../index.html#features"
        screens_href = "../index.html#gallery"
        support_href = "../index.html#support"
        privacy_href = "../privacy.html"
        terms_href = "../terms.html"
        icon_href = "../assets/app-icon.png"
        css_href = "../styles.css"
        js_href = "../script.js"
        og_image = f"{en_site_url}/assets/appstore/01-calm-progress.webp"
    else:
        home_href = f"/{lang}/alcohol-free-tracker/"
        features_href = f"/{lang}/alcohol-free-tracker/#compare"
        screens_href = f"/{lang}/alcohol-free-tracker/#gallery"
        support_href = f"/{lang}/alcohol-free-tracker/#support"
        privacy_href = "/alcohol-free-tracker/privacy.html"
        terms_href = "/alcohol-free-tracker/terms.html"
        icon_href = "/alcohol-free-tracker/assets/app-icon.png"
        css_href = "/alcohol-free-tracker/styles.css"
        js_href = "/alcohol-free-tracker/script.js"
        og_image = f"{en_site_url}/assets/screenshots_localized/{lang}/01-calm-progress.webp"

    locale_posts = [p for p in posts if post_lang(p) == lang]
    cards_html = [render_guide_card(p, "", lang=lang) for p in locale_posts]
    hub_extras = guides_hub_head_extras(
        title=ui["hub_title"],
        description=ui["hub_description"],
        canonical_url=canonical_url,
        site_url=locale_site_url,
        app_name="Alcohol Free Tracker (CalmDry)" if lang != "en" else "Alcohol Free Tracker",
        og_image=og_image,
        posts=locale_posts,
    )

    hreflang_lines = []
    hub_lang_bar = ""
    if hub_langs and len(hub_langs) > 1:
        hreflang_lines.append(f'    <link rel="alternate" hreflang="x-default" href="{hub_url("en", cfg)}" />')
        lang_links = []
        for hl in hub_langs:
            hu = hub_url(hl, cfg)
            hreflang_lines.append(f'    <link rel="alternate" hreflang="{hl}" href="{hu}" />')
            lbl = html.escape(GUIDE_UI_I18N[hl]["lang_label"])
            if hl == lang:
                lang_links.append(f'<strong style="font-weight:600;">{lbl}</strong>')
            else:
                lang_links.append(f'<a href="{hu}">{lbl}</a>')
        sep = ' <span aria-hidden="true">&middot;</span> '
        hub_lang_bar = (
            f'\n          <div class="guide-meta" style="margin-top: 16px;">'
            f'<span>{html.escape(ui["lang_bar_label"])}:</span>'
            f'<span>{sep.join(lang_links)}</span>'
            f'</div>'
        )
    hreflang_block = ("\n" + "\n".join(hreflang_lines)) if hreflang_lines else ""
    og_locale_tag = f'\n    <meta property="og:locale" content="{ui["og_locale"]}">' if lang != "en" else ""

    return f"""<!doctype html>
<html lang="{ui['html_lang']}">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="referrer" content="origin-when-cross-origin">
    <meta name="apple-itunes-app" content="app-id={app_id}, affiliate-data=pt={pt}&ct={banner_ct('gh', '', lang)}, app-argument={canonical_url}">
    <meta name="description" content="{html.escape(ui['hub_description'])}">
    <meta name="theme-color" content="#F7F4EE">
    <link rel="canonical" href="{canonical_url}">{hreflang_block}
    <link rel="alternate" type="text/plain" title="LLMs.txt" href="https://ysliustudio.com/llms.txt">
    <title>{html.escape(ui['hub_title'])}</title>
{hub_extras}{og_locale_tag}
    <link rel="icon" href="{icon_href}">
    <link rel="apple-touch-icon" href="{icon_href}">
    <link rel="stylesheet" href="{css_href}">
  </head>
  <body class="guides-index-page">
    <header class="site-header">
      <nav class="nav container" aria-label="Primary navigation">
        <a class="brand" href="{home_href}" aria-label="CalmDry Alcohol Free Tracker home">
          <img src="{icon_href}" alt="" width="512" height="512" decoding="async">
          <span>CalmDry</span>
        </a>
        <div class="nav-links">
          <a href="{features_href}">{html.escape(ui["nav_features"])}</a>
          <a href="{screens_href}">{html.escape(ui["nav_screens"])}</a>
          <a href="index.html" aria-current="page">{html.escape(ui["nav_guides"])}</a>
          <a href="{support_href}">{html.escape(ui["nav_support"])}</a>
          <a class="nav-download" data-campaign="{index_ct}" href="{html.escape(url_nav)}" target="_blank" rel="noopener">{html.escape(ui["nav_download"])}</a>
        </div>
      </nav>
    </header>

    <main>
      <section class="guide-hero">
        <div class="container">
          <p class="eyebrow">{html.escape(ui["hub_eyebrow"])}</p>
          <h1>{html.escape(ui["hub_h1"])}</h1>
          <p class="hero-lede">{html.escape(ui["hub_lede"])}</p>{hub_lang_bar}
        </div>
      </section>

      <section class="section" style="padding-top: 56px;">
        <div class="container">
          <div class="guides-preview-grid">
            {''.join(cards_html)}
          </div>
        </div>
      </section>
    </main>

    <footer class="site-footer">
      <div class="container">
        <div class="footer-grid">
          <div>
            <a class="brand" href="{home_href}"><img src="{icon_href}" alt="" width="512" height="512" decoding="async"><span>Alcohol Free Tracker</span></a>
            <p class="footer-copy">{html.escape(ui["footer_copy"])}</p>
          </div>
          <div class="footer-links">
            <a href="{home_href}">{html.escape(ui["hub_home"])}</a>
            <a href="{support_href}">{html.escape(ui["footer_support"])}</a>
            <a href="{privacy_href}">{html.escape(ui["footer_privacy"])}</a>
            <a href="{terms_href}">{html.escape(ui["footer_terms"])}</a>
          </div>
        </div>
        <p class="copyright">&copy; <span data-year>2026</span> {html.escape(ui["hub_footer_note"])}</p>
      </div>
    </footer>

    <script src="{js_href}"></script>
  {beacon}
</body>
</html>
"""


def update_homepage_guides_preview(posts: list):
    index_path = os.path.join(ROOT_DIR, "index.html")
    if not os.path.exists(index_path):
        return
    # Keep translated landing pages leak-free: only pick standard EN guides that have landing-pack translations
    en_posts = [p for p in posts if post_lang(p) == "en" and not p.get("translation_group")]
    with open(index_path, "r", encoding="utf-8") as f:
        content = f.read()

    cards = [render_guide_card(p, "guides/", lang="en") for p in en_posts[:3]]

    replacement = '<div class="guides-preview-grid" id="home-guides-list">\n' + "\n".join(cards) + "\n          </div>"
    pattern = r'<div class="guides-preview-grid" id="home-guides-list">.*?(?=\s*<div style="margin-top: 28px;">)'
    new_content = re.sub(pattern, replacement, content, flags=re.DOTALL)
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(new_content)


def update_sitemaps(posts: list, cfg: dict, hub_langs: list):
    site_url = cfg["site_url"].rstrip("/")
    en_posts = [p for p in posts if post_lang(p) == "en"]
    latest_date = max((p.get("updated_date", p.get("published_date", "2026-10-27")) for p in en_posts), default="2026-10-27")
    urls = [
        (f"{site_url}/", latest_date),
        (hub_url("en", cfg), latest_date),
        (f"{site_url}/support.html", "2026-10-20"),
        (f"{site_url}/privacy.html", "2026-10-20"),
        (f"{site_url}/terms.html", "2026-10-20"),
    ]
    for hl in hub_langs:
        if hl == "en":
            continue
        hl_posts = [p for p in posts if post_lang(p) == hl]
        hl_date = max((p.get("updated_date", p.get("published_date", latest_date)) for p in hl_posts), default=latest_date)
        urls.append((hub_url(hl, cfg), hl_date))

    for p in posts:
        urls.append((post_url(p, cfg), p.get("updated_date", p.get("published_date", latest_date))))

    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, lastmod in urls:
        xml_lines.append(f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>")
    xml_lines.append("</urlset>\n")

    with open(os.path.join(ROOT_DIR, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(xml_lines))

    # Also update master monorepo sitemap.xml at /Users/louisliu/Documents/repo/liuys_website/sitemap.xml
    master_sitemap = os.path.join(MONOREPO_ROOT, "sitemap.xml")
    if os.path.exists(master_sitemap):
        with open(master_sitemap, "r", encoding="utf-8") as f:
            master_content = f.read()

        # Normalize legacy EN hub loc to trailing-slash canonical if present
        legacy_hub = f"{site_url}/guides/index.html"
        canonical_hub = hub_url("en", cfg)
        if legacy_hub in master_content and canonical_hub not in master_content:
            master_content = master_content.replace(legacy_hub, canonical_hub)

        extra_urls = [(hub_url(hl, cfg), max((p.get("updated_date", p.get("published_date", latest_date)) for p in posts if post_lang(p) == hl), default=latest_date)) for hl in hub_langs if hl != "en"]
        for p in posts:
            extra_urls.append((post_url(p, cfg), p.get("updated_date", p.get("published_date", latest_date))))

        for guide_loc, pub_date in extra_urls:
            if guide_loc not in master_content:
                entry = f"  <url><loc>{guide_loc}</loc><lastmod>{pub_date}</lastmod></url>\n"
                marker = f"<url><loc>{canonical_hub}</loc>"
                if marker in master_content:
                    idx = master_content.find("\n", master_content.find(marker))
                    if idx != -1:
                        master_content = master_content[:idx + 1] + entry + master_content[idx + 1:]
                else:
                    master_content = master_content.replace("</urlset>", entry + "</urlset>")
            else:
                master_content = re.sub(
                    rf"<url><loc>{re.escape(guide_loc)}</loc><lastmod>[^<]+</lastmod></url>",
                    f"<url><loc>{guide_loc}</loc><lastmod>{pub_date}</lastmod></url>",
                    master_content,
                )
        with open(master_sitemap, "w", encoding="utf-8") as f:
            f.write(master_content)


def main():
    cfg = load_config()
    post_files = sorted(glob.glob(os.path.join(POSTS_DIR, "*.json")))
    posts = []
    for pf in post_files:
        with open(pf, "r", encoding="utf-8") as f:
            posts.append(json.load(f))

    # Sort newest first
    posts.sort(key=lambda x: x.get("published_date", ""), reverse=True)
    group_map = build_group_map(posts, cfg)

    for post in posts:
        out_path = post_disk_path(post)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        html_str = render_guide_html(post, cfg, posts, group_map)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html_str)
        rel_out = os.path.relpath(out_path, MONOREPO_ROOT)
        print(f"Built guide: {rel_out}")

    # Build Guides Hubs for EN + any localized language that has guides
    present_langs = [lc for lc in SUPPORTED_LANGS if any(post_lang(p) == lc for p in posts)]
    for lc in present_langs:
        hub_path = hub_disk_path(lc)
        os.makedirs(os.path.dirname(hub_path), exist_ok=True)
        index_html = render_guides_index_html(posts, cfg, lang=lc, hub_langs=present_langs)
        with open(hub_path, "w", encoding="utf-8") as f:
            f.write(index_html)
        print(f"Built guides hub: {os.path.relpath(hub_path, MONOREPO_ROOT)}")

    # Update homepage preview & sitemaps
    update_homepage_guides_preview(posts)
    update_sitemaps(posts, cfg, present_langs)

    # Save manifest
    manifest = [
        {
            "slug": p["slug"],
            "lang": post_lang(p),
            "translation_group": p.get("translation_group", ""),
            "url": post_url(p, cfg),
            "title": p["title"],
            "subtitle": p.get("subtitle", ""),
            "target_keyword": p.get("target_keyword", ""),
            "secondary_keywords": p.get("secondary_keywords", []),
            "published_date": p.get("published_date", ""),
            "updated_date": p.get("updated_date", p.get("published_date", "")),
            "campaign_prefix": p.get("campaign_prefix", ""),
        }
        for p in posts
    ]
    with open(os.path.join(GUIDES_DIR, "published_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"Updated local + master sitemap.xml & published_manifest.json ({len(posts)} total guides).")


if __name__ == "__main__":
    main()
