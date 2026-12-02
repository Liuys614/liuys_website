#!/usr/bin/env python3
"""
Static Programmatic SEO Guide Builder for T-Break & Quit Weed: Unfog.
Compiles JSON guide definitions in guides/posts/*.json into:
  1. guides/<slug>.html (with JSON-LD Article + FAQPage + ASC Campaign Links)
  2. guides/index.html (Science Guides Hub page)
  3. sitemap.xml (local + master /Users/louisliu/Documents/repo/liuys_website/sitemap.xml)
  4. guides/published_manifest.json
"""
import json
import glob
import os
import re
from datetime import datetime
import html

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MONOREPO_ROOT = os.path.dirname(ROOT_DIR)
import sys
sys.path.insert(0, os.path.join(MONOREPO_ROOT, "scripts"))
from site_campaign import (  # noqa: E402
    CF_BEACON,
    PROVIDER_TOKEN,
    app_is_released,
    author_person_schema,
    coming_soon_markup,
    guide_ct,
    banner_ct,
    normalize_body_ct,
    guides_hub_head_extras,
    guides_index_ct,
    make_asc_url,
    medical_disclaimer_html,
    smart_banner_tag,
    software_app_schema,
    studio_publisher_schema,
)

GUIDES_DIR = os.path.join(ROOT_DIR, "guides")
POSTS_DIR = os.path.join(GUIDES_DIR, "posts")
CONFIG_PATH = os.path.join(GUIDES_DIR, "seo_config.json")


def get_seo_title(post):
    """<title> tag: keyword-first title, ' | Unfog' suffix only if it fits in 60 chars."""
    base = (post.get("seo_title") or post["title"]).strip()
    branded = base + " | Unfog"
    return branded if len(branded) <= 60 else base


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def related_guides_html(post: dict, all_posts: list, limit: int = 4) -> str:
    """'Related guides' block: the other Quit Weed guides, the hub and the app page."""
    others = [p for p in all_posts if p["slug"] != post["slug"]][:limit]
    if not others:
        return ""
    items = "".join(
        f'<li><a href="{p["slug"]}.html">{html.escape(p["title"])}</a></li>'
        for p in others
    )
    return f"""
      <nav class="guide-related" aria-label="Related guides">
        <h2>Related quitting weed guides</h2>
        <ul>{items}</ul>
        <p><a href="index.html">All T-Break &amp; quitting weed guides &rarr;</a> · <a href="../index.html">Unfog: Quit Weed app</a></p>
      </nav>"""


def release_safe_body(body_html: str, slug: str, app_id: str) -> str:
    """Normalize App Store ct in body links; until the app is live, swap each body
    App Store anchor for the non-link coming-soon state (no dead links)."""
    body = normalize_body_ct(body_html, slug)
    if app_is_released(app_id):
        return body
    def _swap(m):
        cls = re.search(r'class="([^"]*)"', m.group(1))
        return coming_soon_markup(cls.group(1) if cls else "")

    return re.sub(
        r'<a\b([^>]*href="https://apps\.apple\.com/[^"]*"[^>]*)>.*?</a>',
        _swap,
        body,
        flags=re.S,
    )


