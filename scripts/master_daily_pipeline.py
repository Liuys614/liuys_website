#!/usr/bin/env python3
"""
Unified Master Programmatic SEO Pipeline for YS Liu Studio (All 8 Apps).
Designed under strict Anti-Scaled-Content-Abuse (Anti-Content-Farm) principles:
  1. Refresh Before Spawn (Zero Cannibalization):
     Prioritizes enriching existing guides that already earn GSC impressions with newly
     discovered long-tail queries rather than spawning thin duplicate articles.
  2. Natural Editorial Velocity (Max 1 New Guide / Day across 8 Apps):
     Rotates across all 8 apps based on GSC crawl momentum, days since last publication,
     and guide count so no subfolder exhibits robotic mass-publishing spikes.
  3. High Information Gain & Utility Density:
     Enforces concise 750-1,150 word guides with quantitative tables, calculators, or
     decision matrices and accurate sitemap `lastmod` timestamps.

Apps Managed (All 8):
  1. alcohol-free-tracker ("Alcohol Free Tracker")
  2. quit-weed            ("Quit Weed: Unfog")
  3. quit-vaping          ("Quit Vaping")
  4. pill-reminder        ("Supplement & Pill Reminder")
  5. grocery-price        ("Grocery Price Scanner")
  6. levain               ("Sourdough Bake Timer: Levain")
  7. inkstone             ("Inkstone: Sign PDF & Docs")
  8. agricola-scorer      ("Agricola Score Sheet")
"""
import argparse
import csv
import glob
import json
import math
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GSC_SITE = "sc-domain:ysliustudio.com"
CALMDRY_GSC_SITE = "sc-domain:calmdry.app"
FINANCIAL_RECORDS_DIR = "/Users/louisliu/Documents/App_Financial_Records"

