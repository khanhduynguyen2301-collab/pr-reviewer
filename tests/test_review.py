"""Tests for review.py. GitHub and the model are both faked."""

import pytest

import review
from reviewer.github import ChangedFile, GitHubError, PullRequest
from reviewer.llm import ModelError, Reply

LINK = "https://github.com/octo/demo/pull/7"


def make_pr(files=(), skipped=(), unlisted_files=0):
    return PullRequest(
        owner="octo",
        repo="demo",
        number=7,
        title="Fix login",
        description="Handles unknown emails",
        files=tuple(files),
        skipped=tuple(skipped),
        unlisted_files=unlisted_files,
    )


def make_file(path, patch="+x = 1"):
    return ChangedFile(path=path, status="modified", patch=patch)


@pytest.fixture
def prompts(monkeypatch):
    """Replace the model, and record every prompt it is given."""
    sent = []

    def fake_generate(prompt):
        sent.append(prompt)
        return Reply(text="NO BUGS.", tool_calls=(), steps=(), input_tokens=0)

    monkeypatch.setattr(review, "generate", fake_generate)
    return sent


def use_pr(monkeypatch, pr):
    monkeypatch.setattr(review, "fetch_pull_request", lambda link: pr)


def test_prompt_holds_the_title_description_and_every_diff():
    files = [make_file("a.py", "+first"), make_file("b.py", "+second")]

    prompt = review.build_prompt(make_pr(), files)

    for text in ["Fix login", "Handles unknown emails", "a.py", "+first", "b.py", "+second"]:
        assert text in prompt


def test_leaves_out_whole_files_that_do_not_fit():
    files = [make_file("a.py", "x" * 60), make_file("big.py", "x" * 90), make_file("c.py", "x" * 40)]

    included, left_out = review.choose_files(files, max_chars=100)

    assert [file.path for file in included] == ["a.py", "c.py"]
    assert left_out == ["big.py"]


def test_prints_the_review(monkeypatch, capsys, prompts):
    use_pr(monkeypatch, make_pr([make_file("a.py")]))

    assert review.main([LINK]) == 0

    output = capsys.readouterr().out
    assert "octo/demo#7: Fix login" in output
    assert "NO BUGS." in output
    assert "Not reviewed" not in output
    assert len(prompts) == 1


def test_names_every_file_that_was_not_reviewed(monkeypatch, capsys, prompts):
    big = make_file("big.py", "x" * (review.MAX_DIFF_CHARS + 1))
    use_pr(monkeypatch, make_pr([make_file("a.py"), big], skipped=["logo.png"], unlisted_files=3))

    review.main([LINK])

    output = capsys.readouterr().out
    assert "- big.py (too big)" in output
    assert "- logo.png (GitHub gave no diff)" in output
    assert "- 3 more files that GitHub did not list" in output


def test_does_not_call_the_model_when_there_is_nothing_to_review(monkeypatch, capsys, prompts):
    use_pr(monkeypatch, make_pr(skipped=["logo.png"]))

    assert review.main([LINK]) == 0

    output = capsys.readouterr().out
    assert "Nothing to review" in output
    assert "logo.png" in output
    assert prompts == []


@pytest.mark.parametrize("error", [ValueError("Not a GitHub PR link"), GitHubError("PR not found")])
def test_shows_a_short_message_when_the_pr_cannot_be_fetched(monkeypatch, capsys, prompts, error):
    def fail(link):
        raise error

    monkeypatch.setattr(review, "fetch_pull_request", fail)

    assert review.main([LINK]) == 1
    assert str(error) in capsys.readouterr().err
    assert prompts == []


def test_shows_a_short_message_when_the_model_does_not_finish(monkeypatch, capsys):
    def fail(prompt):
        raise ModelError("The model did not finish")

    use_pr(monkeypatch, make_pr([make_file("a.py")]))
    monkeypatch.setattr(review, "generate", fail)

    assert review.main([LINK]) == 1
    assert "did not finish" in capsys.readouterr().err


@pytest.mark.parametrize("arguments", [[], ["one", "two"]])
def test_explains_how_to_use_it(arguments, capsys):
    assert review.main(arguments) == 2
    assert "python review.py <PR link>" in capsys.readouterr().err
