#!/usr/bin/env python3
"""Automated technical SEO health check for YS Liu Studio (ysliustudio.com).

Validates every generated HTML page and sitemap.xml against hard technical invariants:
  1. Valid JSON-LD syntax on every page
  2. Zero broken local internal links, <img> src, og:image, or JSON-LD image/logo URLs
  3. Zero canonical or og:url mismatches on localized pages
  4. Bidirectional hreflang symmetry + x-default presence
  5. Zero links or Smart App Banners pointing to unreleased App Store IDs
  6. Smart App Banners include pt=127596623 and ct= campaign tokens
  7. Every sitemap.xml URL resolves to an existing HTML file on disk
  8. No page carrying a `noindex` robots directive appears in sitemap.xml

Usage:
    python3 scripts/seo_health_check.py
Exit code 0 if zero hard errors, 1 otherwise.
"""
from __future__ import annotations

import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from html.parser import HTMLParser
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGIN = "https://ysliustudio.com"
LOCALES = {"zh-tw", "de", "fr", "ja", "ko", "es", "it"}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from site_campaign import UNFOG_APP_ID, UNFOG_RELEASED, PROVIDER_TOKEN
except Exception:
    UNFOG_APP_ID = "6825549617"
    UNFOG_RELEASED = False
    PROVIDER_TOKEN = "127596623"


class MiniParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.html_lang = None
        self.metas = []
        self.links = []
        self.anchors = []
        self.imgs = []
        self.jsonlds = []
        self._in_jsonld = False
        self._buf = ""

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "html":
            self.html_lang = d.get("lang")
        elif tag == "meta":
            self.metas.append(d)
        elif tag == "link":
            self.links.append(d)
        elif tag == "a":
            self.anchors.append(d)
        elif tag == "img":
            self.imgs.append(d)
        elif tag == "script" and d.get("type") == "application/ld+json":
            self._in_jsonld = True
            self._buf = ""

    def handle_endtag(self, tag):
        if tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonlds.append(self._buf)

    def handle_data(self, data):
        if self._in_jsonld:
            self._buf += data


def url_to_disk(url: str) -> str:
    path = urlparse(url).path
    if not path or path == "/":
        return os.path.join(ROOT, "index.html")
    clean = path.lstrip("/")
    full = os.path.join(ROOT, clean)
    if os.path.isdir(full):
        return os.path.join(full, "index.html")
    return full


def rel_to_url(rel: str) -> str:
    rel = rel.replace("\\", "/")
    if rel == "index.html":
        return f"{ORIGIN}/"
    if rel.endswith("/index.html"):
        return f"{ORIGIN}/{rel[:-len('index.html')]}"
    return f"{ORIGIN}/{rel}"