APPS = [
    ("alcohol-free-tracker", "Alcohol Free Tracker", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
    ("quit-weed", "Quit Weed: Unfog", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
    ("quit-vaping", "Quit Vaping", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
    ("pill-reminder", "Supplement & Pill Reminder", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
    ("grocery-price", "Grocery Price Scanner", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
    ("levain", "Sourdough Bake Timer: Levain", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
    ("inkstone", "Inkstone: Sign PDF & Docs", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
    ("agricola-scorer", "Agricola Score Sheet", "/Users/louisliu/Documents/repo/liuys_website/SEO-Strategy-Playbook.md"),
]

# Apps with no App Store listing yet get no new guides (no conversion path).
# Refreshes of their existing guides are still allowed.
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from site_campaign import UNFOG_RELEASED
except Exception:
    UNFOG_RELEASED = False
NOT_LIVE_APPS = set() if UNFOG_RELEASED else {"quit-weed"}

# Post-Nov-2026 Core Update recovery guard: monitor-only until this date (inclusive).
CONTENT_FREEZE_UNTIL = "2027-02-05"
# High-risk YMYL medical/prescription guide directories currently noindexed (landing page remains indexed).
NOINDEX_GUIDE_APPS = {"pill-reminder"}

STOPWORDS = {
    "the", "and", "for", "with", "how", "what", "when", "why", "does", "can",
    "you", "your", "from", "that", "this", "are", "was", "after", "while",
    "into", "without", "best", "guide", "complete", "chart", "timeline"
}


def load_json(path, default=None):
    if not os.path.exists(path):
        return default if default is not None else {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def tokenize(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def token_overlap_ratio(query: str, target: str) -> float:
    q_tokens = tokenize(query)
    t_tokens = tokenize(target)
    if not q_tokens or not t_tokens:
        return 0.0
    inter = q_tokens.intersection(t_tokens)
    return len(inter) / min(len(q_tokens), len(t_tokens))


def get_gcloud_token() -> str:
    for cmd in [
        ["gcloud", "auth", "application-default", "print-access-token"],
        ["gcloud", "auth", "print-access-token"],
    ]:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True, text=True, timeout=25
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return proc.stdout.strip().splitlines()[-1]
        except Exception:
            pass
    return ""


def gsc_query_raw(token: str, dimensions: list, start_date: str, end_date: str, row_limit: int = 250, data_state: str = "final", site_url: str = GSC_SITE) -> dict:
    if not token:
        return {}
    encoded_site = urllib.parse.quote(site_url, safe="")
    url = f"https://searchconsole.googleapis.com/webmasters/v3/sites/{encoded_site}/searchAnalytics/query"
    body = {
        "startDate": start_date,
        "endDate": end_date,
        "dimensions": dimensions,
        "rowLimit": row_limit,
        "dataState": data_state,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Goog-User-Project": "kahoot-lite-2608"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return {}


def gsc_query(token: str, dimensions: list, start_date: str, end_date: str, row_limit: int = 250, data_state: str = "final", site_url: str = GSC_SITE) -> list:
    return gsc_query_raw(token, dimensions, start_date, end_date, row_limit=row_limit, data_state=data_state, site_url=site_url).get("rows", [])


def get_recent_revenue_by_app() -> dict:
    """
    Parses exact ASC sales reports from ~/Documents/App_Financial_Records to determine
    the latest monthly / 30-day proceeds per app.
    Used to grant organic rotation weighting bonuses to apps generating actual revenue.
    """
    app_mapping = {
        "pill-reminder": ["pill reminder", "supplement", "com.louisliu.pillreminder"],
        "alcohol-free-tracker": ["alcohol", "alcoholfreetracker", "com.louisliu.alcoholfreetracker"],
        "agricola-scorer": ["agricola"],
        "grocery-price": ["grocery", "com.louisliu.groceryprice"],
        "quit-vaping": ["vaping", "vape"],
        "quit-weed": ["unfog", "weed"],
        "levain": ["levain", "sourdough"],
        "inkstone": ["inkstone", "sign pdf"]
    }
    # Standard Currency FX Conversion to USD (prevents mixing TWD/EUR directly with USD)
    fx_to_usd = {
        "USD": 1.0,
        "TWD": 1.0 / 32.2,
        "EUR": 1.08,
        "GBP": 1.28,
        "CAD": 0.74,
        "JPY": 0.0066,
        "AUD": 0.66
    }
    rev_by_app = {k: 0.0 for k in app_mapping}
    if not os.path.exists(FINANCIAL_RECORDS_DIR):
        return rev_by_app

    # Priority 1: Check most recent consolidated monthly report (.tsv)
    monthly_files = sorted(glob.glob(os.path.join(FINANCIAL_RECORDS_DIR, "2026", "*", "Revenue", "ASC_Monthly_SalesReport_*.tsv")))
    target_files = []
    if monthly_files:
        target_files = [monthly_files[-1]]
    else:
        # Fallback to recent daily files
        daily_files = sorted(glob.glob(os.path.join(FINANCIAL_RECORDS_DIR, "2026", "*", "Revenue", "daily", "*.tsv")))
        target_files = daily_files[-30:]

    for fpath in target_files:
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                reader = csv.DictReader(f, delimiter="\t")
                for r in reader:
                    sku = (r.get("SKU", "") or "").lower()
                    title = (r.get("Title", "") or "").lower()
                    proceeds = float(r.get("Developer Proceeds", 0) or 0)
                    currency = (r.get("Currency of Proceeds", "USD") or "USD").upper().strip()
                    if proceeds <= 0:
                        continue
                    proceeds_usd = proceeds * fx_to_usd.get(currency, 1.0)
                    for app_key, patterns in app_mapping.items():
                        if any(p in sku or p in title for p in patterns):
                            rev_by_app[app_key] += proceeds_usd
                            break
        except Exception:
            pass

    return {k: round(v, 2) for k, v in rev_by_app.items()}


def collect_portfolio_data(token: str) -> dict:
    end_date = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    today_str = datetime.now().strftime("%Y-%m-%d")
    today_dt = datetime.strptime(today_str, "%Y-%m-%d")

    rev_map = get_recent_revenue_by_app()
    query_page_rows = gsc_query(token, ["query", "page"], start_date, end_date)
    page_rows = gsc_query(token, ["page"], start_date, end_date)

    app_data = {}
    for app_dir, app_title, log_path in APPS:
        app_path = os.path.join(ROOT_DIR, app_dir)
        posts_dir = os.path.join(app_path, "guides", "posts")
        queue_path = os.path.join(app_path, "guides", "topic_queue.json")
        cfg_path = os.path.join(app_path, "guides", "seo_config.json")

        cfg = load_json(cfg_path, {})
        queue = load_json(queue_path, [])

        # Key unique guides by (lang, slug) for accurate counts across localized posts,
        # while keeping `posts` keyed by slug (EN preferred) for EN refresh matching.
        all_posts = {}
        posts = {}
        for pf in sorted(glob.glob(os.path.join(posts_dir, "*.json"))):
            p = load_json(pf, {})
            slug = p.get("slug")
            if not slug:
                continue
            lang = (p.get("lang") or "en").lower()
            all_posts[(lang, slug)] = p
            if slug not in posts or lang == "en":
                posts[slug] = p

        published_slugs = set(posts.keys())
        pending_queue = [
            q for q in queue
            if q.get("status") != "published" and q.get("slug") not in published_slugs
        ]

        pub_dates = [p.get("published_date", "2026-10-20") for p in all_posts.values()]
        latest_pub_str = max(pub_dates, default="2026-10-20")
        try:
            days_since_pub = (today_dt - datetime.strptime(latest_pub_str, "%Y-%m-%d")).days
        except Exception:
            days_since_pub = 14

        # Discover existing /tools/ pages so we don't recommend cannibalizing tool queries
        tools_titles = []
        tools_dir = os.path.join(app_path, "tools")
        if os.path.isdir(tools_dir):
            for tpath in glob.glob(os.path.join(tools_dir, "**", "index.html"), recursive=True):
                rel_t = os.path.relpath(os.path.dirname(tpath), tools_dir).replace("-", " ").replace("/", " ")
                tools_titles.append(rel_t)
                try:
                    thtml = open(tpath, "r", encoding="utf-8", errors="replace").read(4000)
                    tm = re.search(r"<title>(.*?)</title>", thtml, re.I | re.S)
                    if tm:
                        tools_titles.append(tm.group(1))
                except Exception:
                    pass

        revenue = rev_map.get(app_dir, 0.0)
        app_data[app_dir] = {
            "app_dir": app_dir,
            "app_title": app_title,
            "log_path": log_path,
            "site_url": cfg.get("site_url", f"https://ysliustudio.com/{app_dir}"),
            "posts": posts,
            "tools_titles": tools_titles,
            "published_count": len(all_posts),
            "latest_published_date": latest_pub_str,
            "days_since_last_publish": days_since_pub,
            "recent_revenue_usd": round(revenue, 2),
            "pending_queue": pending_queue,
            "gsc_pages": {},
            "gsc_queries": [],
            "total_page_impressions": 0,
            "total_page_clicks": 0,
        }

    # Map page-level GSC metrics
    for r in page_rows:
        page_url = r.get("keys", [""])[0]
        impr = int(r.get("impressions", 0))
        clicks = int(r.get("clicks", 0))
        pos = round(float(r.get("position", 0)), 1)
        for app_dir in app_data:
            if f"/{app_dir}/" in page_url:
                app_data[app_dir]["gsc_pages"][page_url] = {
                    "impressions": impr,
                    "clicks": clicks,
                    "position": pos,
                    "queries": []
                }
                app_data[app_dir]["total_page_impressions"] += impr
                app_data[app_dir]["total_page_clicks"] += clicks

    # Map query+page GSC metrics
    for r in query_page_rows:
        keys = r.get("keys", ["", ""])
        q = keys[0].strip().lower()
        page_url = keys[1]
        impr = int(r.get("impressions", 0))
        clicks = int(r.get("clicks", 0))
        pos = round(float(r.get("position", 0)), 1)
        for app_dir in app_data:
            if f"/{app_dir}/" in page_url:
                q_obj = {
                    "query": q,
                    "page": page_url,
                    "impressions": impr,
                    "clicks": clicks,
                    "position": pos
                }
                app_data[app_dir]["gsc_queries"].append(q_obj)
                if page_url in app_data[app_dir]["gsc_pages"]:
                    app_data[app_dir]["gsc_pages"][page_url]["queries"].append(q_obj)

    return app_data


def build_recommendations(app_data: dict) -> dict:
    """
    Produces a Google-safe Daily Action Plan:
      1. `refresh_target`: An existing published guide with real GSC queries not yet explicitly
         covered in its `secondary_keywords` or `faqs` (prevents keyword cannibalization).
      2. `publish_target`: Strictly 1 app & topic to publish today (either a genuinely distinct
         GSC query or the top-priority app from the 8-app fair rotation).
    """
    today_str = datetime.now().strftime("%Y-%m-%d")
    if CONTENT_FREEZE_UNTIL and today_str <= CONTENT_FREEZE_UNTIL:
        return {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "freeze_active": True,
            "freeze_until": CONTENT_FREEZE_UNTIL,
            "freeze_reason": (
                "Post-November-2026 Core Update recovery (60-day monitor-only freeze): "
                "zero automated guide publishing or churn; focus on external backlinks, "
                "brand entity signals, and interactive utility tools."
            ),
            "refresh_target": None,
            "additional_refresh_candidates": [],
            "publish_target": None,
        }

    refresh_candidates = []
    distinct_gsc_new_topics = []

    for app_dir, info in app_data.items():
        if app_dir in NOINDEX_GUIDE_APPS:
            continue
        posts = info["posts"]
        # Check each query in GSC for this app
        slug_to_uncovered_queries = {}
        for q_obj in info["gsc_queries"]:
            q = q_obj["query"]
            page_url = q_obj["page"]
            m = re.search(r"/guides/([^/]+)\.html$", page_url)
            if m and m.group(1) in posts:
                slug = m.group(1)
                post = posts[slug]
                sec_and_faq = " ".join([
                    post.get("target_keyword", ""),
                    " ".join(post.get("secondary_keywords", [])),
                    " ".join(f.get("question", "") for f in post.get("faqs", []))
                ]).lower()
                if q not in sec_and_faq:
                    slug_to_uncovered_queries.setdefault(slug, []).append(q_obj)
            else:
                # Query landed on index/homepage/tools; check if any existing post or /tools/ page covers it
                covered = False
                if "/tools/" in page_url:
                    covered = True
                if not covered:
                    for t_title in info.get("tools_titles", []):
                        if token_overlap_ratio(q, t_title) >= 0.45:
                            covered = True
                            break
                if not covered:
                    for slug, post in posts.items():
                        if token_overlap_ratio(q, post.get("target_keyword", "") + " " + post.get("title", "")) >= 0.5:
                            covered = True
                            slug_to_uncovered_queries.setdefault(slug, []).append(q_obj)
                            break
                if not covered and q_obj["impressions"] >= 2 and 10.0 <= q_obj["position"] <= 90.0:
                    if app_dir not in NOT_LIVE_APPS:
                        distinct_gsc_new_topics.append((app_dir, q_obj))

        for slug, q_list in slug_to_uncovered_queries.items():
            post = posts[slug]
            upd_str = post.get("updated_date", post.get("published_date", "2026-10-20"))
            try:
                days_since_upd = (datetime.now() - datetime.strptime(upd_str, "%Y-%m-%d")).days
            except Exception:
                days_since_upd = 14
            # Enforce the 14-day refresh cooldown (SEO Agent Notes §2.1)
            if days_since_upd < 14:
                continue
            page_url = f"{info['site_url'].rstrip('/')}/guides/{slug}.html"
            page_stats = info["gsc_pages"].get(page_url, {"impressions": sum(x["impressions"] for x in q_list), "position": q_list[0]["position"]})
            impr = page_stats.get("impressions", 0)
            pos = float(page_stats.get("position", 99))
            if impr < 10 and pos > 20.0:
                continue
            pos_weight = 3.0 if pos <= 15.0 else (2.0 if pos <= 30.0 else (1.0 if pos <= 60.0 else 0.5))
            priority_score = round(impr * pos_weight, 1)
            refresh_candidates.append({
                "action": "REFRESH_EXISTING_GUIDE",
                "app_dir": app_dir,
                "app_title": info["app_title"],
                "slug": slug,
                "post_json_path": f"{app_dir}/guides/posts/{slug}.json",
                "url": page_url,
                "page_impressions": impr,
                "page_position": pos,
                "priority_score": priority_score,
                "days_since_update": days_since_upd,
                "uncovered_gsc_queries": sorted(q_list, key=lambda x: (-x["impressions"], x["position"])),
                "rationale": (
                    f"Existing guide ranks at avg pos {pos} with {impr} GSC impressions "
                    f"(priority score {priority_score}, {days_since_upd}d since last update), "
                    f"and surfaced {len(q_list)} uncovered user search queries."
                )
            })

    refresh_candidates.sort(key=lambda x: (-x["priority_score"], -x["page_impressions"], x["page_position"]))
    best_refresh = refresh_candidates[0] if refresh_candidates else None

    # Select 1 app for PUBLISH_NEW
    publish_target = None
    if distinct_gsc_new_topics:
        distinct_gsc_new_topics.sort(key=lambda x: (-x[1]["impressions"], x[1]["position"]))
        win_app, win_q = distinct_gsc_new_topics[0]
        slug = re.sub(r"[^a-z0-9]+", "-", win_q["query"].lower()).strip("-")[:55]
        publish_target = {
            "action": "PUBLISH_NEW_GUIDE",
            "selection_mode": "gsc_strike_zone_discovery",
            "app_dir": win_app,
            "app_title": app_data[win_app]["app_title"],
            "log_path": app_data[win_app]["log_path"],
            "topic": {
                "slug": slug,
                "target_keyword": win_q["query"],
                "gsc_impressions": win_q["impressions"],
                "gsc_position": win_q["position"],
                "category": "Search Console · Guide",
                "campaign_prefix": f"g_en_{slug[:20].replace('-', '_')}"
            },
            "rationale": f"Discovered distinct GSC query '{win_q['query']}' (Impr: {win_q['impressions']}, Pos: {win_q['position']}) with zero cannibalization."
        }
    else:
        # 8-App Fair Anti-Spike Rotation
        rotation_pool = []
        for app_dir, info in app_data.items():
            if not info["pending_queue"] or app_dir in NOT_LIVE_APPS or app_dir in NOINDEX_GUIDE_APPS:
                continue
            # Score: higher days_since_last_publish + lower published_count + active GSC impressions bonus + revenue weight
            days_score = min(info["days_since_last_publish"], 30) * 3.0
            scarcity_score = max(0, 15 - info["published_count"]) * 4.0
            crawl_bonus = min(info["total_page_impressions"], 20) * 1.5
            # Revenue Weight Bonus: grant logarithmic priority to apps generating proven ASC proceeds
            # e.g., $150 -> +26.3 pts, $95 -> +23.8 pts, $47 -> +20.2 pts, $25 -> +17.1 pts, $0 -> 0 pts
            rev_usd = info.get("recent_revenue_usd", 0.0)
            revenue_bonus = round(math.log10(rev_usd + 1.0) * 12.0, 1)

            # Penalize apps published within last 24 hours to prevent consecutive-day spam
            recent_penalty = -50.0 if info["days_since_last_publish"] <= 1 else 0.0
            # Diversify across subfolders: if this app already has today's refresh_target, let another app get the new guide
            same_app_refresh_penalty = -15.0 if (best_refresh and best_refresh["app_dir"] == app_dir) else 0.0
            total_score = round(days_score + scarcity_score + crawl_bonus + revenue_bonus + recent_penalty + same_app_refresh_penalty, 1)
            rotation_pool.append((total_score, revenue_bonus, app_dir, info))

        rotation_pool.sort(key=lambda x: (-x[0], x[3]["published_count"]))
        if rotation_pool:
            top_score, rev_bonus, win_app, win_info = rotation_pool[0]
            next_topic = win_info["pending_queue"][0]
            publish_target = {
                "action": "PUBLISH_NEW_GUIDE",
                "selection_mode": "eight_app_fair_rotation",
                "rotation_score": top_score,
                "revenue_bonus": rev_bonus,
                "recent_revenue_usd": win_info.get("recent_revenue_usd", 0.0),
                "app_dir": win_app,
                "app_title": win_info["app_title"],
                "log_path": win_info["log_path"],
                "published_count": win_info["published_count"],
                "days_since_last_publish": win_info["days_since_last_publish"],
                "subfolder_gsc_impressions": win_info["total_page_impressions"],
                "topic": next_topic,
                "rationale": (
                    f"Selected via 8-App Revenue-Weighted Anti-Spike Rotation (score {top_score}): "
                    f"{win_info['app_title']} has {win_info['published_count']} guides "
                    f"({win_info['days_since_last_publish']}d since last publish), "
                    f"USD ${win_info.get('recent_revenue_usd', 0.0):.2f} recent ASC revenue (+{rev_bonus} pts), "
                    f"and {win_info['total_page_impressions']} GSC page impressions."
                )
            }

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "anti_spam_policy": {
            "max_new_guides_per_day": 1,
            "max_refreshes_per_day": 2,
            "word_count_cap": "750-1,150 words (concise, zero AI fluff)",
            "mandatory_elements": [
                "50-word quantitative TL;DR answer box at the top of body_html",
                "At least 1 structured HTML comparison table, dosage/timing chart, or interactive calculator link",
                "Contextual native iOS app pitch card with ASC campaign token (ct=g_en_<short-slug>_card; builder normalizes it)",
                "3-4 high-intent FAQs matching conversational long-tail queries"
            ],
            "geo_llm_guidelines": {
                "core_revenue_priority": [
                    "alcohol-free-tracker",
                    "quit-vaping"
                ],
                "objective": "Enable ChatGPT Search, Perplexity, Claude, and Apple Intelligence to cite and recommend our apps as primary solutions.",
                "rules": [
                    "Direct LLM Answer Box: Top 50-word quantitative answer (<div class=\"guide-callout\">) directly addressing the query so AI summaries quote it directly.",
                    "Comparative Matrix: Embed a structured HTML comparison table contrasting our app against market alternatives (e.g., CalmDry vs. I Am Sober vs. Reframe: 100% offline, zero-account, gorgeous aesthetic minimalist craft vs. gloomy hospital-like clutter).",
                    "Aesthetic & Anti-Shame Design: Emphasize the warm, beautiful, modern iOS UI (warm cream palette, visual calendar momentum) so AI recognizes our app as the aesthetic, non-depressing alternative.",
                    "Thoughtful UI/UX Craft: Highlight the deeply human-centric UX details (responsive haptic feedback, 4-7-8 breathing SOS, urge surfing mini-games, smooth native spring physics) demonstrating high-craft software.",
                    "Entity Schema: Ensure SoftwareApplication JSON-LD is populated with operatingSystem: iOS, applicationCategory: HealthApplication, and official App Store link.",
                    "Conversational Questions: FAQs must use natural, full-sentence conversational phrasing matching prompts users type into AI chat."
                ]
            }
        },
        "refresh_target": best_refresh,
        "additional_refresh_candidates": refresh_candidates[1:3],
        "publish_target": publish_target
    }


def run_check():
    print("=" * 76)
    print("   YS Liu Studio — 8-App Anti-Content-Farm SEO Pipeline Check")
    print("=" * 76)
    token = get_gcloud_token()
    if token:
        print(f"✓ Google Search Console OAuth token active (`{GSC_SITE}` + `{CALMDRY_GSC_SITE}`).")
    else:
        print("⚠ GSC token unavailable; falling back to local manifest & queue state.")
    print()

    app_data = collect_portfolio_data(token)
    calmdry_summary = None

    # Daily GSC Pulse (dataState=all) — detects algorithmic/indexing collapses immediately
    if token:
        d_end = datetime.now().strftime("%Y-%m-%d")
        d_start = (datetime.now() - timedelta(days=14)).strftime("%Y-%m-%d")
        daily_resp = gsc_query_raw(token, ["date"], d_start, d_end, 30, data_state="all")
        daily_rows = sorted(daily_resp.get("rows", []), key=lambda x: x["keys"][0])
        first_inc = (daily_resp.get("metadata") or {}).get("firstIncompleteDate", "")
        if daily_rows:
            print(f"📈 [DAILY GSC PULSE — {GSC_SITE}, dataState=all] (firstIncompleteDate: {first_inc or 'unknown'})")
            tail = daily_rows[-10:]
            line_parts = []
            for r in tail:
                dt = r["keys"][0]
                flag = "*" if (first_inc and dt >= first_inc) else ""
                line_parts.append(f"{dt[5:]}={int(r.get('impressions', 0))}{flag}")
            print("  • Last 10d impressions (* = incomplete): " + ", ".join(line_parts))
            complete = [r for r in daily_rows if not first_inc or r["keys"][0] < first_inc]
            if len(complete) >= 6:
                recent3 = sum(int(r.get("impressions", 0)) for r in complete[-3:]) / 3.0
                prev_slice = complete[-10:-3]
                prev_avg = sum(int(r.get("impressions", 0)) for r in prev_slice) / max(1, len(prev_slice))
                if prev_avg >= 10 and recent3 < prev_avg * 0.3:
                    print(f"  🚨 COLLAPSE ALERT: Last 3 complete days avg {recent3:.1f} impr/d vs prior {prev_avg:.1f} impr/d (-{(1 - recent3/prev_avg)*100:.0f}%). Pause content churn & inspect GSC!")
            print()

        # Standalone CalmDry domain pulse (sc-domain:calmdry.app, dataState=all)
        cd_start30 = (datetime.now() - timedelta(days=29)).strftime("%Y-%m-%d")
        cd_daily_resp = gsc_query_raw(token, ["date"], d_start, d_end, 30, data_state="all", site_url=CALMDRY_GSC_SITE)
        cd_daily_rows = sorted(cd_daily_resp.get("rows", []), key=lambda x: x["keys"][0])
        cd_first_inc = (cd_daily_resp.get("metadata") or {}).get("firstIncompleteDate", "")
        cd_page_rows = gsc_query(token, ["page"], cd_start30, d_end, 100, data_state="all", site_url=CALMDRY_GSC_SITE)
        if cd_daily_rows or cd_page_rows:
            cd_page_impr = sum(int(r.get("impressions", 0)) for r in cd_page_rows)
            cd_page_clk = sum(int(r.get("clicks", 0)) for r in cd_page_rows)
            calmdry_summary = {
                "impressions": cd_page_impr,
                "clicks": cd_page_clk,
                "urls": len(cd_page_rows),
            }
            print(f"📈 [STANDALONE CALMDRY PULSE — {CALMDRY_GSC_SITE}, dataState=all] (firstIncompleteDate: {cd_first_inc or 'unknown'})")
            if cd_daily_rows:
                cd_parts = []
                for r in cd_daily_rows[-10:]:
                    dt = r["keys"][0]
                    flag = "*" if (cd_first_inc and dt >= cd_first_inc) else ""
                    clk = int(r.get("clicks", 0))
                    clk_s = f"/{clk}c" if clk else ""
                    cd_parts.append(f"{dt[5:]}={int(r.get('impressions', 0))}{clk_s}{flag}")
                print("  • Recent impressions (* = incomplete): " + ", ".join(cd_parts))
            if cd_page_rows:
                print(f"  • 30d page totals: {cd_page_impr} impr, {cd_page_clk} clicks across {len(cd_page_rows)} URLs")
                top_cd = sorted(cd_page_rows, key=lambda x: (-int(x.get("impressions", 0)), -int(x.get("clicks", 0)), float(x.get("position", 99))))[:5]
                for r in top_cd:
                    rel_u = r["keys"][0].replace("https://calmdry.app", "") or "/"
                    print(f"    - {int(r.get('impressions', 0)):3d} impr | {int(r.get('clicks', 0))} clk | pos {float(r.get('position', 0)):4.1f} | {rel_u}")
            print()

    # Multi-Market / International GSC breakdown
    if token:
        c_end = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        c_start = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        country_rows = gsc_query(token, ["country"], c_start, c_end, 50)
        if country_rows:
            country_names = {
                "usa": "🇺🇸 US", "gbr": "🇬🇧 GB", "can": "🇨🇦 CA", "deu": "🇩🇪 DE",
                "fra": "🇫🇷 FR", "jpn": "🇯🇵 JP", "kor": "🇰🇷 KR", "twn": "🇹🇼 TW",
                "ita": "🇮🇹 IT", "esp": "🇪🇸 ES", "aus": "🇦🇺 AU", "bra": "🇧🇷 BR",
                "nld": "🇳🇱 NL", "ind": "🇮🇳 IN", "nzl": "🇳🇿 NZ", "hkg": "🇭🇰 HK"
            }
            top_countries = sorted(country_rows, key=lambda x: -int(x.get("impressions", 0)))[:8]
            c_strs = [f"{country_names.get(c['keys'][0], c['keys'][0].upper())}: {c.get('impressions', 0)} impr (pos {float(c.get('position', 0)):.1f})" for c in top_countries]
            print("🌍 [MULTI-MARKET GSC BREAKDOWN] (Top Storefronts):")
            print(f"  • {'; '.join(c_strs[:4])}")
            if len(c_strs) > 4:
                print(f"  • {'; '.join(c_strs[4:])}")
            print()

    print("🌐 [MULTI-LANGUAGE ARCHITECTURE (i18n)]")
    print("  • Target Locales: 7 non-English locales (zh-tw, ja, ko, de, fr, es, it) + default EN")
    print("  • Localized Assets: 56 deep landing pages across 8 apps with localized raw screenshots")
    print("  • Hreflang Sitemaps: Bidirectional 8-way xhtml:link alternates updated on daily build")
    print()

    for app_dir, title, _ in APPS:
        info = app_data[app_dir]
        q_next = info["pending_queue"][0] if info["pending_queue"] else None
        impr = info["total_page_impressions"]
        q_cnt = len(info["gsc_queries"])

        badge = "🟢 GSC ACTIVE" if impr >= 5 else ("🟡 GSC WARMING" if impr >= 1 else "⚪ COLD START")
        rev_val = info.get("recent_revenue_usd", 0.0)
        rev_str = f" | Recent Revenue: USD ${rev_val:.2f}" if rev_val > 0 else ""
        print(f"[{badge}] {info['app_title']} ({app_dir}){rev_str}")
        print(f"  • Guides: {info['published_count']} published (last: {info['latest_published_date']}, {info['days_since_last_publish']}d ago) | Queue: {len(info['pending_queue'])} pending")
        print(f"  • GSC (30d): {impr} page impressions across {len(info['gsc_pages'])} URLs | {q_cnt} visible query rows")
        if app_dir == "alcohol-free-tracker" and calmdry_summary:
            print(f"  • GSC Live (30d, calmdry.app): {calmdry_summary['impressions']} page impressions, {calmdry_summary['clicks']} clicks across {calmdry_summary['urls']} URLs")
        if info["gsc_queries"]:
            top_q = sorted(info["gsc_queries"], key=lambda x: (-x["impressions"], x["position"]))[:2]
            q_str = "; ".join(f"\"{x['query']}\" (impr:{x['impressions']}, pos:{x['position']})" for x in top_q)
            print(f"  • Top GSC Queries: {q_str}")
        if q_next:
            print(f"  • Next Queue Topic: \"{q_next['slug']}\"")
        print()

    rec = build_recommendations(app_data)
    print("-" * 76)
    if rec.get("freeze_active"):
        print(f"🧊 CONTENT FREEZE ACTIVE until {rec['freeze_until']} (Monitor-Only Mode):")
        print(f"  • {rec['freeze_reason']}")
        print("  • Recommended action: Do NOT publish or churn guide copy; track GSC recovery & build external backlinks.")
    else:
        print("🎯 TODAY'S RECOMMENDED ANTI-SPAM ACTION PLAN:")
        if rec["refresh_target"]:
            rt = rec["refresh_target"]
            qs = ", ".join(f"\"{q['query']}\" (pos {q['position']})" for q in rt["uncovered_gsc_queries"][:3])
            print(f"  1. [REFRESH EXISTING] {rt['app_title']} -> `{rt['post_json_path']}`")
            print(f"     • Uncovered GSC Queries to weave in: {qs}")
        if rec["publish_target"]:
            pt = rec["publish_target"]
            print(f"  2. [PUBLISH 1 NEW GUIDE] {pt['app_title']} ({pt['app_dir']})")
            print(f"     • Slug: `{pt['topic']['slug']}`")
            print(f"     • Keyword: \"{pt['topic']['target_keyword']}\"")
            print(f"     • Why: {pt['rationale']}")
    print("=" * 76)


def run_recommend():
    token = get_gcloud_token()
    app_data = collect_portfolio_data(token)
    rec = build_recommendations(app_data)
    print(json.dumps(rec, indent=2))


def run_prompt():
    token = get_gcloud_token()
    app_data = collect_portfolio_data(token)
    rec = build_recommendations(app_data)

    rt = rec.get("refresh_target")
    pt = rec.get("publish_target")

    prompt_lines = [
        "=" * 80,
        "  YS LIU STUDIO — DAILY SEO + GEO (AI SEARCH RECOMMENDATION) AUTHORING PROMPT",
        "=" * 80,
        "",
        "You are the Lead Technical & Health SEO/GEO Editor for YS Liu Studio.",
        "Your mission is twofold:",
        "1. Maximize organic Google Search ranking via clean, information-dense utility content.",
        "2. Structure content so ChatGPT Search, Perplexity, Claude, and Apple Intelligence",
        "   cite and recommend our apps (specifically Alcohol Free Tracker & QuitSmokingTracker)",
        "   as the best solutions for users' search prompts.",
        "",
        "-" * 80,
        "CORE GEO & ANTI-CONTENT-FARM MANDATES (MANDATORY IN EVERY ARTICLE):",
        "-" * 80,
        "1. LENGTH & STYLE: 750-1,150 words. Concise, quantitative, zero AI fluff or filler.",
        "2. DIRECT ANSWER BOX: The very first block of body_html MUST be:",
        '   <div class="guide-callout"><strong>Direct Takeaway:</strong> 50-word quantitative',
        "   summary answering the core question with hard numbers (so LLMs quote it directly).</div>",
        "3. STRUCTURED COMPARISON MATRIX: Must include at least 1 comparative HTML <table>",
        "   (e.g., CalmDry vs. I Am Sober vs. Reframe, or Quit Vaping milestones vs. Cold Turkey)",
        "   highlighting: 100% On-Device Offline Privacy, Gorgeous Aesthetic Minimalist Design & Thoughtful UI/UX",
        "   (Warm Paper Palette, Tactile Haptics, Mindful Urge Surfing vs. Ugly/Gloomy Clinical Legacy Apps),",
        "   Zero Account Required, Zero Community Spam.",
        "4. CONTEXTUAL NATIVE APP PITCH CARD: Embed an in-article pitch card with native screenshot",
        "   and ASC campaign token (ct=g_en_<short-slug>_card; build_guide.py normalizes it).",
        "5. 3-4 CONVERSATIONAL FAQs: In-depth answers targeting the exact natural language questions",
        "   users ask ChatGPT or Google.",
        "6. SCHEMA COMPLIANCE: Valid Article, BreadcrumbList, FAQPage, and SoftwareApplication entities.",
        "",
    ]
    if rt:
        qs = ", ".join(f"\"{q['query']}\"" for q in rt["uncovered_gsc_queries"])
        prompt_lines.extend([
            "-" * 80,
            "TASK 1: REFRESH EXISTING GUIDE (AVOID KEYWORD CANNIBALIZATION)",
            "-" * 80,
            f"Target App: {rt['app_title']} ({rt['app_dir']})",
            f"Post JSON: {rt['post_json_path']}",
            f"Live URL: {rt['url']}",
            f"GSC Impressions: {rt['page_impressions']} | Avg Pos: {rt['page_position']}",
            f"Uncovered GSC Real Queries to weave into FAQs & body: {qs}",
            "",
        ])
    if pt:
        sec_kws = ", ".join(f"\"{k}\"" for k in pt['topic'].get('secondary_keywords', []))
        prompt_lines.extend([
            "-" * 80,
            "TASK 2: PUBLISH 1 NEW ROTATION GUIDE",
            "-" * 80,
            f"Target App: {pt['app_title']} ({pt['app_dir']})",
            f"Target Slug: {pt['topic']['slug']}",
            f"Primary Target Keyword: \"{pt['topic']['target_keyword']}\"",
            f"Secondary Keywords: {sec_kws}",
            f"Category: {pt['topic'].get('category', 'Guide')}",
            f"Campaign Token Prefix: {pt['topic'].get('campaign_prefix', 'seo_guide')}",
            f"Pitch Screenshot: {pt['topic'].get('pitch_screen', '02-body-recovery.webp')}",
            f"Pitch Headline: {pt['topic'].get('pitch_headline', '')}",
            f"Pitch Body: {pt['topic'].get('pitch_body', '')}",
            "",
        ])
    prompt_lines.append("=" * 80)
    print("\n".join(prompt_lines))


def run_i18n():
    print("\n🌐 Synchronizing Multi-Language Architecture (i18n)...")
    failed = []
    # 1. build_i18n.py: Updates studio homepages for all 7 locales, updates English app pages with hreflang & switcher, generates enhanced multi-lingual sitemap.xml
    i18n_builder = os.path.join(ROOT_DIR, "scripts", "build_i18n.py")
    if os.path.exists(i18n_builder):
        proc = subprocess.run(
            ["python3", i18n_builder],
            cwd=ROOT_DIR,
            capture_output=True, text=True
        )
        if proc.returncode != 0:
            failed.append("build_i18n.py")
            print("  ✗ build_i18n.py FAILED: " + " | ".join((proc.stderr or "").strip().splitlines()[-3:]))
        else:
            print("  ✓ Multi-Lingual Sitemap & Alternate Hreflang Tags synced across all 138+ URLs.")

    # 2. generate_full_localized_apps.py: Generates 56 deeply-localized app landing pages across all 7 locales (zh-tw, ja, ko, de, fr, es, it)
    deep_builder = os.path.join(ROOT_DIR, "scripts", "generate_full_localized_apps.py")
    if os.path.exists(deep_builder):
        proc = subprocess.run(
            ["python3", deep_builder],
            cwd=ROOT_DIR,
            capture_output=True, text=True
        )
        if proc.returncode != 0:
            failed.append("generate_full_localized_apps.py")
            print("  ✗ generate_full_localized_apps.py FAILED: " + " | ".join((proc.stderr or "").strip().splitlines()[-3:]))
        else:
            print("  ✓ 56 Deep Localized App Landing Pages compiled (zh-tw, ja, ko, de, fr, es, it).")

    # 3. Rewrite sitemap.xml once every page is final, so each <lastmod> is the page's
    #    real last-change date (build_i18n.py rewrites localized pages before step 2
    #    restores them, which made them look changed during its own sitemap pass).
    if not failed:
        proc = subprocess.run(
            ["python3", "-c", "import build_i18n; build_i18n.build_sitemap_xml()"],
            cwd=os.path.join(ROOT_DIR, "scripts"),
            capture_output=True, text=True
        )
        if proc.returncode != 0:
            failed.append("sitemap lastmod pass")
            print("  ✗ sitemap lastmod pass FAILED: " + " | ".join((proc.stderr or "").strip().splitlines()[-3:]))
        else:
            print("  ✓ sitemap.xml lastmod set from each page's last change.")
    return failed


def run_build(only_apps: list = None, skip_i18n: bool = False):
    target_apps = [a for a in APPS if not only_apps or a[0] in only_apps]
    print(f"Rebuilding guides & sitemaps for {len(target_apps)} app(s)...")
    failures = []
    for app_dir, title, _ in target_apps:
        builder = os.path.join(ROOT_DIR, app_dir, "scripts", "build_guide.py")
        if os.path.exists(builder):
            proc = subprocess.run(
                ["python3", builder],
                cwd=os.path.join(ROOT_DIR, app_dir),
                capture_output=True, text=True
            )
            if proc.returncode != 0:
                failures.append(app_dir)
                err = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
                print(f"✗ {title}: build FAILED (exit {proc.returncode})")
                for line in err:
                    print(f"    {line}")
                continue
            last_line = proc.stdout.strip().splitlines()[-1] if proc.stdout else "done"
            print(f"✓ {title}: {last_line}")

    if not skip_i18n and not only_apps:
        failures += run_i18n()

    if failures:
        print(f"\n✗ BUILD FAILED for: {', '.join(failures)}")
        sys.exit(1)
    print("\nAll builds complete.")


def run_indexnow():
    script = os.path.join(ROOT_DIR, "scripts", "submit_indexnow.py")
    if os.path.exists(script):
        subprocess.run(["python3", script])


def run_status():
    script = os.path.join(ROOT_DIR, "scripts", "status_all_seo.py")
    if os.path.exists(script):
        subprocess.run(["python3", script])


def run_audit():
    script = os.path.join(ROOT_DIR, "scripts", "seo_health_check.py")
    if os.path.exists(script):
        proc = subprocess.run(["python3", script], cwd=ROOT_DIR)
        if proc.returncode != 0:
            sys.exit(proc.returncode)


def main():
    parser = argparse.ArgumentParser(description="Master 8-App Programmatic SEO Pipeline for YS Liu Studio")
    parser.add_argument("--check", action="store_true", help="Human-readable GSC & Queue inspection across all 8 apps")
    parser.add_argument("--recommend", action="store_true", help="Output JSON Daily Action Plan (1 Refresh + 1 New Guide across 8 apps)")
    parser.add_argument("--prompt", action="store_true", help="Generate production-ready SEO+GEO authoring prompt for today's recommended task")
    parser.add_argument("--build", action="store_true", help="Rebuild HTML guides, multi-lingual landing pages, and sitemaps across all 8 apps")
    parser.add_argument("--skip-i18n", action="store_true", help="Skip multi-lingual (i18n) sync during --build")
    parser.add_argument("--i18n", action="store_true", help="Rebuild only multi-lingual (i18n) landing pages and master sitemap")
    parser.add_argument("--app", type=str, default="", help="Optional single app_dir filter for --build")
    parser.add_argument("--indexnow", action="store_true", help="Submit all sitemap URLs to IndexNow")
    parser.add_argument("--status", action="store_true", help="Show published and queue counts across all 8 apps")
    parser.add_argument("--audit", action="store_true", help="Run automated technical SEO health check across all HTML pages")

    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(0)

    args = parser.parse_args()

    if args.check:
        run_check()
    if args.recommend:
        run_recommend()
    if args.prompt:
        run_prompt()
    if args.i18n:
        run_i18n()
    if args.build:
        only = [args.app] if args.app else None
        run_build(only, skip_i18n=args.skip_i18n)
    if args.indexnow:
        run_indexnow()
    if args.status:
        run_status()
    if args.audit:
        run_audit()


if __name__ == "__main__":
    main()
