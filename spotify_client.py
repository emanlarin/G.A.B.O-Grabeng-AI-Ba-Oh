"""Spotify control through the Spotify Web API.

Sign-in uses the PKCE flow, so only a Client ID is needed (no secret to protect).
Spotify itself does the playing: the Spotify app must be running on your laptop,
and playback control needs a Premium account.
"""
import base64
import hashlib
import json
import logging
import os
import secrets
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

import config

log = logging.getLogger("dot.spotify")

API = "https://api.spotify.com/v1"
AUTH_URL = "https://accounts.spotify.com/authorize"
TOKEN_URL = "https://accounts.spotify.com/api/token"
SCOPES = "user-read-playback-state user-modify-playback-state user-read-currently-playing"

_lock = threading.Lock()


class SpotifyError(Exception):
    """A problem worth telling the user about in plain words."""


# ---------------------------------------------------------------- sign-in
def make_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def _need_client_id():
    if not config.SPOTIFY_CLIENT_ID:
        raise SpotifyError("SPOTIFY_CLIENT_ID is not set in the .env file (see README, Spotify section).")


def _write_token(tok: dict):
    config.SPOTIFY_TOKEN_FILE.write_text(json.dumps(tok))


def _save_token(tok: dict) -> dict:
    tok["expires_at"] = time.time() + int(tok.get("expires_in", 3600)) - 60
    _write_token(tok)
    return tok


def _load_token():
    try:
        return json.loads(config.SPOTIFY_TOKEN_FILE.read_text())
    except (OSError, ValueError):
        return None


def authorize():
    """One-time browser sign-in. Run via 2b_Connect_Spotify.bat."""
    _need_client_id()
    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(16)
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": config.SPOTIFY_CLIENT_ID,
        "response_type": "code",
        "redirect_uri": config.SPOTIFY_REDIRECT_URI,
        "scope": SCOPES,
        "state": state,
        "code_challenge_method": "S256",
        "code_challenge": make_challenge(verifier),
    })

    result = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            result.update({k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h3>Spotify connected. You can close this tab and go back to Dot.</h3>")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", config.SPOTIFY_PORT), Handler)
    server.timeout = 5
    print("Opening your browser. If nothing opens, paste this link into it:\n" + url)
    webbrowser.open(url)
    deadline = time.time() + 300
    while not result and time.time() < deadline:
        server.handle_request()
    server.server_close()

    if not result:
        raise SpotifyError("Timed out waiting for Spotify sign-in.")
    if result.get("error"):
        raise SpotifyError("Spotify sign-in was cancelled or refused: " + result["error"])
    if result.get("state") != state:
        raise SpotifyError("Spotify sign-in failed a safety check (state mismatch). Try again.")

    r = requests.post(TOKEN_URL, data={
        "grant_type": "authorization_code",
        "code": result["code"],
        "redirect_uri": config.SPOTIFY_REDIRECT_URI,
        "client_id": config.SPOTIFY_CLIENT_ID,
        "code_verifier": verifier,
    }, timeout=20)
    if r.status_code != 200:
        raise SpotifyError(f"Spotify refused the sign-in ({r.status_code}): {r.text[:200]}")
    _save_token(r.json())


def _access_token() -> str:
    with _lock:
        tok = _load_token()
        if not tok:
            raise SpotifyError("Spotify isn't connected yet. Run 2b_Connect_Spotify.bat first.")
        if tok.get("expires_at", 0) <= time.time():
            r = requests.post(TOKEN_URL, data={
                "grant_type": "refresh_token",
                "refresh_token": tok["refresh_token"],
                "client_id": config.SPOTIFY_CLIENT_ID,
            }, timeout=20)
            if r.status_code != 200:
                raise SpotifyError("Spotify sign-in expired. Run 2b_Connect_Spotify.bat again.")
            new = r.json()
            new.setdefault("refresh_token", tok["refresh_token"])  # Spotify may not send a new one
            tok = _save_token(new)
        return tok["access_token"]


def _expire_token():
    with _lock:
        tok = _load_token()
        if tok:
            tok["expires_at"] = 0
            _write_token(tok)


# ------------------------------------------------------------------ HTTP
def _retry_after(r) -> float:
    try:
        return float(r.headers.get("Retry-After", 1))
    except (TypeError, ValueError):
        return 1.0


def _request(method, path, params=None, body=None):
    refreshed = False
    r = None
    for attempt in range(3):
        r = requests.request(
            method, API + path,
            headers={"Authorization": "Bearer " + _access_token()},
            params=params, json=body, timeout=15,
        )
        if r.status_code == 401 and not refreshed:
            refreshed = True
            _expire_token()
            continue
        if r.status_code == 429 and attempt < 2:
            time.sleep(min(_retry_after(r), 5))
            continue
        break
    return r


