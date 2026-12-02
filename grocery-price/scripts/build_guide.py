#!/usr/bin/env python3
"""
Static Programmatic SEO Guide Builder for Grocery Price Scanner Website.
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
    smart_banner_tag,
    software_app_schema,
    studio_publisher_schema,
)

GUIDES_DIR = os.path.join(ROOT_DIR, "guides")
POSTS_DIR = os.path.join(GUIDES_DIR, "posts")
CONFIG_PATH = os.path.join(GUIDES_DIR, "seo_config.json")


def get_seo_title(post):
    """<title> tag: keyword-first title, ' | Grocery Price Scanner' suffix only if it fits in 60 chars."""
    base = (post.get("seo_title") or post["title"]).strip()
    branded = base + " | Grocery Price Scanner"
    return branded if len(branded) <= 60 else base


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def related_guides_html(post: dict, all_posts: list, limit: int = 4) -> str:
    """'Related guides' block: other English guides, the two calculators, the hub and the app page."""
    if post.get("lang", "en") != "en":
        return ""
    others = [p for p in all_posts if p["slug"] != post["slug"] and p.get("lang", "en") == "en"][:limit]
    items = "".join(
        f'<li><a href="{p["slug"]}.html">{html.escape(p["title"])}</a></li>'
        for p in others
    )
    items += '<li><a href="../tools/unit-price-calculator/">Unit price calculator (per oz, lb, g, kg)</a></li>'
    items += '<li><a href="../tools/shrinkflation-calculator/">Shrinkflation calculator</a></li>'
    return f"""
      <nav class="guide-related" aria-label="Related guides">
        <h2>Related grocery price guides</h2>
        <ul>{items}</ul>
        <p><a href="index.html">All grocery price guides &rarr;</a> · <a href="../index.html">Grocery Price Scanner app</a></p>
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

    pitch_screen = post.get("pitch_screen", "scanner_ui.png")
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
                "image": f"{site_url}/assets/screenshots/{pitch_screen}",
                "author": author_person_schema(),
                "publisher": studio_publisher_schema(f"{site_url}/assets/app-icon.png"),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Grocery Price Home", "item": f"{site_url}/"},
                    {"@type": "ListItem", "position": 2, "name": "Guides Hub", "item": f"{site_url}/guides/index.html"},
                    {"@type": "ListItem", "position": 3, "name": post["title"], "item": canonical_url}
                ]
            },
            software_app_schema(
                name="Grocery Price Scanner",
                app_id=app_id,
                canonical_app_url=f"{site_url}/",
                category="ShoppingApplication",
                description="Track supermarket price history, scan shelf tags, compare unit prices, and spot shrinkflation on iPhone.",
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
          <details open class="guide-faq-item" style="background:#f9fafb;border-radius:12px;padding:16px 20px;margin-bottom:12px;border:1px solid #e5e7eb;">
            <summary style="font-weight:600;color:#111827;cursor:pointer;">{q}</summary>
            <p style="margin:10px 0 0;font-size:0.95rem;color:#4b5563;line-height:1.6;">{a}</p>
          </details>""")

    lang = post.get("lang", "en")
    faq_heading = post.get("faq_heading", "Domande Frequenti" if lang == "it" else "Frequently Asked Questions")
    nav_btn_text = post.get("nav_btn_text", "Scarica Gratis per iPhone" if lang == "it" else "Get iPhone Scanner Free")
    app_cta_text = post.get("pitch_button_label", "Confronta i Prezzi su App Store &rarr;" if lang == "it" else "Compare Prices on App Store &rarr;")
    meta_prefix = "Pubblicato il" if lang == "it" else "Published"
    meta_series = post.get("meta_series", "Guida Pratica alla Spesa Intelligente" if lang == "it" else "Grocery Price Scanner Research Series")

    faq_section_html = ""
    if faq_html_items:
        faq_section_html = f"""
        <section style="margin-top:40px;padding-top:28px;border-top:1px solid #e5e7eb;">
          <h2 style="font-size:1.4rem;font-weight:600;color:#111827;margin-bottom:18px;">{faq_heading}</h2>
          {''.join(faq_html_items)}
        </section>"""

    return f"""<!DOCTYPE html>
<html lang="{lang}">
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
  <meta property="og:image" content="{site_url}/assets/screenshots/{pitch_screen}" />
  <link rel="icon" type="image/png" href="../assets/app-icon.png" />
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #fdfdfd; color: #1f2937; margin: 0; line-height: 1.6; }}
    .site-nav {{ background: #fff; border-bottom: 1px solid #e5e7eb; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; max-width: 1040px; margin: 0 auto; }}
    .site-nav a {{ text-decoration: none; color: #111827; font-weight: 600; display: inline-flex; align-items: center; gap: 8px; }}
    .site-nav .btn {{ background: #16a34a; color: #fff; padding: 8px 16px; border-radius: 99px; font-size: 0.88rem; }}
    .guide-wrap {{ max-width: 820px; margin: 40px auto 72px; background: #fff; border-radius: 20px; padding: 40px; border: 1px solid #e5e7eb; box-shadow: 0 4px 20px rgba(0,0,0,0.04); }}
    .guide-wrap h1 {{ font-size: clamp(1.8rem, 3.5vw, 2.4rem); color: #111827; line-height: 1.2; margin: 12px 0 16px; font-weight: 600; }}
    .guide-meta {{ font-size: 0.86rem; color: #6b7280; font-weight: 600; margin-bottom: 24px; padding-bottom: 16px; border-bottom: 1px solid #f3f4f6; }}
    .guide-content h2 {{ font-size: 1.35rem; color: #111827; margin: 32px 0 12px; font-weight: 600; }}
    .guide-content p, .guide-content li {{ font-size: 1.02rem; line-height: 1.72; color: #374151; margin-bottom: 14px; }}
    .guide-content ul, .guide-content ol {{ padding-left: 22px; margin-bottom: 18px; }}
    .guide-table {{ width: 100%; border-collapse: collapse; margin: 24px 0 32px; font-size: 0.94rem; }}
    .guide-table th {{ background: #f3f4f6; padding: 12px 14px; text-align: left; border: 1px solid #e5e7eb; font-weight: 600; }}
    .guide-table td {{ padding: 12px 14px; border: 1px solid #e5e7eb; }}
    .guide-callout {{ background: #f0fdf4; border-left: 4px solid #16a34a; padding: 16px 20px; border-radius: 0 12px 12px 0; margin: 24px 0; font-size: 0.96rem; }}
    .guide-callout strong {{ display: block; margin-bottom: 4px; color: #166534; }}
    .app-card {{ background: linear-gradient(135deg, #f0fdf4 0%, #fff 100%); border: 1.5px solid #bbf7d0; border-radius: 18px; padding: 26px 30px; margin: 36px 0; display: flex; align-items: center; justify-content: space-between; gap: 24px; }}
    .app-card h3 {{ font-size: 1.22rem; font-weight: 600; color: #166534; margin: 0 0 6px; }}
    .app-card p {{ font-size: 0.92rem; color: #374151; margin: 0 0 14px; }}
    .app-card a {{ display: inline-block; background: #16a34a; color: #fff; padding: 9px 18px; border-radius: 99px; text-decoration: none; font-weight: 600; font-size: 0.88rem; }}
    .eyebrow {{ display: inline-block; background: #dcfce7; color: #166534; font-size: 0.74rem; font-weight: 600; padding: 4px 10px; border-radius: 99px; letter-spacing: 0.04em; }}
    .guide-related {{ margin-top: 36px; padding: 22px 24px; border-radius: 16px; background: #f9fafb; border: 1px solid #e5e7eb; }}
    .guide-related h2 {{ font-size: 1.15rem; color: #111827; margin: 0 0 10px; font-weight: 600; }}
    .guide-related ul {{ padding-left: 20px; margin: 0 0 12px; }}
    .guide-related li {{ font-size: 0.98rem; line-height: 1.6; color: #374151; margin-bottom: 6px; }}
    .guide-related a {{ color: #166534; }}
    .guide-related p {{ margin: 0; font-size: 0.92rem; color: #6b7280; }}
  </style>
  <script type="application/ld+json">
{json.dumps(schema_graph, indent=2)}
  </script>
</head>
<body>
  <div class="site-nav">
    <a href="../index.html">
      <img src="../assets/app-icon.png" width="30" height="30" style="border-radius:6px;" alt="Logo" />
      <span>Grocery Price Scanner</span>
    </a>
    <a href="{html.escape(url_nav)}" class="btn" target="_blank" rel="noopener">{nav_btn_text}</a>
  </div>

  <main style="padding: 0 16px;">
    <article class="guide-wrap">
      <span class="eyebrow">{html.escape(post.get('category', 'Smart Shopping Guide'))}</span>
      <h1>{html.escape(post['title'])}</h1>
      <div class="guide-meta">
        {meta_prefix} {html.escape(post['published_date'])} · {html.escape(post.get('reading_time', '5 min read'))} · {meta_series}
      </div>
      <div class="guide-content">
        {normalize_body_ct(post['body_html'], slug)}
      </div>
      <div class="app-card">
        <div>
          <h3>{html.escape(post.get('pitch_headline', 'Scan & compare grocery prices in seconds'))}</h3>
          <p>{html.escape(post.get('pitch_body', 'Calculate unit prices automatically with your camera.'))}</p>
          <a href="{html.escape(url_footer)}" target="_blank" rel="noopener">{app_cta_text}</a>
        </div>
      </div>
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
        <article style="background:#fff;border:1px solid #e5e7eb;border-radius:16px;padding:24px;display:flex;flex-direction:column;align-items:flex-start;">
          <span style="display:inline-block;background:#dcfce7;color:#166534;font-size:0.74rem;font-weight:600;padding:3px 9px;border-radius:99px;margin-bottom:10px;">{html.escape(p.get('category', 'Guide'))}</span>
          <h2 style="font-size:1.22rem;font-weight:600;margin:4px 0 10px;"><a href="{p['slug']}.html" style="color:#111827;text-decoration:none;">{html.escape(p['title'])}</a></h2>
          <p style="font-size:0.92rem;color:#4b5563;margin-bottom:16px;line-height:1.5;">{html.escape(p.get('summary_excerpt', p['meta_description']))}</p>
          <a href="{p['slug']}.html" style="font-weight:600;color:#16a34a;text-decoration:none;font-size:0.9rem;margin-top:auto;">Read Guide ({html.escape(p.get('reading_time', '5 min'))}) &rarr;</a>
        </article>""")

    hub_extras = guides_hub_head_extras(
        title="Grocery Shopping & Unit Price Guides | Grocery Price Scanner",
        description="Master grocery unit price math, spot shrinkflation tricks, compare bulk vs regular package costs, and beat food inflation with smart shopping guides.",
        canonical_url=canonical_url,
        site_url=site_url,
        app_name="Grocery Price Scanner",
        og_image=f"{site_url}/assets/app-icon.png",
        posts=posts,
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Grocery Shopping & Unit Price Guides | Grocery Price Scanner</title>
  <meta name="description" content="Master grocery unit price math, spot shrinkflation tricks, compare bulk vs regular package costs, and beat food inflation with smart shopping guides." />
  <link rel="canonical" href="{canonical_url}" />
  {banner}
{hub_extras}
  <link rel="icon" type="image/png" href="../assets/app-icon.png" />
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #fdfdfd; color: #1f2937; margin: 0; line-height: 1.6; }}
    .site-nav {{ background: #fff; border-bottom: 1px solid #e5e7eb; padding: 14px 24px; display: flex; justify-content: space-between; align-items: center; max-width: 1040px; margin: 0 auto; }}
    .site-nav a {{ text-decoration: none; color: #111827; font-weight: 600; }}
    .site-nav .btn {{ background: #16a34a; color: #fff; padding: 8px 16px; border-radius: 99px; font-size: 0.88rem; }}
  </style>
</head>
<body>
  <div class="site-nav">
    <a href="../index.html">Grocery Price Scanner</a>
    <a href="{html.escape(url_nav)}" class="btn" target="_blank" rel="noopener">Get Scanner on App Store</a>
  </div>
  <main style="max-width:1040px;margin:48px auto 80px;padding:0 20px;">
    <div style="text-align:center;max-width:640px;margin:0 auto 48px;">
      <h1 style="font-size:clamp(2rem,3.8vw,2.7rem);font-weight:600;color:#111827;margin:12px 0;">Smart Grocery &amp; Unit Price Guides</h1>
      <p style="font-size:1.05rem;color:#4b5563;">How to calculate true price per ounce, beat supermarket shrinkflation, and find genuine bulk savings.</p>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fill, minmax(320px, 1fr));gap:24px;">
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
