import os
import re
import requests

# Construct URLs safely so copy-pasting never alters them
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

posts = []

for item in data.get("items", []):
    title = item.get("title", "Untitled")
    link = item.get("link", "")
    pub_date = item.get("pubDate", "")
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

    posts.append((title, filename, pub_date))

list_items = "\n".join([f'    <li><a href="posts/{fname}">{t}</a> <small>({d[:10]})</small></li>' for t, fname, d in posts])

with open("index.html", "w", encoding="utf-8") as f:
    f.write(f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>深度 AI 研究所 - 文章存檔</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 20px; line-height: 1.8; color: #222; }}
    li {{ margin-bottom: 12px; }}
    small {{ color: #777; }}
  </style>
</head>
<body>
  <h1>深度 AI 研究所</h1>
  <p>企業 AI 應用知識庫 — 自動同步存檔</p>
  <ul>
{list_items}
  </ul>
</body>
</html>""")
