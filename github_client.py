"""Shared read-only GitHub API helpers for Shubh2-0 OSS tools."""

import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request

API_BASE = "https://api.github.com"


def get_github_token():
    """Return a GitHub token from environment variables or gh CLI for Shubh2-0."""
    env_token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if env_token:
        return env_token.strip()

    gh_bin = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"
    try:
        res = subprocess.run(
            [gh_bin, "auth", "token", "--user", "Shubh2-0"],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        return res.stdout.strip()
    except Exception:
        return ""


def search_github_issues(query, token="", sort="updated", per_page=10):
    """Run a read-only GitHub issue search query and return matching items."""
    encoded_q = urllib.parse.quote(query, safe="")
    url = f"{API_BASE}/search/issues?q={encoded_q}&sort={sort}&order=desc&per_page={per_page}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Shubh2-0-OSS-Radar",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=15) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
        return payload.get("items", [])
