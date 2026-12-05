import urllib.request
import xml.etree.ElementTree as ET
import os
import re
from datetime import datetime

FEED_URL = "https://thedeepailab.substack.com"
POSTS_DIR = "posts"

os.makedirs(POSTS_DIR, exist_ok=True)

req = urllib.request.Request(FEED_URL, headers={'User-Agent': 'Mozilla/5.0'})
xml_data = urllib.request.urlopen(req).read()
root = ET.fromstring(xml_data)

content_ns = '{http://purl.org}encoded'
posts = []

for item in root.findall('.//item'):
    title = item.find('title').text or "Untitled"
    link = item.find('link').text or ""
    pub_date = item.find('pubDate').text or ""
    content_el = item.find(content_ns)
    html_body = content_el.text if content_el is not None else "<p>No content available.</p>"

    # Create a clean filename from the Substack URL slug
    slug = link.rstrip('/').split('/')[-1]
    slug = re.sub(r'[^a-zA-Z0-9_-]', '', slug) or "post"
    filename = f"{slug}.html"
    filepath = os.path.join(POSTS_DIR, filename)

    # Save the full post HTML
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

# Build the index.html homepage
list_items = "\n".join([f'    <li><a href="posts/{fname}">{t}</a> <small>({d[:16]})</small></li>' for t, fname, d in posts])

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
