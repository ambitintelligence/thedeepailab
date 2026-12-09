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

POSTS_DIR = "posts"
CONTENT_ENCODED_TAG = "{http://purl.org/rss/1.0/modules/content/}encoded"
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, application/json, text/html;q=0.9, */*;q=0.8",
    "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
}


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


def sanitize_slug(url):
    """Extract raw slug from a Substack post URL and return a safe filename slug."""
    raw_slug = url.rstrip("/").split("/")[-1]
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


def write_post_html(filepath, title, link, pub_date, html_body):
    """Write a single archived post HTML file."""
    safe_title = html.escape(title)
    safe_link = html.escape(link, quote=True)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{safe_title}</title>
  <link rel="canonical" href="{safe_link}">
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 20px; line-height: 1.7; color: #222; }}
    img {{ max-width: 100%; height: auto; }}
    a.back {{ display: inline-block; margin-bottom: 20px; color: #666; text-decoration: none; }}
  </style>
</head>
<body>
  <a class="back" href="../index.html">← 返回文章列表 (Back)</a>
  <h1>{safe_title}</h1>
  <p><small>{pub_date} · <a href="{safe_link}" target="_blank">Substack 原文</a></small></p>
  <hr>
  {html_body}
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
        return fetch_feed_posts_direct()
    except HttpStatusError as exc:
        if exc.status_code in (403, 429):
            print(f"Direct feed blocked ({exc.status_code}); falling back to rss2json.")
            return fetch_feed_posts_rss2json()
        raise


def fetch_sitemap_urls():
    """Fetch all post URLs listed in Substack's sitemap.xml."""
    xml_text = fetch_text(SUBSTACK_SITEMAP, timeout=30)
    root = ET.fromstring(xml_text)
    urls = []
    for el in root.iter():
        if el.tag.endswith("loc") and el.text and "/p/" in el.text:
            urls.append(el.text.strip())
    return urls


def fetch_post_by_slug(raw_slug, fallback_url):
    """Fetch full post metadata and HTML body from Substack's public post API."""
    raw_json = fetch_text(f"{SUBSTACK_POST_API}/{raw_slug}", timeout=30)
    data = json.loads(raw_json)
    title = (data.get("title") or "Untitled").strip()
    link = (data.get("canonical_url") or fallback_url).strip()
    pub_date = (data.get("post_date") or "")[:10] or "0000-00-00"
    html_body = data.get("body_html")
    if not html_body:
        preview = data.get("truncated_body_text") or data.get("description") or ""
        html_body = f"<p>{html.escape(preview)}</p>" if preview else "<p>No content available.</p>"
    return title, link, pub_date, html_body


def sync_posts():
    """Sync latest RSS posts and backfill any missing historical posts from sitemap."""
    os.makedirs(POSTS_DIR, exist_ok=True)

    # 1. Save or update posts from RSS feed (direct, with rss2json fallback)
    for post in fetch_feed_posts():
        filepath = os.path.join(POSTS_DIR, f"{post['safe_slug']}.html")
        write_post_html(
            filepath,
            post["title"],
            post["link"],
            post["pub_date"],
            post["html_body"],
        )

    # 2. Backfill older posts from sitemap.xml that are not yet saved locally
    try:
        sitemap_urls = fetch_sitemap_urls()
    except HttpStatusError as exc:
        print(f"Skipping sitemap backfill ({exc}); existing posts in {POSTS_DIR}/ are preserved.")
        return

    for url in sitemap_urls:
        raw_slug, safe_slug = sanitize_slug(url)
        filepath = os.path.join(POSTS_DIR, f"{safe_slug}.html")
        if os.path.exists(filepath):
            continue
        try:
            title, link, pub_date, html_body = fetch_post_by_slug(raw_slug, url)
            write_post_html(filepath, title, link, pub_date, html_body)
            print(f"Backfilled historical post: {safe_slug}")
            time.sleep(0.5)
        except Exception as exc:
            print(f"Warning: failed to backfill {raw_slug}: {exc}")


def scan_saved_posts():
    """Scan all saved HTML files in posts/ so older articles are never lost."""
    all_posts = []
    for fname in os.listdir(POSTS_DIR):
        if not fname.endswith(".html"):
            continue
        fpath = os.path.join(POSTS_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            content = f.read()

        title_match = re.search(r"<title>(.*?)</title>", content, re.DOTALL)
        date_match = re.search(r"<p><small>(\d{4}-\d{2}-\d{2})", content)
        url_match = re.search(r'<link rel="canonical" href="(.*?)">', content)

        post_title = html.unescape(title_match.group(1).strip()) if title_match else fname.replace(".html", "")
        post_date = date_match.group(1) if date_match else "0000-00-00"
        post_url = html.unescape(url_match.group(1).strip()) if url_match else f"https://{substack_host}/"
        all_posts.append((post_date, post_title, fname, post_url))

    all_posts.sort(key=lambda x: (x[0], x[2]), reverse=True)
    return all_posts


def rebuild_index_html(all_posts):
    """Rebuild index.html with the complete permanent archive."""
    list_items = "\n".join([
        f'    <li><a href="posts/{fname}">{html.escape(t)}</a> <small>({d})</small></li>'
        for d, t, fname, _url in all_posts
    ])

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>深度 AI 研究所 - 文章存檔</title>
  <link rel="canonical" href="https://{substack_host}/">
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 20px; line-height: 1.8; color: #222; }}
    li {{ margin-bottom: 12px; }}
    small {{ color: #777; }}
  </style>
</head>
<body>
  <h1>深度 AI 研究所</h1>
  <p>企業 AI 應用知識庫 — 永久自動同步存檔（共 {len(all_posts)} 篇）</p>
  <ul>
{list_items}
  </ul>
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

    latest_lines = "\n".join(
        f"- `{d}` · [**{t}**]({url})"
        for d, t, _fname, url in posts[:limit]
    )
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


def main():
    sync_posts()
    all_posts = scan_saved_posts()
    rebuild_index_html(all_posts)
    update_readme_latest_posts(all_posts)


if __name__ == "__main__":
    main()
