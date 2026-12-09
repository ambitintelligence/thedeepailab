import html
import os
import re
from datetime import datetime
import requests

# Construct URLs safely
api_host = "api." + "rss2json" + ".com"
API_URL = f"https://{api_host}/v1/api.json"

substack_host = "thedeepailab." + "substack" + ".com"
SUBSTACK_FEED = f"https://{substack_host}/feed"

POSTS_DIR = "posts"
os.makedirs(POSTS_DIR, exist_ok=True)

response = requests.get(API_URL, params={"rss_url": SUBSTACK_FEED}, timeout=30)
response.raise_for_status()
data = response.json()

if data.get("status") != "ok":
    raise RuntimeError(f"Failed to fetch feed: {data}")

# 1. Save or update posts from the latest RSS feed
for item in data.get("items", []):
    title = item.get("title", "Untitled")
    link = item.get("link", "")
    pub_date = item.get("pubDate", "")[:10]
    html_body = item.get("content") or item.get("description") or "<p>No content available.</p>"

    slug = link.rstrip("/").split("/")[-1]
    slug = re.sub(r"[^a-zA-Z0-9_-]", "", slug) or "post"
    filename = f"{slug}.html"
    filepath = os.path.join(POSTS_DIR, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <link rel="canonical" href="{link}">
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 20px; line-height: 1.7; color: #222; }}
    img {{ max-width: 100%; height: auto; }}
    a.back {{ display: inline-block; margin-bottom: 20px; color: #666; text-decoration: none; }}
  </style>
</head>
<body>
  <a class="back" href="../index.html">← 返回文章列表 (Back)</a>
  <h1>{title}</h1>
  <p><small>{pub_date} · <a href="{link}" target="_blank">Substack 原文</a></small></p>
  <hr>
  {html_body}
</body>
</html>""")

# 2. Scan ALL saved HTML files in posts/ so older articles are never lost
all_posts = []
for fname in os.listdir(POSTS_DIR):
    if not fname.endswith(".html"):
        continue
    fpath = os.path.join(POSTS_DIR, fname)
    with open(fpath, "r", encoding="utf-8") as f:
        content = f.read()

    # Extract title, date, and canonical Substack URL from the saved HTML
    title_match = re.search(r"<title>(.*?)</title>", content, re.DOTALL)
    date_match = re.search(r"<p><small>(\d{4}-\d{2}-\d{2})", content)
    url_match = re.search(r'<link rel="canonical" href="(.*?)">', content)

    post_title = html.unescape(title_match.group(1).strip()) if title_match else fname.replace(".html", "")
    post_date = date_match.group(1) if date_match else "0000-00-00"
    post_url = url_match.group(1).strip() if url_match else f"https://{substack_host}/"
    all_posts.append((post_date, post_title, fname, post_url))

# Sort newest posts first
all_posts.sort(key=lambda x: x[0], reverse=True)

# 3. Rebuild index.html with the complete permanent archive
list_items = "\n".join([
    f'    <li><a href="posts/{fname}">{t}</a> <small>({d})</small></li>'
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


# 4. Sync latest posts list in README.md automatically
update_readme_latest_posts(all_posts)
