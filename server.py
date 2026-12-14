import json, re, time, threading
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from pypresence import Presence, ActivityType

CLIENT_ID = "1537196447106203769"

rpc         = None
connected   = False
last_key    = ""
anime_cache  = {}

ANILIST_URL = "https://graphql.anilist.co"
ANILIST_QUERY = """
query ($search: String) {
  Page(page: 1, perPage: 5) {
    media(search: $search, type: ANIME, sort: SEARCH_MATCH) {
      title { romaji english native }
      coverImage { extraLarge large }
    }
  }
}
"""

def get_anilist_cover(title):
    """Look up and cache the best AniList cover URL for an anime title."""
    title = (title or "").strip()
    if not title:
        return ""

    cache_key = title.casefold()
    if cache_key in anime_cache:
        return anime_cache[cache_key]

    try:
        response = requests.post(
            ANILIST_URL,
            json={"query": ANILIST_QUERY, "variables": {"search": title}},
            timeout=5,
        )
        response.raise_for_status()
        media = response.json().get("data", {}).get("Page", {}).get("media", [])
        cover = ""
        if media:
            image = media[0].get("coverImage") or {}
            cover = image.get("extraLarge") or image.get("large") or ""

        anime_cache[cache_key] = cover
        print(f"[AniList] {title} -> {cover or 'no cover found'}")
        return cover
    except Exception as e:
        print(f"[AniList] Lookup failed for {title!r}: {e}")
        return anime_cache.get(cache_key, "")

# ── Discord ────────────────────────────────────────────────────────────────────

def connect_discord():
    global rpc, connected
    while True:
        try:
            rpc = Presence(CLIENT_ID)
            rpc.connect()
            connected = True
            print("[Discord] Connected!")
            return
        except Exception as e:
            print(f"[Discord] Waiting for Discord... ({e})")
            time.sleep(5)

def update_presence(data):
    global rpc, connected, last_key

    if not connected or not rpc:
        print("[Discord] Not connected, skipping.")
        return

    title    = data.get("title", "Unknown Anime")
    episode  = data.get("episode", "?")
    paused   = data.get("paused", False)
    url      = data.get("url", "")
    current  = float(data.get("current", 0))
    duration = float(data.get("duration", 0))
    cover = data.get("cover", "") or get_anilist_cover(title)

    key = f"{title}|{episode}|{paused}|{int(current // 10)}"
    if key == last_key:
        return
    last_key = key

    now      = int(time.time())
    start_ts = now - int(current)
    end_ts   = (now + int(duration - current)) if duration > 0 and not paused else None

    try:
        rpc.update(
            activity_type=ActivityType.WATCHING,
            name=title[:128],
            details=f"Episode {episode}" + (" · Paused" if paused else ""),
            state="Watching on Miruro",
            large_image=cover or None,
            large_text=title[:128],
            large_url=url or None,
            start=start_ts,
            end=end_ts,
            buttons=[{"label": "Watch on Miruro", "url": url}] if url else None,
        )
        bar = ""
        if duration > 0:
            pct = int((current / duration) * 20)
            bar = f" [{'█'*pct}{'░'*(20-pct)}]"
            print(f"[RPC] {title} — Ep {episode}{bar} ({'paused' if paused else 'playing'})")
    except Exception as e:
        print(f"[Discord] Update failed: {e}")
        connected = False
        threading.Thread(target=connect_discord, daemon=True).start()

        # ── HTTP server ────────────────────────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path == "/presence":
            length = int(self.headers.get("Content-Length", 0))
            try:
                data = json.loads(self.rfile.read(length))
                update_presence(data)
                self.send_response(200)
            except Exception as e:
                print(f"[Server] Bad request: {e}")
                self.send_response(400)
        else:
            self.send_response(404)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def log_message(self, *args):
        pass

    # ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if CLIENT_ID == "YOUR_CLIENT_ID_HERE":
        print("Please set your CLIENT_ID")
        raise SystemExit

    print("[Server] Starting Miruro RPC on port 27891...")
    threading.Thread(target=connect_discord, daemon=True).start()
    server = HTTPServer(("127.0.0.1", 27891), Handler)
    print("[Server] Ready — open Miruro to start syncing.")
    print("[Server] Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Server] Stopped.")