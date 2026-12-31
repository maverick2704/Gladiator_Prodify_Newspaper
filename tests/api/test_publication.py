"""Publication HTML stays editorial, offline, scoped, and sourced from report results."""

from copy import deepcopy
from datetime import date
from html.parser import HTMLParser
import re
import sqlite3
from xml.etree import ElementTree

from src.api.newspaper import build
from src.api.publication import metric_value, render_publication
from src.etl.config import DATABASE
from scripts.seed_users import AUTH_DB
from test_api import client, headers

NAMES = {"CXO": "The Executive Weekly", "PM": "The Product Weekly", "DEVOPS": "The Engineering Weekly",
         "SM": "The Sprint Weekly", "TEAM": "The Team Weekly"}
FORBIDDEN = ("Project_data.xlsx", "github_pull_requests.json", "source_row", "repository_id", "work_item_id",
             "<details", "<script", "SELECT ", "Tokens_Copilot!", "github_commits_by_sprint.json")


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []
    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)


def test_export_publication_all_roles_and_editions(client):
    assert client.get("/api/v1/newspaper/export").status_code == 401
    for role, name in NAMES.items():
        auth = headers(client, role)
        team = {"team_id": 1} if role == "SM" else {}
        for edition in ("past", "current", "next"):
            response = client.get("/api/v1/newspaper/export", params={**team, "edition": edition, "sprint_id": 24}, headers=auth)
            assert response.status_code == 200, (role, edition, response.text[:200])
            content = response.text
            assert name in content
            assert "@media print" in content and "size:A4" in content
            assert "<svg " in content or edition == "next"
            assert all(term not in content for term in FORBIDDEN)
            assert "src=\"http" not in content and "<script" not in content
            parser = Tags(); parser.feed(content)
            assert parser.tags.count("h1") == 1
            assert "iframe" not in parser.tags and "details" not in parser.tags
            if edition == "next":
                assert "Recorded plans" in content
                assert "What changed" not in content
            else:
                assert "What changed" in content or "No recorded key measures" in content
        multi = client.get("/api/v1/newspaper/export", params=team, headers=auth)
        assert multi.status_code == 200
        assert multi.text.count('class="masthead"') == 3


def test_export_team_scope_and_sparse_team(client):
    auth = headers(client, "TEAM")
    me = client.get("/api/v1/auth/me", headers=auth).json()
    other = 1 if me["team_id"] != 1 else 2
    assert client.get("/api/v1/newspaper/export", params={"team_id": other}, headers=auth).status_code == 403
    assert me["team_name"] in client.get("/api/v1/newspaper/export?edition=current", headers=auth).text
    with sqlite3.connect(f"file:{AUTH_DB}?mode=ro", uri=True) as db:
        team = db.execute("SELECT username,password FROM users WHERE role='TEAM' ORDER BY user_id DESC LIMIT 1").fetchone()
    login = client.post("/api/v1/auth/login", json={"username": team[0], "password": team[1]})
    cookie = {"Cookie": "prodify_session=" + login.cookies["prodify_session"]}
    sparse = client.get("/api/v1/newspaper/export?edition=past&as_of=2030-01-01", headers=cookie)
    assert sparse.status_code == 200
    assert "No data for this period" in sparse.text
    assert "source_row" not in sparse.text


def test_svg_and_content_escape_database_text():
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        paper = build(db, "DEVOPS", date(2026, 12, 24), date(2026, 12, 24), include_sources=False)
    changed = deepcopy(paper)
    changed["editions"][1]["stories"] = [{"text": "Merged PR #7: <img src=x onerror=alert(1)> & delivery", "sources": [{"file": "Project_data.xlsx", "record": "secret"}]}]
    changed["editions"][1]["charts"][0]["title"] = "<script>alert(1)</script>"
    result = render_publication(changed, edition_name="current", scope="A&B <team>")
    assert "<img src=x" not in result and "<script>alert(1)</script>" not in result
    assert "&lt;img src=x" in result and "A&amp;B &lt;team&gt;" in result
    assert "Project_data.xlsx" not in result and "secret" not in result
    for svg in re.findall(r"<svg\b.*?</svg>", result, flags=re.DOTALL):
        ElementTree.fromstring(svg)


def test_long_copy_missing_values_and_large_numbers():
    with sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        paper = build(db, "CXO", date(2026, 12, 24), date(2026, 12, 24), include_sources=False)
    changed = deepcopy(paper)
    changed["editions"][1]["story"]["headline"] = "Long headline " + "analysis " * 45
    changed["editions"][1]["metrics"][0]["value"] = 123456789
    changed["editions"][1]["stories"][0]["text"] = "Completed: " + "Extremely long work title " * 25
    result = render_publication(changed, edition_name="current")
    assert "123,456,789" in result and "Extremely long work title" in result
    assert "overflow-wrap:anywhere" in result
    assert metric_value(-1234.5, "USD") == "-$1,234.5"
    changed["editions"][1]["metrics"] = []
    assert "No recorded key measures" in render_publication(changed, edition_name="current")
