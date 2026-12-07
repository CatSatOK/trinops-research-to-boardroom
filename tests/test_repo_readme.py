"""The front page and the files around it: every part listed with its commands, every link working, the
sample it quotes found word for word in the real output, and what it claims about the code true of the code.

The front page is what a partner reads and what their technical person checks first. A broken link, a part
listed that isn't there, or a quote that differs from the sample it comes from would cost the trust the rest
of the repository earns.
"""
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
README = REPO / "README.md"
SECURITY = REPO / "SECURITY.md"
CONTRIBUTING = REPO / "CONTRIBUTING.md"
FRONT = (README, SECURITY, CONTRIBUTING)
SUPPORT = ("No support is offered, and issues and pull requests are switched off. For a set-up, or a version "
           "built around your own method, files and look: [trinops.io](https://trinops.io), hello@trinops.io.")
# The tools whose code stays with Trinops: shown in the gallery, never offered for install here.
PRIVATE = ("digital-twin", "house-style", "daily-digest", "strategy-toolkit")
PLUGINS = sorted(p.parent.parent for p in (REPO / "plugins").glob("*/.claude-plugin/plugin.json"))
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)\)")
# The dashes the house style rules out: em and en dashes, and a hyphen with a space each side.
DASHES = re.compile("[\u2014\u2013]|(?<=\\S) - (?=\\S)")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕]")


def read(path):
    return path.read_text(encoding="utf-8")


def prose(text):
    """The text outside fenced code blocks and inline code."""
    outside = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", outside)


def first_screen(text):
    """Everything before the second heading of level two: what a reader sees before scrolling far."""
    parts = re.split(r"^## ", text, flags=re.M)
    return "## ".join(parts[:2])


def quoted(text):
    """Each block quote in the text, as its lines, the quote marks taken off and blank lines dropped."""
    blocks, current = [], []
    for line in text.splitlines() + [""]:
        if line.startswith(">"):
            current.append(line[1:].strip())
        elif current:
            blocks.append([part for part in current if part])
            current = []
    return blocks


@pytest.mark.parametrize("path", FRONT, ids=lambda p: p.name)
def test_every_link_in_the_front_files_resolves(path):
    for target in LINK.findall(read(path)):
        if re.match(r"(https|mailto):", target):
            continue
        assert not target.startswith("http:"), f"{path.name}: {target} is not https"
        local = (path.parent / target.split("#")[0]).resolve()
        assert local.exists(), f"{path.name}: {target} does not exist"
        assert REPO in local.parents or local == REPO, f"{path.name}: {target} leaves the repository"


@pytest.mark.parametrize("path", FRONT, ids=lambda p: p.name)
def test_the_front_files_use_no_dashes_and_no_emoji(path):
    text = prose(read(path))
    for number, line in enumerate(text.splitlines(), 1):
        assert not DASHES.search(line), f"{path.name}: a dash in {line[:60]!r}"
        assert not EMOJI.search(line), f"{path.name}: an emoji in {line[:60]!r}"


def test_the_front_page_opens_with_its_outcome_and_at_most_two_badges():
    text = read(README)
    head = text.split("\n## ", 1)[0]
    assert len(re.findall(r"!\[", head)) <= 2
    assert re.search(r"^\*\*[^*]{40,300}\*\*", head, re.M), "no outcome in bold under the title"


# The notice every page that shows the story carries, in Trinops' own words, kept exactly and said once.
NOTICE = (
    "Stanwold Advisory, Harnmoor Energy, their people and their sites are made up, to keep real clients "
    "private. Any likeness to a real firm is chance. The public facts are real and each one is sourced "
    "(Ofgem, NESO, the government's energy statistics)."
)
GALLERY = REPO / "gallery"
GALLERY_PAGES = sorted(GALLERY.glob("*.md"))
STORY_PAGES = ([README, REPO / "examples" / "story" / "README.md"] + [p / "examples" / "README.md" for p in PLUGINS]
               + GALLERY_PAGES)
