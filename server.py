#!/usr/bin/env python3
import json, re, urllib.request, urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")

def resolve(post_url):
    if "/share/" in post_url:
        req = urllib.request.Request(post_url, headers={"User-Agent": UA})
        class NoRedir(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a):
                return None
        try:
            urllib.request.build_opener(NoRedir()).open(req, timeout=15)
        except urllib.error.HTTPError as e:
            post_url = e.headers.get("Location", post_url)
    m = re.search(r"instagram\.com/(?:p|reel|reels)/([\w-]+)", post_url)
    if not m:
        return []
    code = m.group(1)
    html = fetch(f"https://www.instagram.com/p/{code}/embed/captioned/")
    urls = []
    for u in re.findall(r'https://[^"\'\\ ]+?\.(?:jpg|mp4)[^"\'\\ ]*', html):
        u = u.replace("\\u0026","&").replace("\\/","/").replace("&amp;","&").rstrip(",")
        if "scontent" in u and u not in urls:
            urls.append(u)
    # prefer largest variants: sort by stp size hint desc, dedupe by base path
    seen, out = set(), []
    for u in sorted(urls, key=len, reverse=True):
        base = u.split("?")[0].rsplit("/", 1)[-1]
        if base not in seen:
            seen.add(base); out.append(u)
    return out

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n).decode("utf-8", "ignore")
        try:
            url = json.loads(body).get("url", "")
        except Exception:
            url = urllib.parse.parse_qs(body).get("url", [""])[0] or body.strip()
        try:
            media = resolve(url)
            payload = {"ok": bool(media), "media": media}
        except Exception as e:
            payload = {"ok": False, "error": str(e)[:200], "media": []}
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    HTTPServer(("0.0.0.0", int(__import__("os").environ.get("PORT",8765))), H).serve_forever()
