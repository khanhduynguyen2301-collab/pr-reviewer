"""The only file that talks to GitHub."""

import os
import re
import ssl
import time
from dataclasses import dataclass

import httpx

API = "https://api.github.com"
TIMEOUT = 20  # seconds
TRIES = 4  # waits of 1, 2 and 4 seconds between them
PAGE_SIZE = 100  # the most GitHub allows

PR_LINK = re.compile(
    r"https://github\.com/([A-Za-z0-9_-]+)/([A-Za-z0-9._-]+)/pull/([0-9]+)(?:[/?#].*)?"
)


class GitHubError(Exception):
    """GitHub could not give us the PR. The message is safe to show."""


@dataclass(frozen=True)
class ChangedFile:
    path: str
    status: str  # added, modified, removed or renamed
    patch: str  # the diff of this file


@dataclass(frozen=True)
class PullRequest:
    owner: str
    repo: str
    number: int
    title: str
    description: str
    files: tuple[ChangedFile, ...]
    skipped: tuple[str, ...]  # changed files that GitHub gave no diff for
    unlisted_files: int  # GitHub lists at most 3,000 files


def parse_pr_link(link: str) -> tuple[str, str, int]:
    """Turn a PR link into owner, repo and number."""
    match = PR_LINK.fullmatch(link.strip())
    if not match or match[2] in (".", ".."):
        raise ValueError(
            f"Not a GitHub PR link: {link!r}. Use https://github.com/OWNER/REPO/pull/NUMBER"
        )
    return match[1], match[2], int(match[3])


def fetch_pull_request(link: str, client: httpx.Client | None = None) -> PullRequest:
    """Fetch a public PR. Tests pass in a client with fake replies."""
    owner, repo, number = parse_pr_link(link)
    url = f"{API}/repos/{owner}/{repo}/pulls/{number}"

    with client or make_client() as http:
        pr = _get(http, url)
        if pr["base"]["repo"]["private"]:
            raise GitHubError("This repo is private. Only public code may go to the free model.")
        listed = _get_all_pages(http, f"{url}/files")

    return PullRequest(
        owner=owner,
        repo=repo,
        number=number,
        title=pr["title"],
        description=pr["body"] or "",
        files=tuple(
            ChangedFile(file["filename"], file["status"], file["patch"])
            for file in listed
            if file.get("patch")
        ),
        skipped=tuple(file["filename"] for file in listed if _has_hidden_change(file)),
        unlisted_files=max(0, pr["changed_files"] - len(listed)),
    )


def make_client() -> httpx.Client:
    """The token is optional. It raises GitHub's limit on requests per hour."""
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return httpx.Client(
        headers=headers,
        timeout=TIMEOUT,
        follow_redirects=True,
        # Trust the system's certificates. Antivirus programs may add their own there.
        verify=ssl.create_default_context(),
    )


def _has_hidden_change(file: dict) -> bool:
    """True for big and binary files. A pure rename has no diff to miss."""
    pure_rename = file["status"] == "renamed" and file["changes"] == 0
    return not file.get("patch") and not pure_rename


def _get_all_pages(http: httpx.Client, url: str) -> list[dict]:
    """A page that is not full is the last one."""
    items: list[dict] = []
    page = 1
    while True:
        batch = _get(http, url, {"per_page": PAGE_SIZE, "page": page})
        items = [*items, *batch]
        if len(batch) < PAGE_SIZE:
            return items
        page += 1


def _get(http: httpx.Client, url: str, params: dict | None = None):
    """GET some JSON. Retry only failures that may go away by themselves."""
    problem = ""
    for attempt in range(TRIES):
        if attempt:
            time.sleep(2 ** (attempt - 1))
        try:
            response = http.get(url, params=params)
        except httpx.TransportError as error:
            problem = f"{type(error).__name__}: {error}"
            continue
        if response.status_code >= 500:
            problem = f"status {response.status_code}"
            continue
        _raise_if_refused(response)
        return response.json()
    raise GitHubError(f"GitHub did not answer after {TRIES} tries ({problem}).")


def _raise_if_refused(response: httpx.Response) -> None:
    status = response.status_code
    if status == 200:
        return
    if status == 429 or response.headers.get("x-ratelimit-remaining") == "0":
        raise GitHubError("GitHub's request limit is reached. Wait, or set GITHUB_TOKEN.")
    if status == 404:
        raise GitHubError("PR not found. Check the link, and that the repo is public.")
    if status == 401:
        raise GitHubError("GitHub refused the token. Check GITHUB_TOKEN.")
    raise GitHubError(f"GitHub refused the request (status {status}).")