# A second, older note saying the firms are made up, which the notice replaces.
OLD_NOTE = re.compile(r"(Stanwold|Harnmoor|compan(y|ies)|firms)\b[^.]*\b(are|is) (invented|made up)\b", re.I)


def page_top(path, text):
    """Where the notice belongs: the front page's story section, or a page's opening before its first heading."""
    if path == README:
        return text.split("\n## The story\n", 1)[1].split("\n## ", 1)[0]
    return text.split("\n## ", 1)[0]


@pytest.mark.parametrize("path", STORY_PAGES, ids=lambda p: p.relative_to(REPO).as_posix())
def test_every_page_that_shows_the_story_says_once_at_its_top_that_the_firms_are_made_up(path):
    text, name = read(path), path.relative_to(REPO).as_posix()
    assert text.count(NOTICE) == 1, f"{name}: the notice is not there exactly once"
    paragraphs = [p.strip() for p in page_top(path, text).split("\n\n") if p.strip() and not p.startswith("# ")]
    assert paragraphs[0].strip("*") == NOTICE, f"{name}: the notice is not the first paragraph at the top"
    rest = text.replace(NOTICE, "")
    old = [line for line in rest.splitlines() if OLD_NOTE.search(line)]
    assert not old, f"{name}: a second note says the firms are made up: {old[0][:80]!r}"


def test_the_first_screen_shows_real_output_quoted_word_for_word():
    screen = first_screen(read(README))
    memo = re.sub(r"\s+", " ", read(REPO / "examples" / "story" / "memo.md"))
    review = re.sub(r"\s+", " ", read(REPO / "plugins" / "red-team" / "examples" / "memo-review.md"))
    quotes = quoted(screen)
    assert len(quotes) >= 2, "the before and after is not on the first screen"
    before, after = " ".join(quotes[0]), quotes[1]
    assert before in memo, "the memo's words on the front page differ from the memo"
    for line in after:
        line = re.sub(r"^\*\*(Must fix \d+\. |Suggested words:\*\* )?", "", line).replace("**", "")
        for piece in re.split(r"\s*\[\.\.\.\]\s*", line):
            if piece.strip():
                assert piece.strip() in review, f"not in the red team's list: {piece[:60]!r}"


@pytest.mark.parametrize("folder", PLUGINS, ids=lambda p: p.name)
def test_each_plugin_is_listed_with_its_folder_its_commands_and_its_install_line(folder):
    text = read(README)
    assert f"](plugins/{folder.name}/)" in text, f"{folder.name} is not linked from the front page"
    for skill in sorted((folder / "skills").glob("*/SKILL.md")):
        assert f"`/{folder.name}:{skill.parent.name}`" in text, f"{folder.name}:{skill.parent.name} not on the front page"
    assert f"{folder.name}@trinops" in text


CASE_STUDY = "https://trinops.io/case-studies/research-to-boardroom"


def test_the_opening_says_the_two_tools_are_part_of_a_bigger_set_and_links_the_case_study():
    head = read(README).split("\n## ", 1)[0]
    assert f"]({CASE_STUDY})" in head, "the opening does not link the case study"
    assert "for consultants" not in head, "the opening narrows the tools to consultants"
    assert "Why these two together" in head, "the opening does not say why the two are together"


def test_the_guardrails_are_listed_as_a_folder_to_copy():
    text = read(README)
    assert "](claude-code-guardrails/)" in text
    assert ".claude/" in text


def test_no_part_is_listed_that_is_not_there():
    listed = set(re.findall(r"\]\(plugins/([a-z-]+)/\)", read(README)))
    assert listed == {p.name for p in PLUGINS}


def test_the_install_lines_are_the_marketplace_ones():
    text = read(README)
    assert "/plugin marketplace add CatSatOK/trinops-research-to-boardroom" in text
    assert re.findall(r"/plugin install ([a-z-]+)@trinops\b", text) == ["red-team"]