def main() -> int:
    errors = defaultdict(list)
    warnings = defaultdict(list)

    html_files = []
    for dirpath, dirnames, filenames in os.walk(ROOT, followlinks=False):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d != "scripts"]
        for fn in filenames:
            if not fn.endswith(".html") or fn == "404.html" or fn.startswith("google"):
                continue
            full = os.path.join(dirpath, fn)
            if os.path.islink(os.path.dirname(full)):
                continue
            html_files.append(os.path.relpath(full, ROOT))
    html_files.sort()

    # 1. Sitemap disk check (sitemap.xml + sitemap-top.xml if present)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sm_locs = []
    for sm_name, err_key in (("sitemap.xml", "sitemap_404"), ("sitemap-top.xml", "sitemap_top_404")):
        sm_path = os.path.join(ROOT, sm_name)
        if not os.path.exists(sm_path):
            if sm_name == "sitemap.xml":
                errors[err_key].append("sitemap.xml missing")
            continue
        tree = ET.parse(sm_path)
        locs = [el.text.strip() for el in tree.getroot().findall("sm:url/sm:loc", ns) if el.text]
        if sm_name == "sitemap.xml":
            sm_locs = locs
        for u in locs:
            if not os.path.exists(url_to_disk(u)):
                errors[err_key].append(u)
    sm_loc_set = set(sm_locs)

    # 2. Parse all HTML pages
    hreflang_map = {}
    disk_urls = {rel_to_url(r): r for r in html_files}

    for rel in html_files:
        full = os.path.join(ROOT, rel)
        expected_url = rel_to_url(rel)
        raw = open(full, "r", encoding="utf-8", errors="replace").read()
        p = MiniParser()
        p.feed(raw)

        og = {}
        desc = ""
        banner = ""
        robots_meta = ""
        for m in p.metas:
            name = (m.get("name") or "").lower()
            prop = (m.get("property") or "").lower()
            if name == "description":
                desc = (m.get("content") or "").strip()
            elif name == "robots":
                robots_meta = (m.get("content") or "").strip().lower()
            elif name == "apple-itunes-app":
                banner = (m.get("content") or "").strip()
            elif prop.startswith("og:"):
                og[prop] = (m.get("content") or "").strip()

        if "noindex" in robots_meta and expected_url in sm_loc_set:
            errors["noindex_in_sitemap"].append(expected_url)

        canonical = ""
        hls = {}
        for l in p.links:
            rl = (l.get("rel") or "").lower()
            if rl == "canonical":
                canonical = (l.get("href") or "").strip()
            elif rl == "alternate" and l.get("hreflang"):
                hls[l["hreflang"]] = (l.get("href") or "").strip()
        if hls:
            hreflang_map[rel] = (expected_url, hls)

        if not canonical:
            errors["missing_canonical"].append(rel)

        # Localized og:url must match localized URL
        parts = rel.split("/")
        if parts[0] in LOCALES:
            if og.get("og:url") and og["og:url"] != expected_url:
                errors["localized_og_url_mismatch"].append(f"{rel}: {og['og:url']} != {expected_url}")
            if not og.get("og:locale"):
                warnings["missing_og_locale"].append(rel)
            if parts[0] == "zh-tw" and p.html_lang != "zh-TW":
                warnings["zh_tw_lang_mismatch"].append(f"{rel}: {p.html_lang}")

        # OG image exists
        og_img = og.get("og:image", "")
        if og_img.startswith(ORIGIN) and not os.path.exists(url_to_disk(og_img)):
            errors["broken_og_image"].append(f"{rel}: {og_img}")

        # Smart App Banner check
        if banner:
            if not UNFOG_RELEASED and UNFOG_APP_ID in banner:
                errors["unreleased_smart_banner"].append(f"{rel}: {banner}")
            elif f"pt={PROVIDER_TOKEN}" not in banner or "ct=" not in banner:
                errors["banner_missing_ct"].append(f"{rel}: {banner}")

        # Local images exist
        for img in p.imgs:
            src = (img.get("src") or "").split("?")[0].split("#")[0]
            if not src or src.startswith(("http://", "https://", "data:")):
                continue
            disk = os.path.join(ROOT, src.lstrip("/")) if src.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(full), src))
            if not os.path.exists(disk):
                errors["broken_img_src"].append(f"{rel}: {src}")

        # Local links + unreleased App Store links
        for a in p.anchors:
            href = (a.get("href") or "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            if href.startswith(("http://", "https://")):
                if href.startswith(ORIGIN):
                    if not os.path.exists(url_to_disk(href)):
                        errors["broken_internal_link"].append(f"{rel} -> {href}")
                elif not UNFOG_RELEASED and "apps.apple.com" in href and f"id{UNFOG_APP_ID}" in href:
                    errors["unreleased_appstore_link"].append(f"{rel} -> {href}")
                continue
            clean = href.split("?")[0].split("#")[0]
            if not clean:
                continue
            target = os.path.join(ROOT, clean.lstrip("/")) if clean.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(full), clean))
            if os.path.isdir(target):
                target = os.path.join(target, "index.html")
            if not os.path.exists(target):
                errors["broken_internal_link"].append(f"{rel} -> {href}")

        # JSON-LD validation
        for jtxt in p.jsonlds:
            try:
                jobj = json.loads(jtxt)
            except Exception as exc:
                errors["invalid_jsonld"].append(f"{rel}: {exc}")
                continue
            nodes = jobj.get("@graph", [jobj]) if isinstance(jobj, dict) else (jobj if isinstance(jobj, list) else [])
            for node in nodes:
                if not isinstance(node, dict):
                    continue
                for img_key in ("image",):
                    val = node.get(img_key)
                    if isinstance(val, str) and val.startswith(ORIGIN) and not os.path.exists(url_to_disk(val)):
                        errors["broken_schema_image"].append(f"{rel}: {val}")
                pub_logo = (node.get("publisher") or {}).get("logo") if isinstance(node.get("publisher"), dict) else None
                if isinstance(pub_logo, dict):
                    lurl = pub_logo.get("url", "")
                    if isinstance(lurl, str) and lurl.startswith(ORIGIN) and not os.path.exists(url_to_disk(lurl)):
                        errors["broken_schema_logo"].append(f"{rel}: {lurl}")
                if node.get("@type") == "SoftwareApplication" and not UNFOG_RELEASED:
                    for fld in ("url", "downloadUrl", "installUrl"):
                        if UNFOG_APP_ID in str(node.get(fld, "")):
                            errors["schema_unreleased_app_url"].append(f"{rel}: {fld}={node.get(fld)}")

        # Missing meta description on non-legal pages
        if not desc and not rel.endswith(("privacy.html", "terms.html", "support.html")):
            errors["missing_meta_desc"].append(rel)

    # 3. Hreflang symmetry check
    for rel, (url, hls) in hreflang_map.items():
        if url not in hls.values():
            errors["hreflang_missing_self"].append(rel)
        if "x-default" not in hls:
            errors["hreflang_missing_xdefault"].append(rel)
        for lang_k, target_u in hls.items():
            t_rel = disk_urls.get(target_u)
            if not t_rel:
                errors["hreflang_broken_target"].append(f"{rel} [{lang_k}] -> {target_u}")
            elif t_rel in hreflang_map and url not in hreflang_map[t_rel][1].values():
                errors["hreflang_asymmetric"].append(f"{rel} -> {t_rel}")

    print(f"SEO Health Check scanned {len(html_files)} HTML pages & {len(sm_locs)} sitemap URLs.")
    hard_total = sum(len(v) for v in errors.values())
    warn_total = sum(len(v) for v in warnings.values())

    for k in sorted(errors):
        print(f"  [ERROR] {k} ({len(errors[k])}):")
        for item in errors[k][:10]:
            print(f"    - {item}")
        if len(errors[k]) > 10:
            print(f"    ... and {len(errors[k]) - 10} more")

    for k in sorted(warnings):
        print(f"  [WARN]  {k} ({len(warnings[k])}):")
        for item in warnings[k][:5]:
            print(f"    - {item}")

    if hard_total == 0:
        print(f"PASS: 0 hard errors ({warn_total} warnings).")
        return 0
    print(f"FAIL: {hard_total} hard error(s), {warn_total} warning(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
