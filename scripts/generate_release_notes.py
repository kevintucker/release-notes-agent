"""
Release Notes Generator — GitLab Duo Agent Platform
=====================================================
Fetches merged MRs and commits since the previous tag, generates structured
release notes using Claude (the model powering GitLab Duo), then creates a
GitLab Release automatically.

Environment variables (set as CI/CD masked variables):
  GITLAB_TOKEN       — Personal or project access token (api scope)
  ANTHROPIC_API_KEY  — Anthropic API key for Claude
  CI_SERVER_URL      — Set automatically by GitLab CI
  CI_PROJECT_ID      — Set automatically by GitLab CI
  CI_COMMIT_TAG      — Set automatically by GitLab CI on tag pipelines
"""

import os
import sys
import json
import requests
import anthropic
from datetime import datetime, timezone

# ── Config from environment ────────────────────────────────────────────────────
GITLAB_URL   = os.environ.get("CI_SERVER_URL", "https://gitlab.com").rstrip("/")
TOKEN        = os.environ["GITLAB_TOKEN"]
PROJECT_ID   = os.environ["CI_PROJECT_ID"]
CURRENT_TAG  = os.environ["CI_COMMIT_TAG"]
ANTHROPIC_KEY = os.environ["ANTHROPIC_API_KEY"]

HEADERS = {"PRIVATE-TOKEN": TOKEN}
BASE    = f"{GITLAB_URL}/api/v4/projects/{PROJECT_ID}"


# ── GitLab API helpers ─────────────────────────────────────────────────────────

def gitlab_get(path: str, params: dict = None) -> list | dict:
    """GET a GitLab API endpoint, following pagination automatically."""
    url = f"{BASE}{path}"
    results = []
    page = 1
    while True:
        p = {**(params or {}), "per_page": 100, "page": page}
        resp = requests.get(url, headers=HEADERS, params=p, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            results.extend(data)
            if len(data) < 100:
                break
            page += 1
        else:
            return data
    return results


def get_all_tags() -> list[dict]:
    return gitlab_get("/repository/tags", {"order_by": "version", "sort": "desc"})


def get_previous_tag(tags: list[dict]) -> dict | None:
    """Return the tag immediately before CURRENT_TAG, or None."""
    for i, tag in enumerate(tags):
        if tag["name"] == CURRENT_TAG:
            return tags[i + 1] if i + 1 < len(tags) else None
    return None


def get_commits_since(since_iso: str | None) -> list[dict]:
    params = {"ref_name": CURRENT_TAG}
    if since_iso:
        params["since"] = since_iso
    return gitlab_get("/repository/commits", params)


def get_merged_mrs_since(since_iso: str | None) -> list[dict]:
    params = {"state": "merged", "order_by": "updated_at", "sort": "desc"}
    if since_iso:
        params["updated_after"] = since_iso
    return gitlab_get("/merge_requests", params)


def create_or_update_release(tag_name: str, notes: str) -> dict:
    url = f"{BASE}/releases"
    payload = {
        "name": f"Release {tag_name}",
        "tag_name": tag_name,
        "description": notes,
    }
    resp = requests.post(url, headers=HEADERS, json=payload, timeout=30)
    if resp.status_code == 409:
        # Release already exists — update it
        resp = requests.put(
            f"{url}/{tag_name}",
            headers=HEADERS,
            json={"description": notes},
            timeout=30,
        )
    resp.raise_for_status()
    return resp.json()


# ── AI generation ──────────────────────────────────────────────────────────────

def build_prompt(commits: list, mrs: list, current_tag: str, previous_tag: str | None) -> str:
    prev_label = previous_tag or "the beginning of the project"

    mr_lines = "\n".join(
        f"  - !{mr['iid']}: {mr['title']} (@{mr['author']['username']})"
        for mr in mrs[:40]
    ) or "  (none found)"

    commit_lines = "\n".join(
        f"  - {c['short_id']}: {c['title']}"
        for c in commits[:60]
        if not c["title"].lower().startswith(("merge branch", "merge remote"))
    ) or "  (none found)"

    return f"""Generate release notes for version **{current_tag}** of a software project.
Changes since **{prev_label}**:

MERGED MERGE REQUESTS:
{mr_lines}

COMMITS:
{commit_lines}

Rules:
- Group changes into: 🚀 What's New, 🐛 Bug Fixes, 🔧 Improvements, ⚠️ Breaking Changes
- Omit sections with no relevant changes
- Write for end users, not developers — plain English, no jargon
- Skip: version bumps, merge commits, CI/CD-only changes, dependency lock updates
- Be specific (e.g. "Added dark mode toggle" not "UI improvements")
- Start the output with: ## Release {current_tag}
"""


def generate_notes(commits: list, mrs: list, previous_tag: str | None) -> str:
    client = anthropic.Anthropic(api_key=ANTHROPIC_KEY)
    prompt = build_prompt(commits, mrs, CURRENT_TAG, previous_tag)

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text.strip()


# ── Main ───────────────────────────────────────────────────────────────────────

def main():
    print(f"\n=== Release Notes Generator ===")
    print(f"Project : {PROJECT_ID}")
    print(f"Tag     : {CURRENT_TAG}")

    # 1. Find previous tag
    tags = get_all_tags()
    prev_tag = get_previous_tag(tags)
    prev_name = prev_tag["name"] if prev_tag else None
    since_iso = prev_tag["commit"]["created_at"] if prev_tag else None
    print(f"Previous: {prev_name or 'none (first release)'}")

    # 2. Fetch context
    commits = get_commits_since(since_iso)
    mrs     = get_merged_mrs_since(since_iso)
    print(f"Commits : {len(commits)}")
    print(f"MRs     : {len(mrs)}")

    # 3. Generate release notes via Claude (GitLab Duo model)
    print("\nGenerating release notes...")
    notes = generate_notes(commits, mrs, prev_name)
    print("\n--- Generated Notes ---")
    print(notes)
    print("-----------------------\n")

    # 4. Save artifact
    with open("release_notes_output.md", "w") as f:
        f.write(notes)

    # 5. Create GitLab Release
    release = create_or_update_release(CURRENT_TAG, notes)
    release_url = release.get("_links", {}).get("self", "N/A")
    print(f"Release created: {release_url}")
    print("Done.")


if __name__ == "__main__":
    try:
        main()
    except KeyError as e:
        print(f"ERROR: Missing environment variable: {e}", file=sys.stderr)
        sys.exit(1)
    except requests.HTTPError as e:
        print(f"ERROR: GitLab API call failed: {e}", file=sys.stderr)
        print(f"Response: {e.response.text}", file=sys.stderr)
        sys.exit(1)