def test_the_front_page_says_how_it_is_tested_and_who_built_it():
    text = read(README)
    assert "python -m pytest -q" in text or "python3 -m pytest -q" in text
    assert "](tools/sanitise/)" in text
    assert "https://trinops.io" in text
    assert "hello@trinops.io" in text


def test_no_plugin_runs_anything_by_itself():
    # The front page says installing a plugin adds skills and their scripts, nothing that runs on its own.
    for folder in PLUGINS:
        for runs_alone in ("hooks", "hooks.json", ".mcp.json", "bin", ".lsp.json"):
            assert not (folder / runs_alone).exists(), f"{folder.name}/{runs_alone}"
        manifest = read(folder / ".claude-plugin" / "plugin.json")
        for key in ('"hooks"', '"mcpServers"', '"lspServers"'):
            assert key not in manifest, f"{folder.name} declares {key}"


def test_no_script_reaches_the_network():
    # The front page says the scripts make no network calls.
    reaching = []
    for script in sorted(REPO.glob("plugins/*/scripts/*.py")):
        code = read(script)
        if re.search(r"^\s*(import|from)\s+(urllib\.request|http\.client|socket|ssl|ftplib|smtplib|requests)\b",
                     code, re.M) or re.search(r"[\"']push[\"']", code):
            reaching.append(script.relative_to(REPO).as_posix())
    assert reaching == []


def test_security_says_where_to_report_and_what_the_tools_can_reach():
    text = read(SECURITY)
    assert "hello@trinops.io" in text
    for subject in ("Gmail", "network", "hooks"):
        assert subject in text, f"SECURITY.md says nothing about {subject}"


def test_contributing_says_how_to_turn_the_scan_on():
    text = read(CONTRIBUTING)
    assert "git config core.hooksPath .githooks" in text
    assert "](tools/sanitise/)" in text


@pytest.mark.parametrize("path", (README, CONTRIBUTING), ids=lambda p: p.name)
def test_the_front_page_and_contributing_say_no_support_is_offered(path):
    assert SUPPORT in read(path)


def test_the_front_page_links_each_gallery_page():
    text = read(README)
    for page in GALLERY_PAGES:
        if page.name != "README.md":
            assert f"](gallery/{page.name})" in text, f"the front page does not link gallery/{page.name}"
    assert {p.stem for p in GALLERY_PAGES} == {"README", *PRIVATE}


@pytest.mark.parametrize("path", GALLERY_PAGES, ids=lambda p: p.name)
def test_each_gallery_page_ends_with_where_to_get_the_tool(path):
    last = read(path).strip().splitlines()[-1]
    assert "set-up fitted to your own method, files and look" in last and "https://trinops.io" in last


@pytest.mark.parametrize("path", GALLERY_PAGES, ids=lambda p: p.name)
def test_every_link_in_the_gallery_resolves(path):
    for target in LINK.findall(read(path)):
        if re.match(r"(https|mailto):", target):
            continue
        local = (path.parent / target.split("#")[0]).resolve()
        assert local.exists(), f"{path.name}: {target} does not exist"


def test_the_gallery_holds_no_code_of_the_private_tools():
    found = [p.relative_to(REPO).as_posix() for p in GALLERY.rglob("*") if p.is_file()
             and (p.suffix in {".py", ".json", ".potx", ".dotx", ".pptx", ".docx", ".xlsx"} or p.name == "SKILL.md")]
    assert found == []
    assert not any(p.name == "sheets" for p in REPO.rglob("*") if p.is_dir() and ".git" not in p.parts)


def test_no_page_offers_to_install_a_private_tool():
    pages = [p for p in REPO.rglob("*.md") if ".git" not in p.parts]
    offering = []
    for page in pages:
        text = read(page)
        for tool in PRIVATE:
            if re.search(rf"\b{tool}@trinops|/{tool}:[a-z]", text):
                offering.append(f"{page.relative_to(REPO).as_posix()}: {tool}")
    assert offering == []
