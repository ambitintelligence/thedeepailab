import argparse
from email.utils import parsedate_to_datetime
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

try:
    import requests
except ImportError:
    requests = None

# Construct URLs safely
api_host = "api." + "rss2json" + ".com"
RSS2JSON_API = f"https://{api_host}/v1/api.json"

substack_host = "thedeepailab." + "substack" + ".com"
SUBSTACK_FEED = f"https://{substack_host}/feed"
SUBSTACK_SITEMAP = f"https://{substack_host}/sitemap.xml"
SUBSTACK_POST_API = f"https://{substack_host}/api/v1/posts"

SITE_BASE_URL = "https://ambitintelligence.github.io/thedeepailab"
OG_IMAGE_URL = f"{SITE_BASE_URL}/ai-course-maps/og-cover.png"
POSTS_DIR = "posts"
STATE_FILE = "sync_state.json"
CONTENT_ENCODED_TAG = "{http://purl.org/rss/1.0/modules/content/}encoded"
FONT_STACK = (
    '-apple-system,BlinkMacSystemFont,"PingFang HK","PingFang TC",'
    '"Noto Sans TC","Noto Sans CJK TC","Microsoft JhengHei",sans-serif'
)
CORE_TAGS = ["AI 代理", "AI 工作流", "AI 工具懶人包", "Grok", "AI 指令及提示詞"]
# Curated evergreen picks (from README) kept distinct from the newest 10 posts
FEATURED_SLUGS = [
    "gemini-skills-gemini-gems",
    "claude-seo-plugin",
    "claude-for-small-business-plugin-skill",
]
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, application/json, text/html;q=0.9, */*;q=0.8",
    "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
}

BRANDBAR_CSS = """
    .brandbar{background:var(--accent);color:#fff;position:sticky;top:0;z-index:30}
    .brandbar .bin{max-width:1180px;margin:0 auto;padding:7px 20px;display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:13px;font-weight:700;letter-spacing:.04em;flex-wrap:nowrap}
    .brandbar a{color:#fff;text-decoration:none}
    .brandbar a:hover{text-decoration:underline}
    .brandbar .brandname{font-weight:700;white-space:nowrap;flex:none}
    .brandbar .topright{display:flex;align-items:center;gap:8px;margin-left:auto;flex:none;flex-wrap:nowrap}
    .brandbar .subbtn{display:inline-flex;align-items:center;justify-content:center;flex:none;white-space:nowrap;background:#FFF8F2;color:#B23F05;border:1px solid #FFF8F2;border-radius:999px;padding:4px 14px;font-size:13px;font-weight:700;letter-spacing:.02em;line-height:1.4;text-decoration:none}
    .brandbar .subbtn:hover{background:#F6E4CC;border-color:#F6E4CC;text-decoration:none}
    .brandbar .subbtn:focus-visible{outline:2px solid #fff;outline-offset:2px}
    .social{display:flex;align-items:center;gap:4px;flex-wrap:nowrap}
    .social a{display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;border-radius:999px;flex:none;color:#fff}
    .social a svg{width:18px;height:18px;display:block;fill:currentColor}
    .social a:hover{background:rgba(255,255,255,.2);text-decoration:none}
    @media (max-width:600px){
      .brandbar .bin{padding:6px 10px;gap:6px}
      .brandbar .brandname{font-size:12px}
      .brandbar .topright{gap:4px}
      .brandbar .subbtn{padding:3px 10px;font-size:12px}
      .social{gap:2px}
      .social a{width:28px;height:28px}
      .social a svg{width:16px;height:16px}
    }
    @media (max-width:359px){
      .brandbar{overflow-x:auto;overflow-y:hidden;-webkit-overflow-scrolling:touch}
      .brandbar .bin{width:max-content;min-width:360px}
    }
"""

POSTS_BRANDBAR_HTML = '<div class="brandbar"><div class="bin"><a class="brandname" href="../index.html">深度 AI 研究所</a><div class="topright"><nav class="social social-top" aria-label="深度 AI 研究所社交媒體"><a href="https://t.me/thedeepailab" target="_blank" rel="noopener" aria-label="Telegram @thedeepailab" title="Telegram @thedeepailab"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M9.78 18.65l.28-4.23 7.68-6.92c.34-.31-.07-.46-.52-.19L7.74 13.3 3.64 12c-.88-.25-.89-.86.2-1.3l15.97-6.16c.73-.33 1.43.18 1.15 1.3l-2.72 12.81c-.19.91-.74 1.13-1.5.71L12.6 16.3l-1.99 1.93c-.23.23-.42.42-.83.42z"/></svg></a><a href="https://x.com/thedeepailab" target="_blank" rel="noopener" aria-label="X @thedeepailab" title="X @thedeepailab"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-4.714-6.231-5.401 6.231H2.744l7.727-8.835L1.254 2.25H8.08l4.253 5.622L18.244 2.25zm-1.161 17.52h1.833L7.084 4.126H5.117L17.083 19.77z"/></svg></a><a href="https://www.threads.com/@deepai.lab" target="_blank" rel="noopener" aria-label="Threads @deepai.lab" title="Threads @deepai.lab"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M16.3 11.3c-.1-.05-.2-.1-.3-.14-.18-3.2-1.93-5.03-4.87-5.05h-.04c-1.76 0-3.22.75-4.12 2.12l1.64 1.12c.67-1.02 1.72-1.24 2.48-1.24h.03c.98 0 1.72.28 2.2.85.35.41.58.98.69 1.7-.86-.15-1.79-.19-2.78-.14-2.79.16-4.58 1.79-4.46 4.05.06 1.15.63 2.14 1.61 2.78.83.55 1.9.81 3.01.75 1.47-.08 2.62-.64 3.42-1.67.61-.78.99-1.79 1.16-3.06.7.42 1.22.98 1.51 1.65.49 1.14.52 3.01-1.01 4.54-1.34 1.34-2.95 1.92-5.39 1.94-2.7-.02-4.75-.89-6.08-2.58C3.91 16.9 3.25 14.55 3.23 12c.02-2.55.68-4.9 1.96-6.64C6.52 3.67 8.57 2.8 11.27 2.78c2.73.02 4.82.9 6.17 2.6.66.84 1.16 1.89 1.49 3.12l1.93-.52c-.4-1.5-1.03-2.79-1.88-3.86C17.2 1.84 14.62.8 11.28.78h-.03C7.91.8 5.28 1.85 3.55 3.89 2.02 5.7 1.22 8.2 1.19 12v.01c.03 3.8.83 6.3 2.36 8.11 1.73 2.04 4.36 3.09 7.7 3.11h.03c2.96-.02 5.04-.8 6.78-2.54 2.28-2.28 2.21-5.13 1.45-6.89-.55-1.27-1.59-2.3-3.01-2.99zm-5.06 4.86c-1.23.07-2.51-.48-2.57-1.67-.05-.88.63-1.87 2.67-1.99.23-.01.46-.02.68-.02.73 0 1.41.07 2.03.21-.23 2.9-1.59 3.4-2.81 3.47z"/></svg></a><a href="https://www.instagram.com/deepai.lab/" target="_blank" rel="noopener" aria-label="Instagram @deepai.lab" title="Instagram @deepai.lab"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 2.16c3.2 0 3.58.01 4.85.07 3.25.15 4.77 1.69 4.92 4.92.06 1.27.07 1.65.07 4.85s-.01 3.58-.07 4.85c-.15 3.23-1.67 4.77-4.92 4.92-1.27.06-1.65.07-4.85.07s-3.58-.01-4.85-.07c-3.26-.15-4.77-1.7-4.92-4.92-.06-1.27-.07-1.65-.07-4.85s.01-3.58.07-4.85C2.38 3.92 3.9 2.38 7.15 2.23 8.42 2.17 8.8 2.16 12 2.16zm0-2.16C8.74 0 8.33.01 7.05.07 2.7.27.27 2.69.07 7.05.01 8.33 0 8.74 0 12s.01 3.67.07 4.95c.2 4.36 2.62 6.78 6.98 6.98 1.28.06 1.69.07 4.95.07s3.67-.01 4.95-.07c4.35-.2 6.78-2.62 6.98-6.98.06-1.28.07-1.69.07-4.95s-.01-3.67-.07-4.95C23.73 2.7 21.31.27 16.95.07 15.67.01 15.26 0 12 0zm0 5.84a6.16 6.16 0 1 0 0 12.32 6.16 6.16 0 0 0 0-12.32zM12 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm6.41-11.85a1.44 1.44 0 1 0 0 2.88 1.44 1.44 0 0 0 0-2.88z"/></svg></a><a href="https://www.facebook.com/deepai.lab/" target="_blank" rel="noopener" aria-label="Facebook @deepai.lab" title="Facebook @deepai.lab"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M24 12.07C24 5.41 18.63 0 12 0S0 5.41 0 12.07C0 18.1 4.39 23.09 10.13 24v-8.44H7.08v-3.49h3.04V9.41c0-3.02 1.79-4.7 4.53-4.7 1.31 0 2.68.24 2.68.24v2.96h-1.51c-1.49 0-1.95.93-1.95 1.88v2.26h3.32l-.53 3.49h-2.79V24C19.61 23.09 24 18.1 24 12.07z"/></svg></a><a href="https://github.com/ambitintelligence/thedeepailab" target="_blank" rel="noopener" aria-label="GitHub 倉庫" title="GitHub 倉庫"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 .3a12 12 0 0 0-3.79 23.4c.6.11.82-.26.82-.58v-2.02c-3.34.73-4.04-1.61-4.04-1.61-.55-1.39-1.33-1.76-1.33-1.76-1.09-.74.08-.73.08-.73 1.2.09 1.84 1.24 1.84 1.24 1.07 1.83 2.81 1.3 3.5 1 .11-.78.42-1.3.76-1.6-2.66-.3-5.47-1.33-5.47-5.93 0-1.31.47-2.38 1.24-3.22-.13-.3-.54-1.52.11-3.18 0 0 1.01-.32 3.3 1.23a11.5 11.5 0 0 1 6 0c2.29-1.55 3.3-1.23 3.3-1.23.66 1.66.25 2.88.12 3.18.77.84 1.23 1.91 1.23 3.22 0 4.61-2.81 5.62-5.48 5.92.43.37.81 1.1.81 2.22v3.29c0 .32.21.7.82.58A12 12 0 0 0 12 .3z"/></svg></a></nav><a class="subbtn" href="https://thedeepailab.substack.com/" target="_blank" rel="noopener">訂閱電子報</a></div></div></div>'


class HttpStatusError(RuntimeError):
    """Unified HTTP error across requests and urllib."""

    def __init__(self, status_code, url, message=""):
        super().__init__(f"HTTP {status_code} for {url}: {message}")
        self.status_code = status_code


def fetch_text(url, params=None, timeout=30):
    """Fetch URL content as UTF-8 text using requests if available, else urllib."""
    if params:
        query = urllib.parse.urlencode(params)
        url = f"{url}?{query}"

    if requests is not None:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=timeout)
        if resp.status_code >= 400:
            raise HttpStatusError(resp.status_code, url, resp.reason)
        resp.encoding = resp.encoding or "utf-8"
        return resp.text

    req = urllib.request.Request(url, headers=REQUEST_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise HttpStatusError(exc.code, url, str(exc.reason)) from exc


def sanitize_slug(url_or_slug):
    """Extract raw slug from a Substack URL or slug string and return (raw, safe)."""
    raw_slug = url_or_slug.strip().rstrip("/").split("/")[-1]
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "", raw_slug) or "post"
    return raw_slug, safe_slug


def parse_rss_date(pub_date_raw):
    """Convert an RFC 2822 RSS pubDate string into YYYY-MM-DD."""
    if not pub_date_raw:
        return "0000-00-00"
    try:
        return parsedate_to_datetime(pub_date_raw).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return pub_date_raw[:10]


def load_sync_state(state_path=STATE_FILE):
    """Load saved slug -> lastmod mapping from disk."""
    if not os.path.exists(state_path):
        return {}
    try:
        with open(state_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_sync_state(state, state_path=STATE_FILE):
    """Persist sorted slug -> lastmod mapping if changed."""
    serialized = json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if os.path.exists(state_path):
        with open(state_path, "r", encoding="utf-8") as f:
            if f.read() == serialized:
                return
    with open(state_path, "w", encoding="utf-8") as f:
        f.write(serialized)


def read_saved_pub_date(filepath):
    """Read YYYY-MM-DD publish date from an existing archived post HTML file."""
    if not os.path.exists(filepath):
        return "0000-00-00"
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()
    match = re.search(r'<p(?: class="meta")?><small>(\d{4}-\d{2}-\d{2})', content)
    return match.group(1) if match else "0000-00-00"


def read_saved_post_meta(filepath):
    """Extract existing tags and summary from an archived post HTML file."""
    if not os.path.exists(filepath):
        return [], ""
    with open(filepath, "r", encoding="utf-8") as f:
        prev = f.read()
    tags = []
    summary = ""
    m_tags = re.search(r'<meta name="post-tags" content="(.*?)">', prev)
    if m_tags:
        tags = [t.strip() for t in html.unescape(m_tags.group(1)).split(",") if t.strip()]
    m_sum = re.search(r'<meta name="post-summary" content="(.*?)">', prev)
    if m_sum:
        summary = html.unescape(m_sum.group(1)).strip()
    return tags, summary


def merge_saved_meta(filepath, tags, summary):
    """Preserve previously saved tags/summary when an API call returns empty."""
    if (not tags or not summary) and os.path.exists(filepath):
        old_tags, old_summary = read_saved_post_meta(filepath)
        if not tags:
            tags = old_tags
        if not summary:
            summary = old_summary
    return tags or [], summary or ""


def extract_tags_from_api(data):
    tags = []
    for t in data.get("postTags") or data.get("tags") or []:
        name = (t.get("name") or t.get("slug")) if isinstance(t, dict) else str(t)
        if name:
            tags.append(name)
    return tags


def extract_summary_from_api(data):
    return (data.get("description") or data.get("subtitle") or "").strip()


def fetch_post_detail_by_slug(raw_slug, fallback_url=None):
    """Fetch full post metadata, body, tags, and summary in ONE API request."""
    fallback = fallback_url or f"https://{substack_host}/p/{raw_slug}"
    raw_json = fetch_text(f"{SUBSTACK_POST_API}/{raw_slug}", timeout=30)
    data = json.loads(raw_json)
    title = (data.get("title") or "Untitled").strip()
    link = (data.get("canonical_url") or fallback).strip()
    pub_date = (data.get("post_date") or "")[:10] or "0000-00-00"
    html_body = data.get("body_html")
    if not html_body:
        preview = data.get("truncated_body_text") or data.get("description") or ""
        html_body = f"<p>{html.escape(preview)}</p>" if preview else "<p>No content available.</p>"
    tags = extract_tags_from_api(data)
    summary = extract_summary_from_api(data)
    return title, link, pub_date, html_body, tags, summary


def fetch_post_meta(raw_slug):
    """Best-effort single API request to fetch (tags, summary) for an RSS post."""
    try:
        raw_json = fetch_text(f"{SUBSTACK_POST_API}/{raw_slug}", timeout=20)
        data = json.loads(raw_json)
        return extract_tags_from_api(data), extract_summary_from_api(data)
    except Exception:
        return [], ""


def build_post_jsonld(title, link, pub_date, summary, fname, tags):
    archive_url = f"{SITE_BASE_URL}/posts/{fname}"
    article = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title,
        "datePublished": pub_date,
        "description": summary or title,
        "keywords": ", ".join(tags) if tags else "",
        "inLanguage": "zh-Hant-HK",
        "mainEntityOfPage": link,
        "url": archive_url,
        "image": OG_IMAGE_URL,
        "author": {"@type": "Organization", "name": "深度 AI 研究所", "url": f"{SITE_BASE_URL}/"},
        "publisher": {"@type": "Organization", "name": "深度 AI 研究所", "url": f"{SITE_BASE_URL}/"},
    }
    crumbs = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "深度 AI 研究所", "item": f"{SITE_BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "文章目錄", "item": f"{SITE_BASE_URL}/posts/"},
            {"@type": "ListItem", "position": 3, "name": title, "item": archive_url},
        ],
    }
    return json.dumps([article, crumbs], ensure_ascii=False).replace("</", "<\/")


def write_post_html(filepath, title, link, pub_date, html_body, tags=None, summary=""):
    """Write a single archived post HTML file with breadcrumb, tags, and GEO/SEO metadata."""
    safe_title = html.escape(title)
    safe_link = html.escape(link, quote=True)
    tags = tags or []
    tags_csv = html.escape(",".join(tags), quote=True)
    tags_json = html.escape(json.dumps(tags, ensure_ascii=False), quote=True)
    summary_text = summary or title
    summary_meta = html.escape(summary or "", quote=True)
    desc_meta = html.escape(summary_text, quote=True)
    fname = os.path.basename(filepath)
    tags_pills = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in tags)
    jsonld = build_post_jsonld(title, link, pub_date, summary_text, fname, tags)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html>
<html lang="zh-Hant-HK">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_title}｜深度 AI 研究所</title>
  <link rel="icon" href="../ai-course-maps/favicon.png" type="image/png">
  <link rel="canonical" href="{safe_link}">
  <meta name="description" content="{desc_meta}">
  <meta property="og:title" content="{safe_title}">
  <meta property="og:description" content="{desc_meta}">
  <meta property="og:type" content="article">
  <meta property="og:url" content="{SITE_BASE_URL}/posts/{html.escape(fname, quote=True)}">
  <meta property="og:site_name" content="深度 AI 研究所">
  <meta property="og:locale" content="zh_HK">
  <meta property="og:image" content="{OG_IMAGE_URL}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{OG_IMAGE_URL}">
  <meta name="post-tags" content="{tags_csv}">
  <meta name="post-tags-json" content="{tags_json}">
  <meta name="post-summary" content="{summary_meta}">
  <script type="application/ld+json">{jsonld}</script>
  <style>
    :root {{ --bg:#FCEDD8; --panel:#FFF8F2; --ink:#222120; --muted:#5B5752; --accent:#D1500A; --accent-deep:#B23F05; --rule:#DDD6D1; }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: {FONT_STACK}; max-width: 760px; margin: 0 auto; padding: 28px 20px 48px; line-height: 1.75; color: var(--ink); background: var(--bg); }}
    .wrap {{ background: var(--panel); border: 1px solid var(--rule); border-radius: 16px; padding: 24px 24px 30px; }}
    img {{ max-width: 100%; height: auto; border-radius: 8px; }}
    a {{ color: var(--accent-deep); }}
    .crumbs {{ font-size: 13px; color: var(--muted); margin-bottom: 16px; }}
    .crumbs a {{ color: var(--accent); text-decoration: none; }}
    .crumbs a:hover {{ text-decoration: underline; }}
    h1 {{ font-size: 1.55rem; line-height: 1.35; margin: 0 0 8px; }}
    .meta {{ color: var(--muted); font-size: 14px; margin: 0; }}
    .tags {{ margin: 12px 0 0; display: flex; flex-wrap: wrap; gap: 6px; }}
    .tag {{ font-size: 12px; background: #F6E4CC; color: var(--ink); border-radius: 999px; padding: 2px 10px; }}
    hr {{ border: 0; border-top: 1px solid var(--rule); margin: 18px 0; }}
  </style>
</head>
<body>
  <div class="wrap">
  <nav class="crumbs" aria-label="麵包屑"><a href="../index.html">首頁</a> / <a href="index.html">← 返回文章列表</a></nav>
  <h1>{safe_title}</h1>
  <p class="meta"><small>{pub_date} · <a href="{safe_link}" target="_blank" rel="noopener">Substack 原文</a></small></p>
  <div class="tags">{tags_pills}</div>
  <hr>
  {html_body}
  </div>
</body>
</html>""")


def fetch_feed_posts_direct():
    """Fetch recent posts directly from Substack's native RSS feed (up to 20 items)."""
    xml_text = fetch_text(SUBSTACK_FEED, timeout=30)
    root = ET.fromstring(xml_text)
    channel = root.find("channel")
    if channel is None:
        return []

    posts = []
    for item in channel.findall("item"):
        title = html.unescape((item.findtext("title") or "Untitled").strip())
        link = (item.findtext("link") or "").strip()
        if not link:
            continue
        pub_date = parse_rss_date((item.findtext("pubDate") or "").strip())
        html_body = (
            item.findtext(CONTENT_ENCODED_TAG)
            or item.findtext("description")
            or "<p>No content available.</p>"
        )
        raw_slug, safe_slug = sanitize_slug(link)
        posts.append({
            "raw_slug": raw_slug,
            "safe_slug": safe_slug,
            "title": title,
            "link": link,
            "pub_date": pub_date,
            "html_body": html_body,
        })
    return posts


def fetch_feed_posts_rss2json():
    """Fallback: fetch latest 10 posts via rss2json when Substack blocks runner IPs."""
    raw_json = fetch_text(RSS2JSON_API, params={"rss_url": SUBSTACK_FEED}, timeout=30)
    data = json.loads(raw_json)
    if data.get("status") != "ok":
        raise RuntimeError(f"Failed to fetch feed via rss2json: {data}")

    posts = []
    for item in data.get("items", []):
        title = html.unescape((item.get("title") or "Untitled").strip())
        link = (item.get("link") or "").strip()
        if not link:
            continue
        pub_date = (item.get("pubDate") or "")[:10] or "0000-00-00"
        html_body = item.get("content") or item.get("description") or "<p>No content available.</p>"
        raw_slug, safe_slug = sanitize_slug(link)
        posts.append({
            "raw_slug": raw_slug,
            "safe_slug": safe_slug,
            "title": title,
            "link": link,
            "pub_date": pub_date,
            "html_body": html_body,
        })
    return posts


def fetch_feed_posts():
    """Try direct Substack feed first; fall back to rss2json on 403/429."""
    try:
        return fetch_feed_posts_direct(), False
    except HttpStatusError as exc:
        if exc.status_code in (403, 429):
            print(f"Direct feed blocked ({exc.status_code}); falling back to rss2json.")
            return fetch_feed_posts_rss2json(), True
        raise


def fetch_sitemap_entries():
    """Fetch all post (url, lastmod) pairs listed in Substack's sitemap.xml."""
    xml_text = fetch_text(SUBSTACK_SITEMAP, timeout=30)
    root = ET.fromstring(xml_text)
    entries = []
    for url_el in root.iter():
        if not url_el.tag.endswith("url"):
            continue
        loc = None
        lastmod = ""
        for child in url_el:
            if child.tag.endswith("loc") and child.text:
                loc = child.text.strip()
            elif child.tag.endswith("lastmod") and child.text:
                lastmod = child.text.strip()
        if loc and "/p/" in loc:
            entries.append((loc, lastmod))
    return entries


def refresh_specific_posts(targets):
    """Force re-fetch and overwrite specific posts by slug or Substack URL."""
    os.makedirs(POSTS_DIR, exist_ok=True)
    state = load_sync_state()

    sitemap_lastmod = {}
    try:
        for url, lastmod in fetch_sitemap_entries():
            _, s_slug = sanitize_slug(url)
            if lastmod:
                sitemap_lastmod[s_slug] = lastmod
    except HttpStatusError:
        pass

    for target in targets:
        raw_slug, safe_slug = sanitize_slug(target)
        filepath = os.path.join(POSTS_DIR, f"{safe_slug}.html")
        title, link, pub_date, html_body, tags, summary = fetch_post_detail_by_slug(raw_slug)
        tags, summary = merge_saved_meta(filepath, tags, summary)
        write_post_html(filepath, title, link, pub_date, html_body, tags=tags, summary=summary)
        if safe_slug in sitemap_lastmod:
            state[safe_slug] = sitemap_lastmod[safe_slug]
        print(f"Refreshed post: {safe_slug}")

    save_sync_state(state)


def sync_posts():
    """Sync new RSS posts and backfill/update posts whose sitemap lastmod advanced."""
    os.makedirs(POSTS_DIR, exist_ok=True)
    state = load_sync_state()

    # 1. Save new posts from RSS (also update recent top-10 when running via rss2json)
    feed_posts, used_fallback = fetch_feed_posts()
    for post in feed_posts:
        filepath = os.path.join(POSTS_DIR, f"{post['safe_slug']}.html")
        if os.path.exists(filepath) and not used_fallback:
            continue
        tags, summary = fetch_post_meta(post["raw_slug"])
        tags, summary = merge_saved_meta(filepath, tags, summary)
        write_post_html(
            filepath,
            post["title"],
            post["link"],
            post["pub_date"],
            post["html_body"],
            tags=tags,
            summary=summary,
        )

    # 2. Check sitemap.xml for missing posts or posts edited since last sync (lastmod)
    try:
        sitemap_entries = fetch_sitemap_entries()
    except HttpStatusError as exc:
        print(f"Skipping sitemap check ({exc}); existing posts in {POSTS_DIR}/ are preserved.")
        return

    for url, lastmod in sitemap_entries:
        raw_slug, safe_slug = sanitize_slug(url)
        filepath = os.path.join(POSTS_DIR, f"{safe_slug}.html")
        file_exists = os.path.exists(filepath)
        prev_lastmod = state.get(safe_slug)

        if not file_exists:
            action = "Backfilled historical post"
        elif prev_lastmod:
            if not lastmod or lastmod <= prev_lastmod:
                continue
            action = "Updated modified post"
        else:
            saved_date = read_saved_pub_date(filepath)
            if not lastmod or lastmod <= saved_date:
                if lastmod:
                    state[safe_slug] = lastmod
                continue
            action = "Updated modified post"

        try:
            title, link, pub_date, html_body, tags, summary = fetch_post_detail_by_slug(raw_slug, url)
            tags, summary = merge_saved_meta(filepath, tags, summary)
            write_post_html(filepath, title, link, pub_date, html_body, tags=tags, summary=summary)
            if lastmod:
                state[safe_slug] = lastmod
            print(f"{action}: {safe_slug} (lastmod: {lastmod or 'n/a'})")
            time.sleep(0.5)
        except Exception as exc:
            print(f"Warning: failed to sync {raw_slug}: {exc}")

    save_sync_state(state)


def upgrade_saved_posts_head(posts_dir=POSTS_DIR):
    """Ensure every archived article has the latest head, breadcrumb, and JSON-LD."""
    if not os.path.isdir(posts_dir):
        return []
    upgraded = []
    for fname in sorted(os.listdir(posts_dir)):
        if not fname.endswith(".html") or fname == "index.html":
            continue
        fpath = os.path.join(posts_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            content = f.read()
        # Extract body HTML after <hr>
        m_body = re.search(r"<hr>\s*(.*?)\s*</div>\s*</body>", content, re.DOTALL)
        if not m_body:
            continue
        title_match = re.search(r"<title>(.*?)</title>", content, re.DOTALL)
        raw_title = html.unescape(title_match.group(1).strip()) if title_match else fname.replace(".html", "")
        raw_title = re.sub(r"｜深度 AI 研究所$", "", raw_title)
        date_match = re.search(r'<p(?: class="meta")?><small>(\d{4}-\d{2}-\d{2})', content)
        pub_date = date_match.group(1) if date_match else "0000-00-00"
        url_match = re.search(r'<link rel="canonical" href="(.*?)">', content)
        link = html.unescape(url_match.group(1).strip()) if url_match else f"https://{substack_host}/"
        tags, summary = read_saved_post_meta(fpath)
        write_post_html(fpath, raw_title, link, pub_date, m_body.group(1), tags=tags, summary=summary)
        upgraded.append(fname)
    return upgraded


def scan_saved_posts():
    """Scan all saved HTML files in posts/ so older articles are never lost."""
    all_posts = []
    if not os.path.isdir(POSTS_DIR):
        return all_posts
    for fname in os.listdir(POSTS_DIR):
        if not fname.endswith(".html") or fname == "index.html":
            continue
        fpath = os.path.join(POSTS_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            content = f.read()

        title_match = re.search(r"<title>(.*?)</title>", content, re.DOTALL)
        date_match = re.search(r'<p(?: class="meta")?><small>(\d{4}-\d{2}-\d{2})', content)
        url_match = re.search(r'<link rel="canonical" href="(.*?)">', content)
        tags, summary = read_saved_post_meta(fpath)

        post_title = html.unescape(title_match.group(1).strip()) if title_match else fname.replace(".html", "")
        post_title = re.sub(r"｜深度 AI 研究所$", "", post_title)
        post_date = date_match.group(1) if date_match else "0000-00-00"
        post_url = html.unescape(url_match.group(1).strip()) if url_match else f"https://{substack_host}/"
        all_posts.append({
            "date": post_date,
            "title": post_title,
            "fname": fname,
            "url": post_url,
            "tags": tags,
            "summary": summary,
        })

    all_posts.sort(key=lambda x: (x["date"], x["fname"]), reverse=True)
    return all_posts


def rebuild_index_html(all_posts):
    """Rebuild posts/index.html with brandbar, search, core tag filters, and GEO/SEO JSON-LD."""
    os.makedirs(POSTS_DIR, exist_ok=True)
    norm = [
        item if isinstance(item, dict)
        else {"date": item[0], "title": item[1], "fname": item[2], "url": item[3], "tags": [], "summary": ""}
        for item in all_posts
    ]

    cards = []
    for p in norm:
        tags = p.get("tags") or []
        tags_attr = html.escape(",".join(tags), quote=True)
        summary = p.get("summary") or ""
        pills = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in tags)
        cards.append(
            '    <article class="post-card" data-title="{title}" data-summary="{summary}" data-tags="{tags}">\n'
            '      <h2><a href="{fname}">{title_html}</a></h2>\n'
            '      <p class="meta"><time datetime="{date}">{date}</time></p>\n'
            '      <p class="summary">{summary_html}</p>\n'
            '      <div class="tags">{pills}</div>\n'
            '    </article>'.format(
                title=html.escape(p["title"], quote=True),
                summary=html.escape(summary, quote=True),
                tags=tags_attr,
                fname=html.escape(p["fname"], quote=True),
                title_html=html.escape(p["title"]),
                date=html.escape(p["date"]),
                summary_html=html.escape(summary),
                pills=pills,
            )
        )
    list_items = "\n".join(cards)
    core_btns = "\n".join(
        f'    <button type="button" class="chip" data-tag="{html.escape(t)}" aria-pressed="false">{html.escape(t)}</button>'
        for t in CORE_TAGS
    )

    posts_url = f"{SITE_BASE_URL}/posts/"
    posts_desc = f"深度 AI 研究所永久文章存檔目錄（共 {len(norm)} 篇企業 AI 實戰文章），可搜尋標題、摘要與標籤，並按核心主題篩選。"
    jsonld = json.dumps([
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"文章目錄（{len(norm)} 篇）｜深度 AI 研究所",
            "description": posts_desc,
            "url": posts_url,
            "inLanguage": "zh-Hant-HK",
            "creator": {"@type": "Organization", "name": "深度 AI 研究所", "url": f"{SITE_BASE_URL}/"},
        },
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "深度 AI 研究所", "item": f"{SITE_BASE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "文章目錄", "item": posts_url},
            ],
        },
    ], ensure_ascii=False).replace("</", "<\/")

    out_path = os.path.join(POSTS_DIR, "index.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html>
<html lang="zh-Hant-HK">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>文章目錄（{len(norm)} 篇）｜深度 AI 研究所</title>
  <link rel="icon" href="../ai-course-maps/favicon.png" type="image/png">
  <link rel="canonical" href="{posts_url}">
  <meta name="description" content="{html.escape(posts_desc, quote=True)}">
  <meta property="og:title" content="文章目錄（{len(norm)} 篇）｜深度 AI 研究所">
  <meta property="og:description" content="{html.escape(posts_desc, quote=True)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{posts_url}">
  <meta property="og:site_name" content="深度 AI 研究所">
  <meta property="og:locale" content="zh_HK">
  <meta property="og:image" content="{OG_IMAGE_URL}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:image" content="{OG_IMAGE_URL}">
  <script type="application/ld+json">{jsonld}</script>
  <style>
    :root {{ --bg:#FCEDD8; --panel:#FFF8F2; --ink:#222120; --muted:#5B5752; --accent:#D1500A; --accent-deep:#B23F05; --alt:#F6E4CC; --rule:#DDD6D1; }}
    * {{ box-sizing: border-box; }}
    body {{ margin:0; font-family:{FONT_STACK}; background:var(--bg); color:var(--ink); line-height:1.65; }}
{BRANDBAR_CSS}
    .wrap {{ max-width:900px; margin:0 auto; padding:24px 18px 60px; }}
    a {{ color:var(--accent-deep); }}
    .back {{ display:inline-flex; align-items:center; gap:4px; margin-bottom:14px; padding:5px 12px; border:1px solid var(--rule); border-radius:999px; background:var(--panel); color:var(--ink); text-decoration:none; font-size:13px; font-weight:500; }}
    .back:hover {{ border-color:var(--accent); color:var(--accent-deep); }}
    h1 {{ margin:0 0 8px; font-size:1.75rem; }}
    .lead {{ color:var(--muted); margin:0 0 18px; }}
    .search {{ width:100%; padding:12px 14px; border:1px solid var(--rule); border-radius:12px; background:#fff; font-size:16px; font-family:inherit; }}
    .chips {{ display:flex; flex-wrap:wrap; gap:8px; margin:12px 0 14px; }}
    .chip {{ border:1px solid var(--rule); background:var(--panel); color:var(--ink); border-radius:999px; padding:6px 13px; cursor:pointer; font-size:13px; font-family:inherit; }}
    .chip:hover {{ border-color:var(--accent); }}
    .chip[aria-pressed="true"] {{ background:var(--accent); color:#fff; border-color:var(--accent); }}
    .status {{ color:var(--muted); font-size:13px; margin:0 0 12px; }}
    .post-card {{ background:var(--panel); border:1px solid var(--rule); border-radius:14px; padding:16px 18px; margin:0 0 12px; }}
    .post-card h2 {{ margin:0 0 6px; font-size:1.08rem; line-height:1.4; }}
    .post-card h2 a {{ color:var(--ink); text-decoration:none; }}
    .post-card h2 a:hover {{ color:var(--accent); }}
    .meta {{ color:var(--muted); font-size:13px; margin:0 0 6px; }}
    .summary {{ margin:0; color:var(--muted); font-size:14px; }}
    .tags {{ margin-top:8px; display:flex; flex-wrap:wrap; gap:6px; }}
    .tag {{ font-size:12px; background:var(--alt); border-radius:999px; padding:2px 10px; }}
    .empty {{ color:var(--muted); padding:18px 0; }}
    footer {{ margin-top:32px; padding-top:16px; border-top:1px solid var(--rule); color:var(--muted); font-size:13px; }}
  </style>
</head>
<body>
  {POSTS_BRANDBAR_HTML}
  <div class="wrap">
    <a class="back" href="../index.html">← 返回深度 AI 研究所首頁</a>
    <h1>文章目錄</h1>
    <p class="lead">永久自動同步存檔（共 {len(norm)} 篇）。可用關鍵字搜尋標題、摘要與標籤，或按核心主題篩選。</p>
    <input id="q" class="search" type="search" placeholder="搜尋標題、摘要或工具名稱（如 Claude、Notion、SEO）…" autocomplete="off" aria-label="搜尋文章">
    <div class="chips" id="chips" aria-label="核心主題">
    <button type="button" class="chip" data-tag="" aria-pressed="true">全部（{len(norm)}）</button>
{core_btns}
    </div>
    <p id="status" class="status">顯示全部 {len(norm)} 篇文章。</p>
    <div id="list">
{list_items}
    </div>
    <p id="empty" class="empty" hidden>沒有符合的文章。</p>
    <footer>深度 AI 研究所 · <a href="https://thedeepailab.substack.com/" target="_blank" rel="noopener">免費訂閱 Substack 電子報</a> · <a href="../ai-course-maps/">AI 課程地圖總覽</a></footer>
  </div>
  <script>
  (function(){{
    const q = document.getElementById('q');
    const chips = [...document.querySelectorAll('.chip')];
    const cards = [...document.querySelectorAll('.post-card')];
    const empty = document.getElementById('empty');
    const status = document.getElementById('status');
    let active = '';
    function norm(s){{ return (s||'').toLowerCase(); }}
    function apply(){{
      const query = norm(q.value.trim());
      let shown = 0;
      cards.forEach(card => {{
        const title = norm(card.dataset.title);
        const summary = norm(card.dataset.summary);
        const tags = (card.dataset.tags||'').split(',').map(s=>s.trim()).filter(Boolean);
        const okQ = !query || title.includes(query) || summary.includes(query) || tags.some(t => norm(t).includes(query));
        const okT = !active || tags.includes(active);
        const show = okQ && okT;
        card.hidden = !show;
        if (show) shown++;
      }});
      empty.hidden = shown > 0;
      status.textContent = (query || active)
        ? ('找到 ' + shown + ' 篇符合的文章（共 ' + cards.length + ' 篇）。')
        : ('顯示全部 ' + cards.length + ' 篇文章。');
    }}
    q.addEventListener('input', apply);
    chips.forEach(btn => btn.addEventListener('click', () => {{
      const tag = btn.dataset.tag || '';
      active = (tag && active === tag) ? '' : tag;
      chips.forEach(b => b.setAttribute('aria-pressed', (b.dataset.tag || '') === active ? 'true' : 'false'));
      apply();
    }}));
  }})();
  </script>
</body>
</html>""")


def update_readme_latest_posts(posts, readme_path="README.md", limit=5):
    """Update the marked latest-posts block in README.md with newest posts."""
    if not os.path.exists(readme_path):
        return

    start_marker = "<!-- LATEST_POSTS_START -->"
    end_marker = "<!-- LATEST_POSTS_END -->"
    with open(readme_path, "r", encoding="utf-8") as f:
        readme_text = f.read()

    if start_marker not in readme_text or end_marker not in readme_text:
        return

    lines = []
    for item in posts[:limit]:
        if isinstance(item, dict):
            d, t, url = item["date"], item["title"], item["url"]
        else:
            d, t, _fname, url = item
        lines.append(f"- `{d}` · [**{t}**]({url})")
    latest_lines = "\n".join(lines)
    pattern = re.compile(
        f"{re.escape(start_marker)}.*?{re.escape(end_marker)}",
        re.DOTALL,
    )
    updated = pattern.sub(
        lambda _m: f"{start_marker}\n{latest_lines}\n{end_marker}",
        readme_text,
        count=1,
    )
    if updated != readme_text:
        with open(readme_path, "w", encoding="utf-8") as f:
            f.write(updated)


HOME_MARKERS = {
    "search": ("<!-- HOME_SEARCH_START -->", "<!-- HOME_SEARCH_END -->"),
    "featured": ("<!-- HOME_FEATURED_START -->", "<!-- HOME_FEATURED_END -->"),
    "latest": ("<!-- HOME_LATEST_START -->", "<!-- HOME_LATEST_END -->"),
}


def home_card(p, featured=False):
    """Homepage article card markup."""
    tags = p.get("tags") or []
    summary = p.get("summary") or ""
    pills = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in tags[:4])
    cls = "card feat" if featured else "card"
    badge = '<span class="badge">精選必讀</span>' if featured else ""
    href = "./posts/" + p["fname"]
    return (
        f'<article class="{cls}" data-title="{html.escape(p["title"], quote=True)}"'
        f' data-summary="{html.escape(summary, quote=True)}"'
        f' data-tags="{html.escape(",".join(tags), quote=True)}">'
        f'<div class="card-top"><p class="meta"><time datetime="{html.escape(p["date"])}">{html.escape(p["date"])}</time></p>{badge}</div>'
        f'<h3><a href="{html.escape(href, quote=True)}">{html.escape(p["title"])}</a></h3>'
        f'<p class="summary">{html.escape(summary)}</p>'
        f'<div class="tags">{pills}</div></article>'
    )


def pick_featured_posts(posts):
    """Pick curated featured posts from FEATURED_SLUGS, falling back to latest 3."""
    by_slug = {p["fname"].replace(".html", ""): p for p in posts}
    picks = [by_slug[s] for s in FEATURED_SLUGS if s in by_slug]
    if len(picks) < 3:
        for p in posts:
            if p not in picks:
                picks.append(p)
            if len(picks) == 3:
                break
    return picks[:3]


def update_home_article_lists(all_posts, home_path="index.html"):
    """Refresh only the marked article blocks on the root homepage without changing design."""
    if not os.path.exists(home_path):
        return
    with open(home_path, "r", encoding="utf-8") as f:
        text = f.read()
    if not all(a in text and b in text for a, b in HOME_MARKERS.values()):
        return
    posts = [p for p in all_posts if isinstance(p, dict)]
    featured_posts = pick_featured_posts(posts)
    blocks = {
        "search": "\n".join(home_card(p) for p in posts),
        "featured": "\n".join(home_card(p, featured=True) for p in featured_posts),
        "latest": "\n".join(home_card(p) for p in posts[:10]),
    }
    updated = text
    for key, (a, b) in HOME_MARKERS.items():
        pattern = re.compile(re.escape(a) + r".*?" + re.escape(b), re.DOTALL)
        body = blocks[key]
        updated = pattern.sub(lambda _m, a=a, b=b, body=body: f"{a}\n{body}\n{b}", updated, count=1)
    # Keep article count badge in sync if present
    updated = re.sub(
        r'(<span id="post-total">)\d+(</span>)',
        lambda m: f"{m.group(1)}{len(posts)}{m.group(2)}",
        updated,
    )
    if updated != text:
        with open(home_path, "w", encoding="utf-8") as f:
            f.write(updated)


BREADCRUMB_HTML = '<nav class="crumbs" aria-label="麵包屑"><a href="../index.html">首頁</a> / <a href="index.html">← 返回文章列表</a></nav>'


def ensure_article_breadcrumbs(posts_dir=POSTS_DIR):
    """Add the 首頁 / 返回文章列表 breadcrumb to any archived article that lacks it."""
    fixed = []
    if not os.path.isdir(posts_dir):
        return fixed
    for fname in sorted(os.listdir(posts_dir)):
        if not fname.endswith(".html") or fname == "index.html":
            continue
        fpath = os.path.join(posts_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            text = f.read()
        if 'class="crumbs"' in text:
            continue
        m = re.search(r'(<div class="wrap">\s*)', text)
        if m:
            text = text[:m.end()] + BREADCRUMB_HTML + "\n  " + text[m.end():]
        else:
            m = re.search(r'<h1[ >]', text)
            if not m:
                continue
            text = text[:m.start()] + BREADCRUMB_HTML + "\n  " + text[m.start():]
        with open(fpath, "w", encoding="utf-8") as f:
            f.write(text)
        fixed.append(fname)
    if fixed:
        print("Added breadcrumb to: " + ", ".join(fixed))
    return fixed


def main():
    parser = argparse.ArgumentParser(description="Sync Substack posts to GitHub Pages archive.")
    parser.add_argument(
        "--refresh",
        nargs="+",
        metavar="SLUG",
        help="Force re-fetch one or more specific posts by slug or Substack URL.",
    )
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Rebuild posts/index.html, homepage lists, and README from local files without network access.",
    )
    parser.add_argument(
        "--upgrade-heads",
        action="store_true",
        help="Re-render existing post HTML wrappers with the latest head, styles, and JSON-LD.",
    )
    args = parser.parse_args()

    if args.local_only:
        if args.upgrade_heads:
            upgraded = upgrade_saved_posts_head()
            print(f"Upgraded head/JSON-LD for {len(upgraded)} posts.")
    elif args.refresh:
        refresh_specific_posts(args.refresh)
    else:
        sync_posts()

    ensure_article_breadcrumbs()
    all_posts = scan_saved_posts()
    rebuild_index_html(all_posts)
    update_home_article_lists(all_posts)
    update_readme_latest_posts(all_posts)


if __name__ == "__main__":
    main()