def _reason(r):
    try:
        err = r.json().get("error", {})
        if isinstance(err, dict):
            return err.get("reason", ""), err.get("message", "")
        return "", str(err)
    except Exception:
        return "", (r.text or "")[:200]


def _check(r):
    if r.status_code < 300:
        return
    reason, message = _reason(r)
    if r.status_code == 403 and reason == "PREMIUM_REQUIRED":
        raise SpotifyError("Spotify only allows playback control on Premium accounts.")
    if r.status_code == 401:
        raise SpotifyError("Spotify sign-in problem. Run 2b_Connect_Spotify.bat again.")
    if r.status_code == 403:
        raise SpotifyError(
            f"Spotify refused the request ({message or 'forbidden'}). The Spotify account must be "
            "Premium and added under User Management in your Spotify developer app.")
    if r.status_code == 429:
        raise SpotifyError("Spotify is rate-limiting me. Try again in a minute.")
    raise SpotifyError(f"Spotify error {r.status_code}: {message or 'unknown problem'}")


# --------------------------------------------------------------- devices
def _launch_spotify() -> bool:
    """Start the Spotify desktop app (Windows)."""
    if sys.platform == "win32":
        try:
            os.startfile("spotify:")  # noqa: S606 - opens the app registered for spotify:
            return True
        except OSError:
            return False
    return False


def devices() -> list:
    r = _request("GET", "/me/player/devices")
    _check(r)
    return r.json().get("devices", [])


def _pick_device(wake: bool):
    devs = devices()
    if not devs and wake and _launch_spotify():
        for _ in range(8):
            time.sleep(1.5)
            devs = devices()
            if devs:
                break
    if not devs:
        return None
    for d in devs:
        if d.get("is_active"):
            return d
    for d in devs:
        if d.get("type") == "Computer":
            return d
    return devs[0]


def _player(method, path, params=None, body=None):
    """Player call that finds (or starts) a Spotify device if none is active."""
    r = _request(method, path, params, body)
    if r.status_code == 404 and _reason(r)[0] == "NO_ACTIVE_DEVICE":
        dev = _pick_device(wake=True)
        if dev is None:
            raise SpotifyError(
                "Spotify isn't running on any device. Open the Spotify app on your laptop "
                "(sign in, and play anything once), then ask me again.")
        r = _request(method, path, {**(params or {}), "device_id": dev["id"]}, body)
    _check(r)
    return r


# ------------------------------------------------------------ public API
def search_tracks(query: str, limit: int = 3) -> list:
    r = _request("GET", "/search", params={"q": query, "type": "track", "limit": max(1, min(int(limit), 10))})
    _check(r)
    items = r.json().get("tracks", {}).get("items", [])
    return [
        {
            "name": t["name"],
            "artists": ", ".join(a["name"] for a in t.get("artists", [])),
            "album": t.get("album", {}).get("name", ""),
            "uri": t["uri"],
        }
        for t in items if t
    ]


def play(uris) -> int:
    uris = [u for u in (uris or []) if isinstance(u, str) and u.startswith("spotify:track:")][:50]
    if not uris:
        raise SpotifyError("No valid track URIs to play (they look like spotify:track:...).")
    _player("PUT", "/me/player/play", body={"uris": uris})
    return len(uris)


def queue(uri: str):
    if not (isinstance(uri, str) and uri.startswith("spotify:track:")):
        raise SpotifyError("That is not a valid track URI.")
    _player("POST", "/me/player/queue", params={"uri": uri})


def pause():
    _player("PUT", "/me/player/pause")


def resume():
    _player("PUT", "/me/player/play")


def next_track():
    _player("POST", "/me/player/next")


def previous_track():
    _player("POST", "/me/player/previous")


def set_volume(percent: int) -> int:
    percent = max(0, min(int(percent), 100))
    _player("PUT", "/me/player/volume", params={"volume_percent": percent})
    return percent


def now_playing():
    r = _request("GET", "/me/player/currently-playing")
    if r.status_code == 204:
        return None
    _check(r)
    data = r.json()
    item = data.get("item")
    if not item:
        return None
    return {
        "playing": bool(data.get("is_playing")),
        "name": item.get("name", ""),
        "artists": ", ".join(a["name"] for a in item.get("artists", [])) if item.get("artists") else "",
        "album": (item.get("album") or {}).get("name", ""),
    }
