#!/usr/bin/env python3
"""Low-token local integrity, count-sync, GEO/SEO, and baseline-diff auditor
for 深度 AI 研究所 (thedeepailab).

Usage:
  python3 scripts/check_maps.py                    # Run full local + GEO/SEO audit
  python3 scripts/check_maps.py --save-baseline    # Save current state as baseline.json
  python3 scripts/check_maps.py --fetch-official   # Also probe live official sources (network)
  python3 scripts/check_maps.py --json             # Emit compact JSON summary only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE_BASE = "https://ambitintelligence.github.io/thedeepailab"
OG_IMG = f"{SITE_BASE}/ai-course-maps/og-cover.png"
WATCH_DIR = ROOT / "ai-course-maps" / "watch"
BASELINE_PATH = WATCH_DIR / "baseline.json"
LAST_CHECK_PATH = WATCH_DIR / "last-check.json"

MAPS = [
    ("ai-course-maps", "AI 課程地圖總覽", f"{SITE_BASE}/ai-course-maps/"),
    ("grok-university-map", "Grok University", f"{SITE_BASE}/grok-university-map/"),
    ("claude-academy-map", "Claude Academy", f"{SITE_BASE}/claude-academy-map/"),
    ("google-ai-map", "Google AI", f"{SITE_BASE}/google-ai-map/"),
    ("microsoft-ai-map", "Microsoft AI", f"{SITE_BASE}/microsoft-ai-map/"),
    ("openai-academy-map", "OpenAI Academy", f"{SITE_BASE}/openai-academy-map/"),
]
SUB_MAPS = [m[0] for m in MAPS[1:]]
BAD_TITLE_WORDS = ("cloudflare", "just a moment", "access denied", "attention required", "403", "404")
DRAFT_WORDS = ("草稿", "TODO", "FIXME")
HKT = timezone(timedelta(hours=8))


def sha256_short(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def parse_map_items(folder: str, text: str) -> list[dict]:
    """Extract course JSON array from a map HTML file."""
    if folder == "ai-course-maps":
        m = re.search(r"const\s+[A-Za-z_0-9]+\s*=\s*(\[\{\"id\":\"[^\"]+\".*?\]);", text, re.S)
        return json.loads(m.group(1)) if m else []
    if folder in ("google-ai-map", "microsoft-ai-map", "grok-university-map", "openai-academy-map"):
        m = re.search(r"const\s+COURSES\s*=\s*(\[.*?\]);", text, re.S)
        if m:
            return json.loads(m.group(1))
    # Claude Academy uses static HTML cards; count via static index <li> items
    p = text.find("完整課程文字索引（供快速瀏覽與搜尋索引）")
    if p != -1:
        sec = text[p : text.find("</details>", p)]
        items = []
        for href, title in re.findall(r'<li><a href="([^"]+)"[^>]*>(.*?)</a>', sec, re.S):
            items.append({"url": href, "title": re.sub(r"<[^>]+>", "", title).strip()})
        return items
    return []


def check_jsonld(text: str, label: str, errors: list[str]) -> list[dict]:
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
    parsed: list[dict] = []
    if not blocks:
        errors.append(f"[GEO] {label}: missing JSON-LD")
        return parsed
    for i, raw in enumerate(blocks):
        try:
            obj = json.loads(raw)
        except Exception as exc:
            errors.append(f"[GEO] {label}: invalid JSON-LD block {i}: {exc}")
            continue
        if isinstance(obj, list):
            parsed.extend(x for x in obj if isinstance(x, dict))
        elif isinstance(obj, dict):
            if "@graph" in obj and isinstance(obj["@graph"], list):
                parsed.extend(x for x in obj["@graph"] if isinstance(x, dict))
            else:
                parsed.append(obj)
    return parsed


def check_head_geo(text: str, label: str, expected_canon: str, errors: list[str], warnings: list[str], is_map: bool = False) -> None:
    lang = re.search(r'<html[^>]*lang="([^"]+)"', text)
    if not lang or lang.group(1) != "zh-Hant-HK":
        warnings.append(f"[SEO] {label}: lang={lang.group(1) if lang else None} (expected zh-Hant-HK)")

    title = re.search(r"<title>(.*?)</title>", text, re.S)
    desc = re.search(r'<meta name="description" content="([^"]*)"', text)
    canon = re.search(r'<link rel="canonical" href="([^"]*)"', text)
    if not title or not title.group(1).strip():
        errors.append(f"[SEO] {label}: missing <title>")
    else:
        t_txt = title.group(1).strip()
        if len(t_txt) > 65 and is_map:
            warnings.append(f"[SEO] {label}: title length {len(t_txt)} > 65")
        if is_map and ("堂" in t_txt or "免費" in t_txt):
            errors.append(f"[SEO] {label}: title contains forbidden word (堂/免費)")
    if not desc or not desc.group(1).strip():
        errors.append(f"[SEO] {label}: missing meta description")
    else:
        d_txt = desc.group(1).strip()
        if is_map:
            if "堂" in d_txt or "免費" in d_txt:
                errors.append(f"[SEO] {label}: description contains forbidden word (堂/免費)")
            if "深度 AI 研究所整理，非官方" not in d_txt:
                errors.append(f"[SEO] {label}: description missing '深度 AI 研究所整理，非官方'")
        if len(d_txt) < 40:
            warnings.append(f"[SEO] {label}: meta description short ({len(d_txt)} chars)")
        elif len(d_txt) > 165:
            warnings.append(f"[SEO] {label}: meta description long ({len(d_txt)} chars)")
    if expected_canon and (not canon or canon.group(1) != expected_canon):
        errors.append(f"[SEO] {label}: canonical={canon.group(1) if canon else None} != {expected_canon}")

    required_og = {
        "og:title": None,
        "og:description": None,
        "og:type": None,
        "og:url": None,
        "og:site_name": "深度 AI 研究所",
        "og:locale": "zh_HK",
        "og:image": OG_IMG,
    }
    for prop, exp in required_og.items():
        m = re.search(rf'<meta property="{re.escape(prop)}" content="([^"]*)"', text)
        if not m or not m.group(1):
            errors.append(f"[OG] {label}: missing {prop}")
        elif exp and m.group(1) != exp:
            errors.append(f"[OG] {label}: {prop}={m.group(1)} != {exp}")

    tw_card = re.search(r'<meta name="twitter:card" content="([^"]*)"', text)
    tw_img = re.search(r'<meta name="twitter:image" content="([^"]*)"', text)
    if not tw_card or tw_card.group(1) != "summary_large_image":
        warnings.append(f"[OG] {label}: twitter:card != summary_large_image")
    if not tw_img or tw_img.group(1) != OG_IMG:
        warnings.append(f"[OG] {label}: twitter:image != {OG_IMG}")

    if "noindex" in text.lower():
        errors.append(f"[SEO] {label}: contains noindex!")
    if is_map:
        for w in DRAFT_WORDS:
            if w in text:
                warnings.append(f"[CONTENT] {label}: contains '{w}'")


def check_local_assets(base_dir: Path, text: str, label: str, errors: list[str]) -> None:
    for val in re.findall(r'(?:src|href)="([^"]+)"', text):
        if val.startswith(("http", "#", "mailto:", "javascript:", "data:", "tel:")):
            continue
        if "${" in val or "{{" in val or "' +" in val or "'+esc(" in val or "' + esc(" in val:
            continue
        clean = val.split("?")[0].split("#")[0]
        if not clean:
            continue
        if not (base_dir / clean).resolve().exists():
            errors.append(f"[LINK] {label}: broken local path '{val}'")


def build_snapshot(errors: list[str], warnings: list[str]) -> dict:
    # 1. Junk/temp check
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith(".git/"):
            continue
        if p.is_file() and any(k in rel for k in ("__pycache__", ".pyc", ".tmp")):
            warnings.append(f"[HYGIENE] temp file present: {rel}")

    # 2. Course maps
    counts: dict[str, int] = {}
    map_digests: dict[str, str] = {}
    progress_hashes: dict[str, str] = {}
    for folder, name, canon in MAPS:
        fpath = ROOT / folder / "index.html"
        if not fpath.exists():
            errors.append(f"[MAP] missing {folder}/index.html")
            continue
        txt = fpath.read_text(encoding="utf-8")
        check_head_geo(txt, folder, canon, errors, warnings, is_map=True)
        check_local_assets(ROOT / folder, txt, folder, errors)

        # Icon refs inside inline JS
        for ic in set(re.findall(r"(?:\./)?icons/[a-zA-Z0-9._-]+\.(?:png|svg|ico|jpg|webp)", txt)):
            if not (ROOT / folder / ic.lstrip("./")).exists():
                errors.append(f"[ASSET] {folder}: missing icon {ic}")

        # progress.js consistency
        pjs = ROOT / folder / "progress.js"
        if not pjs.exists():
            errors.append(f"[ASSET] {folder}: missing progress.js")
        else:
            progress_hashes[folder] = sha256_short(pjs.read_bytes())

        # Home back button
        if 'href="../index.html"' not in txt:
            errors.append(f"[NAV] {folder}: missing ../index.html link")

        # JSON-LD checks
        ld_objs = check_jsonld(txt, folder, errors)
        types = {o.get("@type") for o in ld_objs}
        if "CollectionPage" not in types:
            errors.append(f"[GEO] {folder}: JSON-LD missing CollectionPage")
        if folder == "ai-course-maps":
            if "ItemList" not in types:
                errors.append("[GEO] ai-course-maps: JSON-LD missing ItemList")
            if "FAQPage" not in types:
                errors.append("[GEO] ai-course-maps: JSON-LD missing FAQPage")
            else:
                for o in ld_objs:
                    if o.get("@type") == "FAQPage":
                        for q in o.get("mainEntity", []):
                            ans = q.get("acceptedAnswer", {}).get("text", "")
                            if ans and ans not in txt:
                                errors.append(f"[GEO] ai-course-maps: FAQ JSON-LD answer not visible in HTML: {q.get('name')}")

        # Parse courses & static index
        items = parse_map_items(folder, txt)
        counts[folder] = len(items)
        digest_src = json.dumps(
            sorted((it.get("title", ""), it.get("url", "")) for it in items),
            ensure_ascii=False,
        ).encode("utf-8")
        map_digests[folder] = sha256_short(digest_src)

        marker = "完整課程文字索引（供快速瀏覽與搜尋索引）"
        if marker not in txt:
            errors.append(f"[GEO] {folder}: missing static <details> index")
        else:
            pos = txt.find(marker)
            sec = txt[pos : txt.find("</details>", pos)]
            li_count = len(re.findall(r"<li[\s>]", sec))
            if li_count != len(items):
                errors.append(f"[GEO] {folder}: static index has {li_count} <li> != {len(items)} courses")
            for a_txt in re.findall(r"<a[^>]*>(.*?)</a>", sec, re.S):
                at = a_txt.strip()
                if any(w in at.lower() for w in BAD_TITLE_WORDS):
                    errors.append(f"[GEO] {folder}: suspicious/blocked title in index: {at}")
                if re.fullmatch(r"[a-z0-9-]+", at) and "-" in at:
                    warnings.append(f"[GEO] {folder}: slug-like title in static index: {at}")

        # Title count match
        m_title = re.search(r"<title>(.*?)</title>", txt, re.S)
        if m_title and f"{len(items)} 項" not in m_title.group(1):
            errors.append(f"[SYNC] {folder}: title missing actual count '{len(items)} 項'")

    # Cross-map total & progress.js equality
    sub_sum = sum(counts.get(m, 0) for m in SUB_MAPS)
    ov_count = counts.get("ai-course-maps", 0)
    if sub_sum != ov_count:
        errors.append(f"[SYNC] Overview count ({ov_count}) != sum of 5 sub-maps ({sub_sum})")
    if len(set(progress_hashes.values())) > 1:
        errors.append(f"[ASSET] progress.js differs across maps: {progress_hashes}")

    # 3. og-cover.png check
    og_path = ROOT / "ai-course-maps" / "og-cover.png"
    og_sha = None
    if not og_path.exists():
        errors.append("[OG] missing ai-course-maps/og-cover.png")
    else:
        data = og_path.read_bytes()
        og_sha = sha256_short(data)
        if len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", data[16:24])
            if (w, h) != (1200, 630):
                warnings.append(f"[OG] og-cover.png dimensions {w}x{h} (recommended 1200x630)")
        else:
            errors.append("[OG] og-cover.png is not a valid PNG")

    # 4. Root index.html check
    idx_path = ROOT / "index.html"
    if not idx_path.exists():
        errors.append("[HUB] missing root index.html")
    else:
        itxt = idx_path.read_text(encoding="utf-8")
        check_head_geo(itxt, "index.html", f"{SITE_BASE}/", errors, warnings)
        check_local_assets(ROOT, itxt, "index.html", errors)
        ld_hub = check_jsonld(itxt, "index.html", errors)
        hub_types = {o.get("@type") for o in ld_hub}
        for req_t in ("Organization", "WebSite", "CollectionPage"):
            if req_t not in hub_types:
                errors.append(f"[GEO] index.html: JSON-LD missing {req_t}")
        if f"{ov_count} 項" not in itxt:
            errors.append(f"[SYNC] index.html missing total count '{ov_count} 項'")
        # Check Featured vs Latest no-duplicate rule
        mf = re.search(r"<!-- HOME_FEATURED_START -->(.*?)<!-- HOME_FEATURED_END -->", itxt, re.S)
        ml = re.search(r"<!-- HOME_LATEST_START -->(.*?)<!-- HOME_LATEST_END -->", itxt, re.S)
        if mf and ml:
            f_hrefs = set(re.findall(r'href="(\./posts/[^"]+)"', mf.group(1)))
            l_hrefs = set(re.findall(r'href="(\./posts/[^"]+)"', ml.group(1)))
            overlap = sorted(f_hrefs & l_hrefs)
            if overlap:
                warnings.append(f"[UX] index.html Featured & Latest overlap: {overlap}")

    # 5. Posts archive & articles
    posts_dir = ROOT / "posts"
    post_files = sorted(p for p in posts_dir.glob("*.html") if p.name != "index.html")
    pidx_path = posts_dir / "index.html"
    if pidx_path.exists():
        ptxt = pidx_path.read_text(encoding="utf-8")
        check_head_geo(ptxt, "posts/index.html", f"{SITE_BASE}/posts/", errors, warnings)
        check_local_assets(posts_dir, ptxt, "posts/index.html", errors)
        ptypes = {o.get("@type") for o in check_jsonld(ptxt, "posts/index.html", errors)}
        for req_t in ("CollectionPage", "BreadcrumbList"):
            if req_t not in ptypes:
                errors.append(f"[GEO] posts/index.html: JSON-LD missing {req_t}")
        if f"{len(post_files)} 篇" not in ptxt:
            errors.append(f"[SYNC] posts/index.html count mismatch (expected {len(post_files)} 篇)")
    else:
        errors.append("[ARCHIVE] missing posts/index.html")

    missing_post_jsonld = 0
    missing_post_meta = 0
    for pf in post_files:
        txt = pf.read_text(encoding="utf-8")
        if 'href="../index.html">首頁</a> / <a href="index.html">← 返回文章列表</a>' not in txt:
            errors.append(f"[NAV] posts/{pf.name}: missing breadcrumb")
        if '<meta name="post-tags"' not in txt or '<meta name="post-summary"' not in txt:
            missing_post_meta += 1
        lds = check_jsonld(txt, f"posts/{pf.name}", errors)
        if not {"Article", "BreadcrumbList"}.issubset({o.get("@type") for o in lds}):
            missing_post_jsonld += 1
    if missing_post_meta:
        warnings.append(f"[SYNC] {missing_post_meta} posts missing post-tags/post-summary meta")
    if missing_post_jsonld:
        errors.append(f"[GEO] {missing_post_jsonld} posts missing Article/BreadcrumbList JSON-LD")

    # 6. sitemap.xml
    sm_path = ROOT / "sitemap.xml"
    if not sm_path.exists():
        errors.append("[SEO] missing sitemap.xml")
    else:
        try:
            sm_root = ET.fromstring(sm_path.read_text(encoding="utf-8"))
            locs = [el.text.strip() for el in sm_root.iter() if el.tag.endswith("loc") and el.text]
            expected_locs = {f"{SITE_BASE}/", f"{SITE_BASE}/posts/"} | {m[2] for m in MAPS}
            missing_locs = sorted(expected_locs - set(locs))
            if missing_locs:
                errors.append(f"[SEO] sitemap.xml missing URLs: {missing_locs}")
        except Exception as exc:
            errors.append(f"[SEO] sitemap.xml invalid XML: {exc}")

    # 7. llms.txt (GEO)
    llms_path = ROOT / "llms.txt"
    if not llms_path.exists():
        warnings.append("[GEO] missing llms.txt")
    else:
        ltxt = llms_path.read_text(encoding="utf-8")
        if f"{ov_count} 項" not in ltxt:
            errors.append(f"[GEO] llms.txt stale overview count (expected {ov_count} 項)")
        if f"{len(post_files)} 篇" not in ltxt:
            warnings.append(f"[GEO] llms.txt stale post count (expected {len(post_files)} 篇)")
        for folder, _name, _canon in MAPS[1:]:
            if f"{counts.get(folder, 0)} 項" not in ltxt:
                errors.append(f"[GEO] llms.txt stale count for {folder} (expected {counts.get(folder, 0)} 項)")

    # 8. README.md sync check
    readme_path = ROOT / "README.md"
    if readme_path.exists():
        rtxt = readme_path.read_text(encoding="utf-8")
        if f"全部 {ov_count} 項" not in rtxt:
            warnings.append(f"[SYNC] README.md missing '全部 {ov_count} 項'")
        if "thedeepailab/posts/" not in rtxt:
            warnings.append("[SYNC] README.md does not link to thedeepailab/posts/")

    # 9. sync.py dry-run check on temp copy
    with tempfile.TemporaryDirectory() as td:
        dst = Path(td) / "site"
        shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        proc = subprocess.run(
            [sys.executable, str(dst / "sync.py"), "--local-only"],
            cwd=dst,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode != 0:
            errors.append(f"[SYNC] sync.py --local-only failed: {proc.stderr.strip()}")
        else:
            for check_f in ("index.html", "posts/index.html", "README.md"):
                if (ROOT / check_f).read_text(encoding="utf-8") != (dst / check_f).read_text(encoding="utf-8"):
                    warnings.append(f"[SYNC] sync.py --local-only would modify {check_f}")

    return {
        "checked_at": datetime.now(HKT).strftime("%Y-%m-%d %H:%M %z"),
        "counts": counts,
        "post_count": len(post_files),
        "map_digests": map_digests,
        "og_cover_sha": og_sha,
        "og_cover_overview_count": ov_count,
    }


def fetch_official_probe() -> dict:
    """Best-effort live check of official sources; never reports unreachable as unchanged."""
    targets = {
        "grok_university_sitemap": "https://learn.grok.com/sitemap.xml",
        "grok_bot_guides": "https://grok.com/guides/bot",
        "microsoft_ai_extras_api": "https://api.github.com/repos/microsoft/AI-For-Beginners/contents/lessons/X-Extras",
        "openai_courses": "https://academy.openai.com/pages/courses",
        "google_skills_946": "https://www.skills.google/course_templates/946",
        "grow_healthcare": "https://grow.google/healthcare",
        "grow_job_search": "https://grow.google/job-search-with-ai",
    }
    results = {}
    for key, url in targets.items():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Macintosh) thedeepailab-checker/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                results[key] = {"status": resp.status, "sha": sha256_short(body.encode("utf-8")), "bytes": len(body)}
        except urllib.error.HTTPError as exc:
            results[key] = {"status": exc.code, "error": str(exc.reason)}
        except Exception as exc:
            results[key] = {"status": None, "error": str(exc)}
    return results


def diff_baseline(snap: dict, prev: dict) -> dict:
    diffs = {}
    for k, v in snap["counts"].items():
        pv = prev.get("counts", {}).get(k)
        if pv != v:
            diffs[f"count:{k}"] = {"prev": pv, "curr": v}
    for k, v in snap["map_digests"].items():
        pv = prev.get("map_digests", {}).get(k)
        if pv != v:
            diffs[f"digest:{k}"] = {"prev": pv, "curr": v}
    if prev.get("post_count") != snap["post_count"]:
        diffs["post_count"] = {"prev": prev.get("post_count"), "curr": snap["post_count"]}
    if prev.get("og_cover_overview_count") and prev["og_cover_overview_count"] != snap["og_cover_overview_count"]:
        diffs["og_cover_stale_count"] = {
            "prev": prev["og_cover_overview_count"],
            "curr": snap["og_cover_overview_count"],
        }
    return diffs


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit 深度 AI 研究所 site, counts, and GEO/SEO.")
    parser.add_argument("--save-baseline", action="store_true", help="Write current snapshot to baseline.json")
    parser.add_argument("--fetch-official", action="store_true", help="Probe official upstream pages/APIs")
    parser.add_argument("--json", action="store_true", help="Output compact JSON only")
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    snap = build_snapshot(errors, warnings)

    diffs = {}
    if BASELINE_PATH.exists():
        prev = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        diffs = diff_baseline(snap, prev)

    official = fetch_official_probe() if args.fetch_official else None

    WATCH_DIR.mkdir(parents=True, exist_ok=True)
    report = {
        "checked_at": snap["checked_at"],
        "counts": snap["counts"],
        "post_count": snap["post_count"],
        "errors": errors,
        "warnings": warnings,
        "diffs_vs_baseline": diffs,
    }
    if official is not None:
        report["official_probe"] = official
    LAST_CHECK_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.save_baseline:
        BASELINE_PATH.write_text(json.dumps(snap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print(f"=== 深度 AI 研究所 Audit ({snap['checked_at']}) ===")
        print("Counts:", snap["counts"], f"| Posts: {snap['post_count']}")
        print(f"Errors: {len(errors)} | Warnings: {len(warnings)} | Baseline diffs: {len(diffs)}")
        for e in errors:
            print("  ERROR:", e)
        for w in warnings:
            print("  WARN: ", w)
        for k, v in diffs.items():
            print(f"  DIFF:  {k} -> {v}")
        if official is not None:
            print("Official probe:")
            for k, v in official.items():
                print(f"  {k}: {v}")
        if args.save_baseline:
            print(f"Saved baseline -> {BASELINE_PATH.relative_to(ROOT)}")

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
