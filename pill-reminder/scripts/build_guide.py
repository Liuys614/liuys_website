#!/usr/bin/env python3
"""
Static Programmatic SEO Guide Builder for Supplement & Pill Reminder Website.
Compiles JSON guide definitions in guides/posts/*.json into:
  1. guides/<slug>.html (with JSON-LD Article + FAQPage + ASC Campaign Links)
  2. guides/index.html (Guides Hub page)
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
    """<title> tag: keyword-first title, ' | Pill Reminder' suffix only if it fits in 60 chars."""
    base = (post.get("seo_title") or post["title"]).strip()
    branded = base + " | Pill Reminder"
    return branded if len(branded) <= 60 else base


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def related_guides_html(post: dict, all_posts: list, limit: int = 4) -> str:
    """'Related guides' block: same topic group first (supplements vs. prescriptions), then the rest, plus the hub."""
    def group(p):
        cat = p.get("category", "").lower()
        return "med" if cat.startswith(("prescription", "medication")) else "supp"
    others = [p for p in all_posts if p["slug"] != post["slug"]]
    if not others:
        return ""
    mine = group(post)
    others.sort(key=lambda p: (group(p) != mine, p.get("published_date", "")))
    items = "".join(
        f'<li><a href="{p["slug"]}.html">{html.escape(p["title"])}</a></li>'
        for p in others[:limit]
    )
    return f"""
        <nav class="guide-related" aria-label="Related guides">
          <h2>Related guides</h2>
          <ul>{items}</ul>
          <p><a href="index.html">All supplement and medication guides &rarr;</a></p>
        </nav>"""


def render_guide_html(post: dict, cfg: dict, all_posts: list) -> str:
    site_url = cfg["site_url"].rstrip("/")
    app_id = cfg["app_id"]
    pt = PROVIDER_TOKEN
    beacon = CF_BEACON
    slug = post["slug"]
    canonical_url = f"{site_url}/guides/{slug}.html"
    page_ct = guide_ct(slug)

    url_nav = make_asc_url(app_id, pt, guide_ct(slug, "nav"))
    url_footer = make_asc_url(app_id, pt, guide_ct(slug, "foot"))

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

    pitch_screen = post.get("pitch_screen", "01-never-miss-a-dose.webp")
    banner = smart_banner_tag(app_id, banner_ct("g", slug), canonical_url) if app_is_released(app_id) else ""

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
                "publisher": studio_publisher_schema(f"{site_url}/assets/app-icon-180.png"),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Pill Reminder Home", "item": f"{site_url}/"},
                    {"@type": "ListItem", "position": 2, "name": "Guides Hub", "item": f"{site_url}/guides/index.html"},
                    {"@type": "ListItem", "position": 3, "name": post["title"], "item": canonical_url}
                ]
            },
            software_app_schema(
                name="Supplement & Pill Reminder",
                app_id=app_id,
                canonical_app_url=f"{site_url}/",
                category="HealthApplication",
                description="Private, offline-first medication and supplement reminder for iPhone and iPad with refill alerts and dose history.",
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
        "pill-reminder",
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
  <link rel="icon" type="image/png" href="../assets/favicon-32.png" />
  <link rel="stylesheet" href="../styles.css" />
  <style>
    .guide-shell {{ max-width: 820px; margin: 48px auto 72px; background: var(--white, #fff); border-radius: 24px; padding: 44px; border: 1px solid var(--hairline-strong); box-shadow: var(--shadow-soft); }}
    .guide-shell h1 {{ font-size: clamp(1.9rem, 3.5vw, 2.5rem); color: var(--ink); line-height: 1.18; margin: 12px 0 14px; font-weight: 600; }}
    .guide-meta-bar {{ font-size: 0.86rem; color: var(--muted); font-weight: 600; margin-bottom: 28px; padding-bottom: 20px; border-bottom: 1px solid var(--hairline); }}
    .guide-app-card {{ margin: 32px 0; padding: 22px 24px; border-radius: 18px; background: #2c3646; color: #fff; }}
    .guide-app-card h3 {{ margin: 0 0 8px; font-size: 1.15rem; color: #fff; }}
    .guide-app-card p {{ margin: 0 0 14px; line-height: 1.6; color: rgba(255,255,255,.85); }}
    .guide-app-card a {{ display: inline-block; padding: 10px 18px; border-radius: 999px; background: #fff; color: #2c3646; font-weight: 600; text-decoration: none; }}
    .guide-content h2 {{ font-size: 1.38rem; color: var(--brand-dark); margin: 32px 0 12px; font-weight: 600; }}
    .guide-content p, .guide-content li {{ font-size: 1.02rem; line-height: 1.72; color: var(--ink-soft); margin-bottom: 14px; }}
    .guide-content ul, .guide-content ol {{ padding-left: 22px; margin-bottom: 18px; }}
    .guide-table-wrap {{ overflow-x: auto; margin: 24px 0 32px; }}
    .guide-table {{ width: 100%; border-collapse: collapse; font-size: 0.95rem; text-align: left; }}
    .guide-table th {{ background: var(--paper-deep); color: var(--ink); font-weight: 600; padding: 12px 16px; border: 1px solid var(--hairline-strong); }}
    .guide-table td {{ padding: 12px 16px; border: 1px solid var(--hairline-strong); color: var(--ink-soft); }}
    .guide-callout {{ background: var(--due-soft); border-left: 4px solid var(--due); padding: 16px 20px; border-radius: 0 12px 12px 0; margin: 24px 0; font-size: 0.96rem; line-height: 1.6; color: var(--ink); }}
    .guide-callout strong {{ display: block; margin-bottom: 4px; color: var(--brand-dark); }}
    .guide-medical-disclaimer p {{ margin: 0; }}
    .guide-disclaimer-reviewed {{ margin: 10px 0 0; font-size: 0.88rem; color: var(--muted); }}
    .app-pitch-card {{ background: linear-gradient(135deg, var(--paper-deep) 0%, var(--white, #fff) 100%); border: 1.5px solid var(--hairline-strong); border-radius: 20px; padding: 28px 32px; display: flex; align-items: center; justify-content: space-between; gap: 24px; margin: 36px 0; }}
    .app-pitch-card .eyebrow {{ font-size: 0.78rem; font-weight: 600; color: var(--taken); margin-bottom: 6px; }}
    .app-pitch-card h3 {{ font-size: 1.25rem; font-weight: 600; color: var(--ink); margin: 0 0 8px; }}
    .app-pitch-card p {{ font-size: 0.94rem; color: var(--ink-soft); margin-bottom: 16px; }}
    .guide-faq-box {{ margin-top: 38px; padding-top: 28px; border-top: 1px solid var(--hairline); }}
    .guide-faq-item {{ background: var(--paper); border-radius: 14px; padding: 16px 20px; margin-bottom: 12px; }}
    .guide-faq-item summary {{ font-weight: 600; color: var(--ink); cursor: pointer; }}
    .guide-faq-item p {{ margin: 10px 0 0; font-size: 0.95rem; color: var(--ink-soft); }}
    .guide-related {{ margin-top: 38px; padding-top: 24px; border-top: 1px solid var(--hairline); }}
    .guide-related h2 {{ font-size: 1.2rem; color: var(--ink); margin: 0 0 12px; font-weight: 600; }}
    .guide-related ul {{ padding-left: 20px; margin: 0 0 12px; }}
    .guide-related li {{ margin-bottom: 8px; line-height: 1.5; }}
    .guide-related a {{ color: var(--taken); font-weight: 600; text-decoration: none; }}
    .guide-related a:hover {{ text-decoration: underline; }}
    .eyebrow-pill {{ display: inline-block; background: var(--brand-soft); color: var(--brand); font-size: 0.76rem; font-weight: 600; padding: 4px 10px; border-radius: 99px; letter-spacing: 0.04em; }}
  </style>
  <script type="application/ld+json">
{json.dumps(schema_graph, indent=2)}
  </script>
</head>
<body>
  <header class="header">
    <div class="content header-inner">
      <a href="../index.html" class="brand">
        <span class="brand-title">Supplement &amp; Pill Reminder</span>
      </a>
      <a href="{html.escape(url_nav)}" class="nav-download" target="_blank" rel="noopener">Get Pill Reminder</a>
    </div>
  </header>

  <main class="content">
    <article class="guide-shell">
      <span class="eyebrow-pill">{html.escape(post.get('category', 'Supplement Guide'))}</span>
      <h1>{html.escape(post['title'])}</h1>
      <div class="guide-meta-bar">
        Published {html.escape(post['published_date'])} · {html.escape(post.get('reading_time', '5 min read'))} · Supplement &amp; Medication Series
      </div>
      <div class="guide-content">
        {normalize_body_ct(post['body_html'], slug)}
      </div>
      <div class="guide-app-card">
        <h3>{html.escape(post.get('pitch_headline', 'Never miss a dose'))}</h3>
        <p>{html.escape(post.get('pitch_body', 'Flexible medication and supplement reminders on iPhone, fully offline.'))}</p>
        <a href="{html.escape(url_footer)}" target="_blank" rel="noopener">Download Pill Reminder on the App Store &rarr;</a>
      </div>
      {disclaimer_html}
      {faq_section_html}
      {related_guides_html(post, all_posts)}
    </article>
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

    cards_html = []
    for p in posts:
        cards_html.append(f"""
        <article class="feature-card" style="display: flex; flex-direction: column; align-items: flex-start; text-align: left; padding: 28px;">
          <span class="eyebrow-pill" style="margin-bottom: 10px;">{html.escape(p.get('category', 'Guide'))}</span>
          <h2 style="font-size: 1.25rem; font-weight: 600; margin: 4px 0 10px;"><a href="{p['slug']}.html" style="color: inherit; text-decoration: none;">{html.escape(p['title'])}</a></h2>
          <p style="font-size: 0.94rem; color: var(--muted); margin-bottom: 16px; line-height: 1.5;">{html.escape(p.get('summary_excerpt', p['meta_description']))}</p>
          <a href="{p['slug']}.html" style="font-weight: 600; color: var(--taken); text-decoration: none; font-size: 0.92rem; margin-top: auto;">Read Guide ({html.escape(p.get('reading_time', '5 min'))}) &rarr;</a>
        </article>""")

    empty_placeholder = ""
    if not cards_html:
        empty_placeholder = "<p style='color: var(--muted); grid-column: 1/-1;'>New guides coming soon.</p>"

    hub_extras = guides_hub_head_extras(
        title="Supplement Timing & Medication Guides | Pill Reminder",
        description="Guides on supplement timing, absorption, missed doses and daily dosing schedules, with links to NIH and CDC sources.",
        canonical_url=canonical_url,
        site_url=site_url,
        app_name="Supplement & Pill Reminder",
        og_image=f"{site_url}/assets/app-icon-512.png",
        posts=posts,
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Supplement Timing & Medication Guides | Pill Reminder</title>
  <meta name="description" content="Guides on supplement timing, absorption, missed doses and daily dosing schedules, with links to NIH and CDC sources." />
  <link rel="canonical" href="{canonical_url}" />
  {banner}
{hub_extras}
  <link rel="icon" type="image/png" href="../assets/favicon-32.png" />
  <link rel="stylesheet" href="../styles.css" />
</head>
<body>
  <header class="header">
    <div class="content header-inner">
      <a href="../index.html" class="brand">
        <span class="brand-title">Supplement &amp; Pill Reminder</span>
      </a>
      <a href="{html.escape(url_nav)}" class="nav-download" target="_blank" rel="noopener">Get Pill Reminder</a>
    </div>
  </header>

  <main class="content" style="padding: 56px 20px 80px;">
    <div style="text-align: center; max-width: 680px; margin: 0 auto 48px;">
      <span class="eyebrow-pill" style="margin-bottom: 12px;">Supplement &amp; medication guides</span>
      <h1 style="font-size: clamp(2rem, 4vw, 2.8rem); font-weight: 600; color: var(--ink); margin: 12px 0;">Supplement &amp; Medication Guides</h1>
      <p style="font-size: 1.05rem; color: var(--muted); line-height: 1.6;">Timing, nutrient pairing, missed doses, and science-backed supplement schedules.</p>
    </div>

    <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 24px;">
      {''.join(cards_html)}{empty_placeholder}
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