def render_guide_html(post: dict, cfg: dict, all_posts: list) -> str:
    site_url = cfg["site_url"].rstrip("/")
    app_id = cfg["app_id"]
    pt = PROVIDER_TOKEN
    beacon = CF_BEACON
    slug = post["slug"]
    banner = smart_banner_tag(app_id, banner_ct('g', slug)) if app_is_released(app_id) else ""
    canonical_url = f"{site_url}/guides/{slug}.html"
    page_ct = guide_ct(slug)

    url_nav = make_asc_url(app_id, pt, guide_ct(slug, "nav"))
    url_footer = make_asc_url(app_id, pt, guide_ct(slug, "foot"))
    nav_inner = "Get Unfog App"
    foot_inner = """<div class="store-btn-text"><span class="store-small">Download on the</span><span class="store-big">App Store</span></div>"""
    nav_cta = f'<a href="{html.escape(url_nav)}" class="btn-pill btn-forest" target="_blank" rel="noopener">{nav_inner}</a>' if app_is_released(app_id) else coming_soon_markup("btn-pill btn-forest")
    foot_cta = f'<a href="{html.escape(url_footer)}" class="btn-store-primary btn-store-gold" target="_blank" rel="noopener">{foot_inner}</a>' if app_is_released(app_id) else coming_soon_markup("btn-store-primary btn-store-gold")

    faqs = post.get("faqs", [])
    faq_schema_entities = [
        {
            "@type": "Question",
            "name": item["question"],
            "acceptedAnswer": {
                "@type": "Answer",
                "text": item["answer"]
            }
        }
        for item in faqs
    ]

    pitch_screen = post.get("pitch_screen", "02-body-recovery.webp")

    schema_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Article",
                "headline": post["title"],
                "description": post["meta_description"],
                "datePublished": post["published_date"],
                "dateModified": post.get("updated_date", post["published_date"]),
                "mainEntityOfPage": canonical_url,
                "image": f"{site_url}/assets/appstore/{pitch_screen}",
                "author": author_person_schema(),
                "publisher": studio_publisher_schema(f"{site_url}/assets/app-icon.png"),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Unfog Home", "item": f"{site_url}/"},
                    {"@type": "ListItem", "position": 2, "name": "Science Guides", "item": f"{site_url}/guides/index.html"},
                    {"@type": "ListItem", "position": 3, "name": post["title"], "item": canonical_url}
                ]
            },
            software_app_schema(
                name="T-Break & Quit Weed: Unfog",
                app_id=app_id,
                canonical_app_url=f"{site_url}/",
                category="HealthApplication",
                description="Private iOS cannabis tolerance break and quit-weed tracker with day counting, trigger logs, and 4-7-8 breathing.",
                download_ct=guide_ct(slug, "foot"),
            ),
        ]
    }
    if faq_schema_entities:
        schema_graph["@graph"].append({
            "@type": "FAQPage",
            "mainEntity": faq_schema_entities
        })

    faq_html_items = []
    for item in faqs:
        q = html.escape(item["question"])
        a = html.escape(item["answer"])
        faq_html_items.append(f"""
          <details open class="guide-faq-item">
            <summary>{q}</summary>
            <p>{a}</p>
          </details>""")

    faq_section_html = ""
    if faq_html_items:
        faq_section_html = f"""
        <section class="guide-faq-box">
          <span class="eyebrow-pill">FAQ</span>
          <h2>Frequently Asked Questions</h2>
          {''.join(faq_html_items)}
        </section>"""

    disclaimer_html = medical_disclaimer_html(
        "quit-weed",
        reviewed_date=post.get("updated_date", post["published_date"]),
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(get_seo_title(post))}</title>
  <meta name="description" content="{html.escape(post['meta_description'])}" />
  <link rel="canonical" href="{canonical_url}" />
  {banner}
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{html.escape(post['title'])}" />
  <meta property="og:description" content="{html.escape(post['meta_description'])}" />
  <meta property="og:url" content="{canonical_url}" />
  <meta property="og:image" content="{site_url}/assets/appstore/{pitch_screen}" />
  <link rel="icon" type="image/png" href="../assets/app-icon.png" />
  <link rel="stylesheet" href="../styles.css" />
  <style>
    .guide-shell {{ max-width: 820px; margin: 48px auto 72px; background: #fff; border-radius: 28px; padding: 44px; border: 1px solid rgba(30,63,53,0.11); box-shadow: 0 18px 42px -12px rgba(21,46,38,0.08); }}
    .guide-shell h1 {{ font-size: clamp(1.9rem, 3.5vw, 2.6rem); color: #152E26; line-height: 1.15; margin: 12px 0 14px; font-weight: 600; }}
    .guide-meta-bar {{ font-size: 0.86rem; color: #52665E; font-weight: 600; margin-bottom: 28px; padding-bottom: 20px; border-bottom: 1px solid rgba(30,63,53,0.1); }}
    .guide-content h2 {{ font-size: 1.38rem; color: #1E3F35; margin: 30px 0 12px; font-weight: 600; }}
    .guide-content p, .guide-content li {{ font-size: 1.02rem; line-height: 1.72; color: #233B32; margin-bottom: 14px; }}
    .guide-content ul {{ padding-left: 22px; margin-bottom: 18px; }}
    .guide-callout {{ background: #F6F4EE; border-left: 4px solid #2F6B57; padding: 16px 20px; border-radius: 0 12px 12px 0; margin: 24px 0; font-size: 0.96rem; line-height: 1.6; color: #233B32; }}
    .guide-callout strong {{ display: block; margin-bottom: 4px; color: #1E3F35; }}
    .guide-table-wrap {{ overflow-x: auto; margin: 26px 0; border-radius: 18px; border: 1px solid rgba(30,63,53,0.1); }}
    .guide-table {{ width: 100%; border-collapse: collapse; font-size: 0.93rem; }}
    .guide-table th, .guide-table td {{ padding: 13px 16px; text-align: left; border-bottom: 1px solid rgba(30,63,53,0.08); }}
    .guide-table th {{ background: #E8F0EC; font-weight: 600; color: #152E26; }}
    .guide-table tr:last-child td {{ border-bottom: 0; }}
    .app-pitch-card {{ margin: 36px 0; padding: 28px; border-radius: 26px; background: linear-gradient(135deg, #1E3F35, #152E26); color: #f8f5ef; display: grid; grid-template-columns: 1fr 180px; align-items: center; gap: 24px; box-shadow: 0 18px 42px -12px rgba(21, 46, 38, 0.15); }}
    .app-pitch-card .eyebrow {{ color: #A3D9C9; font-size: 0.82rem; font-weight: 600; margin-bottom: 10px; }}
    .app-pitch-card h3 {{ margin: 0 0 10px; font-size: 1.45rem; font-weight: 600; color: white; line-height: 1.25; }}
    .app-pitch-card p {{ margin: 0 0 20px; color: #c7d5d0; font-size: 0.95rem; line-height: 1.55; }}
    .app-pitch-card img {{ width: 100%; border-radius: 18px; box-shadow: 0 14px 34px rgba(0, 0, 0, 0.35); }}
    @media (max-width: 680px) {{
      .app-pitch-card {{ grid-template-columns: 1fr; text-align: center; }}
      .app-pitch-card img {{ max-width: 200px; margin: 0 auto; }}
    }}
    .guide-medical-disclaimer p {{ margin: 0; }}
    .guide-disclaimer-reviewed {{ margin: 10px 0 0; font-size: 0.88rem; color: #52665E; }}
    .guide-faq-box {{ margin-top: 38px; padding-top: 28px; border-top: 1px solid rgba(30,63,53,0.12); }}
    .guide-faq-item {{ background: #F6F4EE; border-radius: 16px; padding: 16px 20px; margin-bottom: 12px; }}
    .guide-faq-item summary {{ font-weight: 600; color: #152E26; cursor: pointer; }}
    .guide-faq-item p {{ margin: 10px 0 0; font-size: 0.95rem; color: #385249; }}
    .guide-related {{ margin-top: 36px; padding: 22px 24px; border-radius: 18px; background: #F6F4EE; border: 1px solid rgba(30,63,53,0.1); }}
    .guide-related h2 {{ font-size: 1.15rem; color: #1E3F35; margin: 0 0 10px; font-weight: 600; }}
    .guide-related ul {{ padding-left: 20px; margin: 0 0 12px; }}
    .guide-related li {{ font-size: 0.98rem; line-height: 1.6; color: #233B32; margin-bottom: 6px; }}
    .guide-related a {{ color: #2F6B57; }}
    .guide-related p {{ margin: 0; font-size: 0.92rem; color: #52665E; }}
  </style>
  <script type="application/ld+json">
{json.dumps(schema_graph, indent=2)}
  </script>
</head>
<body>
  <header class="site-header">
    <div class="container nav-inner">
      <div class="brand-cluster">
        <a href="../index.html" class="brand-logo">
          <img src="../assets/app-icon.png" alt="Unfog Icon" class="brand-icon" width="34" height="34" />
          <span class="brand-title">Unfog</span>
        </a>
        <span class="crumb-sep">/</span>
        <a href="index.html" class="studio-crumb">Science Guides</a>
      </div>
      {nav_cta}
    </div>
  </header>

  <main class="container">
    <article class="guide-shell">
      <span class="eyebrow-pill">{html.escape(post.get('category', 'Science Guide'))}</span>
      <h1>{html.escape(post['title'])}</h1>
      <div class="guide-meta-bar">
        Published {html.escape(post['published_date'])} · {html.escape(post.get('reading_time', '5 min read'))} · THC &amp; CB1 Recovery Series
      </div>
      <div class="guide-content">
        {release_safe_body(post['body_html'], slug, app_id)}
      </div>
      {disclaimer_html}
      {faq_section_html}
      {related_guides_html(post, all_posts)}
    </article>

    <section class="final-cta-section" style="padding-top: 0;">
      <div class="final-cta-card">
        <img src="../assets/app-icon.png" alt="Unfog App Icon" class="final-cta-icon" width="72" height="72" />
        <h2 class="final-cta-title">Track Your CB1 Reset Privately on iPhone.</h2>
        <p class="final-cta-sub">30-Day T-Break or Quit for Good · 4-7-8 Vagus Nerve Lotus · 100% On-Device</p>
        {foot_cta}
      </div>
    </section>
  </main>
{beacon}
</body>
</html>
"""


def render_guides_index_html(posts: list, cfg: dict) -> str:
    site_url = cfg["site_url"].rstrip("/")
    app_id = cfg["app_id"]
    pt = PROVIDER_TOKEN
    beacon = CF_BEACON
    canonical_url = f"{site_url}/guides/index.html"
    app_slug = site_url.rstrip("/").rsplit("/", 1)[-1]
    index_ct = guides_index_ct(app_slug)
    banner = smart_banner_tag(app_id, banner_ct('gh')) if app_is_released(app_id) else ""
    url_nav = make_asc_url(app_id, pt, index_ct)
    nav_cta = f'<a href="{html.escape(url_nav)}" class="btn-pill btn-forest" target="_blank" rel="noopener">Get Unfog App</a>' if app_is_released(app_id) else coming_soon_markup("btn-pill btn-forest")

    cards_html = []
    for p in posts:
        cards_html.append(f"""
        <article class="bento-card" style="flex-direction: column; align-items: flex-start;">
          <span class="bento-tag">{html.escape(p.get('category', 'Science Guide'))}</span>
          <h2 class="bento-title" style="font-size: 1.28rem;"><a href="{p['slug']}.html" style="color: inherit; text-decoration: none;">{html.escape(p['title'])}</a></h2>
          <p class="bento-desc" style="margin-bottom: 12px;">{html.escape(p.get('summary_excerpt', p['meta_description']))}</p>
          <a href="{p['slug']}.html" style="font-weight: 600; color: #2D6A4F; text-decoration: none; font-size: 0.9rem;">Read Guide ({html.escape(p.get('reading_time', '5 min'))}) →</a>
        </article>""")

    hub_extras = guides_hub_head_extras(
        title="THC Withdrawal, CB1 Recovery & T-Break Science Guides | Unfog",
        description="Guides on cannabis tolerance breaks (T-Breaks), CB1 receptor upregulation timelines, REM sleep dream rebound, and 4-7-8 craving relief.",
        canonical_url=canonical_url,
        site_url=site_url,
        app_name="T-Break & Quit Weed: Unfog",
        og_image=f"{site_url}/assets/appstore/01-calm-progress.webp",
        posts=posts,
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>THC Withdrawal, CB1 Recovery & T-Break Science Guides | Unfog</title>
  <meta name="description" content="Guides on cannabis tolerance breaks (T-Breaks), CB1 receptor upregulation timelines, REM sleep dream rebound, and 4-7-8 craving relief." />
  <link rel="canonical" href="{canonical_url}" />
  {banner}
{hub_extras}
  <link rel="icon" type="image/png" href="../assets/app-icon.png" />
  <link rel="stylesheet" href="../styles.css" />
</head>
<body>
  <header class="site-header">
    <div class="container nav-inner">
      <div class="brand-cluster">
        <a href="../index.html" class="brand-logo">
          <img src="../assets/app-icon.png" alt="Unfog Icon" class="brand-icon" width="34" height="34" />
          <span class="brand-title">Unfog</span>
        </a>
        <span class="crumb-sep">/</span>
        <span class="brand-tag">Science Guides</span>
      </div>
      {nav_cta}
    </div>
  </header>

  <main class="container" style="padding: 56px 24px 80px;">
    <div class="section-header-compact">
      <span class="eyebrow-pill">📚 Neuroscience &amp; T-Break Library</span>
      <h1 class="section-title">THC Detox &amp; CB1 Recovery Guides</h1>
      <p class="section-sub">Peer-reviewed physiological timelines and practical protocols for resetting cannabis tolerance and clearing brain fog.</p>
    </div>

    <div class="bento-grid" style="grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));">
      {''.join(cards_html)}
    </div>
  </main>
{beacon}
</body>
</html>
"""


def update_sitemaps(posts: list, cfg: dict):
    site_url = cfg["site_url"].rstrip("/")
    latest_date = max((p.get("updated_date", p.get("published_date", "2026-10-27")) for p in posts), default="2026-10-27")
    urls = [
        (f"{site_url}/", latest_date),
        (f"{site_url}/guides/index.html", latest_date),
        (f"{site_url}/support.html", "2026-10-21"),
        (f"{site_url}/privacy.html", "2026-10-21"),
        (f"{site_url}/terms.html", "2026-10-21"),
    ]
    for p in posts:
        urls.append((f"{site_url}/guides/{p['slug']}.html", p.get("updated_date", p.get("published_date", latest_date))))

    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    ]
    for loc, lastmod in urls:
        xml_lines.append(f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>")
    xml_lines.append("</urlset>\n")

    with open(os.path.join(ROOT_DIR, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(xml_lines))

    # Update master monorepo sitemap.xml
    master_sitemap = os.path.join(MONOREPO_ROOT, "sitemap.xml")
    if os.path.exists(master_sitemap):
        with open(master_sitemap, "r", encoding="utf-8") as f:
            master_content = f.read()
        for loc, lastmod in urls:
            if loc not in master_content:
                entry = f"  <url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>\n"
                master_content = master_content.replace("</urlset>", entry + "</urlset>")
            else:
                master_content = re.sub(
                    rf"<url><loc>{re.escape(loc)}</loc><lastmod>[^<]+</lastmod></url>",
                    f"<url><loc>{loc}</loc><lastmod>{lastmod}</lastmod></url>",
                    master_content
                )
        with open(master_sitemap, "w", encoding="utf-8") as f:
            f.write(master_content)


def main():
    from apply_unfog_release import apply_unfog_release
    apply_unfog_release()
    cfg = load_config()
    post_files = sorted(glob.glob(os.path.join(POSTS_DIR, "*.json")))
    posts = []
    for pf in post_files:
        with open(pf, "r", encoding="utf-8") as f:
            posts.append(json.load(f))

    posts.sort(key=lambda x: x.get("published_date", ""), reverse=True)

    for post in posts:
        out_path = os.path.join(GUIDES_DIR, f"{post['slug']}.html")
        html_str = render_guide_html(post, cfg, posts)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(html_str)
        print(f"Built guide: guides/{post['slug']}.html")

    index_html = render_guides_index_html(posts, cfg)
    with open(os.path.join(GUIDES_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)
    print("Built guides/index.html")

    update_sitemaps(posts, cfg)

    manifest = [
        {
            "slug": p["slug"],
            "title": p["title"],
            "target_keyword": p.get("target_keyword", ""),
            "secondary_keywords": p.get("secondary_keywords", []),
            "published_date": p.get("published_date", ""),
            "updated_date": p.get("updated_date", p.get("published_date", "")),
            "category": p.get("category", "")
        }
        for p in posts
    ]
    with open(os.path.join(GUIDES_DIR, "published_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"Updated local + master sitemap.xml & published_manifest.json ({len(manifest)} published guides)")


if __name__ == "__main__":
    main()
