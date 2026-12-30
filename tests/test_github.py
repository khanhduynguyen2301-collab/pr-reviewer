"""Tests for reviewer/github.py. GitHub is faked, so they need no internet."""

import httpx
import pytest

from reviewer import github
from reviewer.github import GitHubError, fetch_pull_request, parse_pr_link

LINK = "https://github.com/octo/demo/pull/7"


def pr_json(**changes):
    data = {
        "title": "Fix login",
        "body": "Handles unknown emails",
        "changed_files": 1,
        "base": {"repo": {"private": False}},
    }
    return {**data, **changes}


def file_json(name, **changes):
    data = {"filename": name, "status": "modified", "changes": 2, "patch": "@@ -1 +1 @@\n-a\n+b"}
    return {**data, **changes}


def fake_client(pr, files=()):
    """A client whose replies come from this function, not from GitHub."""

    def reply(request):
        if not request.url.path.endswith("/files"):
            return httpx.Response(200, json=pr)
        page = int(request.url.params["page"])
        size = int(request.url.params["per_page"])
        return httpx.Response(200, json=list(files)[(page - 1) * size : page * size])

    return httpx.Client(transport=httpx.MockTransport(reply))


def scripted_client(replies):
    """A client that gives these replies in order. An exception is raised."""
    left = iter(replies)

    def reply(request):
        item = next(left)
        if isinstance(item, Exception):
            raise item
        return item

    return httpx.Client(transport=httpx.MockTransport(reply))


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    """Record the waits instead of sleeping, and hide any real token."""
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    recorded = []
    monkeypatch.setattr(github.time, "sleep", recorded.append)
    return recorded


@pytest.mark.parametrize(
    "link",
    [LINK, LINK + "/", LINK + "/files", LINK + "?w=1", LINK + "#issuecomment-1", f"  {LINK}\n"],
)
def test_reads_owner_repo_and_number_from_a_link(link):
    assert parse_pr_link(link) == ("octo", "demo", 7)


@pytest.mark.parametrize(
    "link",
    [
        "",
        "octo/demo#7",
        "http://github.com/octo/demo/pull/7",
        "https://github.com.evil.com/octo/demo/pull/7",
        "https://evil.com/github.com/octo/demo/pull/7",
        "https://github.com/octo/demo/issues/7",
        "https://github.com/octo/demo/pull/abc",
        "https://github.com/octo/demo/pull/7abc",
        "https://github.com/octo/../pull/7",
    ],
)
def test_refuses_anything_that_is_not_a_pr_link(link):
    with pytest.raises(ValueError, match="Not a GitHub PR link"):
        parse_pr_link(link)


def test_returns_title_description_and_diffs():
    pr = fetch_pull_request(LINK, fake_client(pr_json(), [file_json("app/users.py")]))

    assert (pr.title, pr.description) == ("Fix login", "Handles unknown emails")
    assert [file.path for file in pr.files] == ["app/users.py"]
    assert pr.files[0].patch.startswith("@@")
    assert pr.skipped == ()


def test_empty_description_becomes_empty_text():
    pr = fetch_pull_request(LINK, fake_client(pr_json(body=None, changed_files=0)))

    assert pr.description == ""


@pytest.mark.parametrize("count", [100, 101, 250])
def test_reads_every_page_of_files(count):
    files = [file_json(f"file_{number}.py") for number in range(count)]

    pr = fetch_pull_request(LINK, fake_client(pr_json(changed_files=count), files))

    assert [file.path for file in pr.files] == [file["filename"] for file in files]


def test_lists_files_without_a_diff_as_skipped():
    too_big = file_json("big.py", changes=90000)
    del too_big["patch"]
    renamed = file_json("new_name.py", status="renamed", changes=0)
    del renamed["patch"]
    files = [file_json("ok.py"), too_big, renamed]

    pr = fetch_pull_request(LINK, fake_client(pr_json(changed_files=3), files))

    assert [file.path for file in pr.files] == ["ok.py"]
    assert pr.skipped == ("big.py",)


def test_counts_files_that_github_did_not_list():
    pr = fetch_pull_request(LINK, fake_client(pr_json(changed_files=5), [file_json("a.py")]))

    assert pr.unlisted_files == 4


def test_refuses_a_private_repo():
    private = pr_json(base={"repo": {"private": True}})

    with pytest.raises(GitHubError, match="private"):
        fetch_pull_request(LINK, fake_client(private))


def test_retries_a_temporary_failure_with_longer_waits(waits):
    client = scripted_client(
        [
            httpx.Response(502),
            httpx.ConnectTimeout("slow"),
            httpx.Response(200, json=pr_json()),
            httpx.Response(200, json=[file_json("a.py")]),
        ]
    )

    assert fetch_pull_request(LINK, client).title == "Fix login"
    assert waits == [1, 2]


@pytest.mark.parametrize(
    ("failure", "cause"),
    [(httpx.Response(503), "503"), (httpx.ConnectError("bad certificate"), "bad certificate")],
)
def test_gives_up_after_the_last_try_and_names_the_cause(failure, cause, waits):
    with pytest.raises(GitHubError, match=f"after 4 tries.*{cause}"):
        fetch_pull_request(LINK, scripted_client([failure] * 4))
    assert waits == [1, 2, 4]


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (httpx.Response(404), "not found"),
        (httpx.Response(401), "GITHUB_TOKEN"),
        (httpx.Response(429), "limit"),
        (httpx.Response(403, headers={"x-ratelimit-remaining": "0"}), "limit"),
        (httpx.Response(403), "403"),
    ],
)
def test_explains_a_permanent_failure_without_retrying(reply, message, waits):
    with pytest.raises(GitHubError, match=message):
        fetch_pull_request(LINK, scripted_client([reply]))
    assert waits == []


def test_sends_the_token_only_when_it_is_set(monkeypatch):
    assert "Authorization" not in github.make_client().headers

    monkeypatch.setenv("GITHUB_TOKEN", "secret")

    assert github.make_client().headers["Authorization"] == "Bearer secret"
