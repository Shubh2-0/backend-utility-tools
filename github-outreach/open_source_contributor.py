"""Read-only GitHub OSS Issue Radar and local draft helper for Java/Spring backend issues."""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from github_client import get_github_token, search_github_issues

CACHE_FILE = BASE_DIR / "contribution_cache.json"
DIGEST_FILE = BASE_DIR / "daily_digest.md"

MAX_ISSUES_PER_RUN = 10
MAX_EXISTING_COMMENTS = 4
MAX_PER_REPO = 2

TARGET_QUERIES = [
    'is:issue language:java state:open no:assignee -linked:pr (spring OR "spring security" OR microservices)',
    'is:issue language:java state:open no:assignee -linked:pr (kafka OR redis OR hibernate OR postgresql)',
    'is:issue language:java state:open no:assignee -linked:pr ("good first issue" OR "help wanted")',
]

# Reject CJK, Hangul, Hiragana/Katakana, Arabic, Cyrillic, Thai and Hebrew scripts
# while keeping smart quotes, em-dashes, arrows and emojis used in English docs.
BLOCKED_SCRIPT_PATTERN = re.compile(
    r"[\u0400-\u04FF"  # Cyrillic
    r"\u0590-\u05FF"   # Hebrew
    r"\u0600-\u06FF"   # Arabic
    r"\u0E00-\u0E7F"   # Thai
    r"\u3040-\u30FF"   # Hiragana & Katakana
    r"\u4E00-\u9FFF"   # CJK Unified Ideographs
    r"\uAC00-\uD7AF]"  # Hangul
)


def load_cache():
    """Load previously seen issue URLs from disk."""
    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"seen_issues": [], "last_run_date": ""}


def save_cache(cache):
    """Persist seen issue URLs to disk."""
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2)


def is_english_hindi_only(text):
    """Return False when text contains non-target foreign scripts (CJK, Arabic, Cyrillic etc.)."""
    if not text or not text.strip():
        return True
    return not bool(BLOCKED_SCRIPT_PATTERN.search(text))


def build_prompt(title, body):
    """Build a concise prompt for drafting a local implementation hint."""
    clipped_body = (body or "")[:1500]
    return (
        "You are a Java Backend Engineer (3+ YOE in Spring Boot, Microservices, Kafka, Redis and PostgreSQL).\n"
        "Read this GitHub issue and give a 2-sentence technical starting point explaining what area of the codebase "
        "to inspect first and how to fix it.\n"
        "Rules: plain casual developer tone, no buzzwords (no leverage, robust, crucial, seamless, delve), "
        "no hashtags, no emojis and no Oxford comma.\n\n"
        f"Issue Title: {title}\n"
        f"Issue Description: {clipped_body}\n"
    )


def generate_local_hint(title, body):
    """Optionally generate a local implementation note via Gemini or Groq without posting to GitHub."""
    prompt = build_prompt(title, body)
    gemini_raw = os.environ.get("GEMINI_API_KEYS") or os.environ.get("GEMINI_API_KEY")
    if gemini_raw:
        keys = [k.strip() for k in gemini_raw.split(",") if k.strip()]
        if keys:
            try:
                import google.generativeai as genai  # optional dependency

                genai.configure(api_key=keys[0])
                for model_name in ("gemini-2.0-flash", "gemini-flash-latest"):
                    try:
                        resp = genai.GenerativeModel(model_name).generate_content(prompt)
                        if resp and resp.text:
                            return resp.text.strip().replace('"', "")
                    except Exception:
                        continue
            except ImportError:
                pass

    groq_key = os.environ.get("GROQ_API_KEY")
    if groq_key:
        try:
            payload = {
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.4,
            }
            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {groq_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip().replace('"', "")
        except Exception:
            pass

    return ""


def collect_candidates(token, seen_urls):
    """Collect deduplicated, unclaimed English issues across configured queries."""
    candidates = []
    batch_urls = set(seen_urls)
    repo_counts = {}

    for idx, query in enumerate(TARGET_QUERIES):
        if len(candidates) >= MAX_ISSUES_PER_RUN:
            break
        if idx > 0:
            time.sleep(2.5)
        try:
            items = search_github_issues(query, token=token, per_page=20)
        except urllib.error.HTTPError as e:
            print(f"[Warning] GitHub search stopped for '{query}': HTTP {e.code}")
            if e.code in (403, 429):
                break
            continue
        except Exception as e:
            print(f"[Warning] GitHub search failed for query '{query}': {e}")
            continue

        for issue in items:
            url = issue.get("html_url")
            if not url or url in batch_urls or "pull_request" in issue:
                continue
            if issue.get("assignee") or issue.get("assignees"):
                continue
            if issue.get("comments", 0) > MAX_EXISTING_COMMENTS:
                continue
            if issue.get("user", {}).get("type") == "Bot":
                continue

            title = issue.get("title", "")
            if "dependency dashboard" in title.lower():
                continue
            body = issue.get("body", "") or ""
            if not is_english_hindi_only(title) or not is_english_hindi_only(body):
                continue

            repo_url = issue.get("repository_url", "")
            repo_name = "/".join(repo_url.split("/")[-2:])
            if repo_counts.get(repo_name, 0) >= MAX_PER_REPO:
                continue
            labels = [lbl.get("name", "") for lbl in issue.get("labels", []) if lbl.get("name")]

            candidates.append(
                {
                    "repo": repo_name,
                    "number": issue.get("number"),
                    "title": title,
                    "url": url,
                    "comments": issue.get("comments", 0),
                    "updated_at": issue.get("updated_at", ""),
                    "labels": labels,
                    "hint": generate_local_hint(title, body),
                }
            )
            batch_urls.add(url)
            repo_counts[repo_name] = repo_counts.get(repo_name, 0) + 1
            if len(candidates) >= MAX_ISSUES_PER_RUN:
                break

    return candidates


def write_digest(candidates):
    """Write shortlisted open-source issues to daily_digest.md for manual review."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# OSS Issue Radar — {today}",
        "",
        "Read-only shortlist of unclaimed Java, Spring Boot, Kafka, Redis and DB issues. "
        "Review the codebase before commenting or opening a PR.",
        "",
    ]

    for item in candidates:
        labels_str = ", ".join(item["labels"]) if item["labels"] else "none"
        lines.append(f"### {item['repo']}#{item['number']} — {item['title']}")
        lines.append(f"- **Link:** {item['url']}")
        lines.append(f"- **Labels:** {labels_str} | **Comments:** {item['comments']} | **Updated:** {item['updated_at']}")
        if item["hint"]:
            lines.append(f"- **Local Starting Hint:** {item['hint']}")
        lines.append("")

    with open(DIGEST_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def run_radar():
    """Run read-only OSS issue discovery and print shortlisted issues."""
    token = get_github_token()
    if not token:
        print("[Info] No GitHub token detected; using unauthenticated search rate limit.")

    cache = load_cache()
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    seen_urls = cache.get("seen_issues", [])

    candidates = collect_candidates(token, seen_urls)
    if not candidates:
        print("[Info] No new unclaimed candidate issues found.")
        return

    write_digest(candidates)
    cache["last_run_date"] = today_str
    cache["seen_issues"] = (seen_urls + [c["url"] for c in candidates])[-200:]
    save_cache(cache)

    print(f"[OK] Found {len(candidates)} unclaimed Java/Backend candidate issues:")
    for item in candidates:
        print(f"  - {item['repo']}#{item['number']}: {item['title']}")
        print(f"    {item['url']} (comments: {item['comments']})")
    print(f"\nSaved full shortlist to: {DIGEST_FILE}")


if __name__ == "__main__":
    run_radar()
