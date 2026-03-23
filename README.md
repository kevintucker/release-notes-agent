# Release Notes Generator — GitLab Duo Agent Platform

> A GitLab Duo AI agent that automatically generates structured, human-readable
> release notes every time you push a git tag. No manual copy-pasting. No
> forgotten fixes. Just push a tag and get a polished release.

## What It Does

| Step | What happens |
|------|-------------|
| **Trigger** | You push a git tag (e.g. `v1.2.0`) |
| **Context** | Agent fetches all merged MRs and commits since the previous tag |
| **AI** | Claude (the model powering GitLab Duo) generates structured notes |
| **Action** | A GitLab Release is created automatically with the notes |

The result looks like this:

```markdown
## Release v1.2.0

### 🚀 What's New
- Added dark mode toggle to user settings
- Introduced CSV export for all report types

### 🐛 Bug Fixes
- Fixed session timeout not resetting on activity
- Resolved broken pagination on mobile devices

### 🔧 Improvements
- Reduced API response time by 40% on dashboard load
```

---

## Project Structure

```
release-notes-agent/
├── .gitlab-ci.yml                        # Pipeline: triggers on tag push
├── .gitlab/
│   └── agents/
│       └── release-notes-generator.yml  # Custom Duo agent definition
├── scripts/
│   └── generate_release_notes.py        # Core agent logic
├── requirements.txt
├── LICENSE
└── README.md
```

---

## Installation

### Step 1 — Fork or copy this repo into your GitLab project

Push all files to the root of your GitLab repository.

### Step 2 — Set CI/CD variables

In your GitLab project go to **Settings → CI/CD → Variables** and add:

| Variable | Value | Masked |
|----------|-------|--------|
| `GITLAB_TOKEN` | A Project or Personal Access Token with `api` scope | Yes |
| `ANTHROPIC_API_KEY` | Your Anthropic API key | Yes |

> Get an Anthropic API key at console.anthropic.com.
> Get a GitLab token at your profile → Access Tokens.

### Step 3 — Enable GitLab Duo Agent Platform

Ensure **GitLab Duo** is enabled for your project:
**Settings → GitLab Duo → Enable for this project**

### Step 4 — Push a tag

```bash
git tag v1.0.0
git push origin v1.0.0
```

The pipeline fires, the agent runs, and your GitLab Release is created
automatically under **Deploy → Releases**.

---

## Interactive Use (GitLab Duo Chat)

You can also invoke the agent directly in **GitLab Duo Chat**:

```
Generate release notes for v1.2.0
```

```
What changed between v1.0.0 and v1.1.0?
```

The agent uses the `release-notes-generator.yml` definition in `.gitlab/agents/`.

---

## How It Works (Architecture)

```
git push tag v1.2.0
       │
       ▼
.gitlab-ci.yml  ◄── Trigger: rules: if $CI_COMMIT_TAG
       │
       ▼
generate_release_notes.py
  1. GET /repository/tags          → find previous tag
  2. GET /repository/commits       → commits since previous tag
  3. GET /merge_requests?merged    → MRs merged since previous tag
  4. Claude claude-sonnet-4-6      → generate structured markdown
  5. POST /releases                → create GitLab Release
```

---

## Requirements

- GitLab Premium or Ultimate (for GitLab Duo Agent Platform)
- GitLab Duo enabled on the project
- Anthropic API key
- GitLab access token with `api` scope

---

## Third-Party Licenses

This project uses:
- [anthropic-sdk-python](https://github.com/anthropics/anthropic-sdk-python) — MIT License
- [requests](https://github.com/psf/requests) — Apache 2.0 License

---

## License

MIT License — see [LICENSE](LICENSE)
