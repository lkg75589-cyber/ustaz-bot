"""Publish only aggregate dashboard metrics to GitHub Pages source.

Requires DASHBOARD_GITHUB_TOKEN with Contents: Read and write for the target
repository. Never pass or print the token on the command line.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from export_dashboard_metrics import export_metrics


def _github_request(url: str, token: str, method: str = "GET", payload=None):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
            "User-Agent": "ustaz-bot-aggregate-dashboard",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # Do not echo response bodies; they may contain infrastructure details.
        raise RuntimeError(f"GitHub API request failed with HTTP {exc.code}") from None


def publish_metrics(metrics_path: str | Path, repo: str, branch: str, token: str) -> str:
    if "/" not in repo or not token:
        raise ValueError("A repository and dashboard token are required")
    path = "dashboard/data/metrics.json"
    api = "https://api.github.com/repos/" + repo + "/contents/" + urllib.parse.quote(path, safe="/")
    current = _github_request(api + "?ref=" + urllib.parse.quote(branch, safe=""), token)
    content = Path(metrics_path).read_bytes()
    existing = "".join(current.get("content", "").split())
    try:
        previous_metrics = json.loads(base64.b64decode(existing).decode("utf-8"))
        next_metrics = json.loads(content.decode("utf-8"))
        previous_metrics.pop("generated_at", None)
        next_metrics.pop("generated_at", None)
        if previous_metrics == next_metrics:
            return ""
    except Exception:
        pass
    payload = {
        "message": "Update anonymous question-path dashboard metrics",
        "content": base64.b64encode(content).decode("ascii"),
        "branch": branch,
        "sha": current["sha"],
    }
    result = _github_request(api, token, "PUT", payload)
    return result.get("commit", {}).get("html_url", "")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", default="data/dashboard_events.jsonl")
    parser.add_argument("--output", default="dashboard/data/metrics.json")
    parser.add_argument("--repo", default=os.environ.get("DASHBOARD_GITHUB_REPO", "lkg75589-cyber/ustaz-bot"))
    parser.add_argument("--branch", default=os.environ.get("DASHBOARD_GITHUB_BRANCH", "main"))
    args = parser.parse_args(argv)
    token = os.environ.get("DASHBOARD_GITHUB_TOKEN", "").strip()
    if not token:
        parser.error("Set DASHBOARD_GITHUB_TOKEN as a deployment secret")
    metrics = export_metrics(args.events, args.output)
    if metrics.get("status") != "live":
        parser.error("No dashboard events found; refusing to publish empty metrics")
    commit_url = publish_metrics(args.output, args.repo, args.branch, token)
    print(json.dumps({"status": "published" if commit_url else "unchanged", "total_questions": metrics["total_questions"],
                      "commit_url": commit_url}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
