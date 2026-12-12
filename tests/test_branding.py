import re
from pathlib import Path

UI = {"X-Tilvar-UI": "1"}
STATIC = Path(__file__).resolve().parent.parent / "tilvar" / "static"
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\u2190-\u21FF\u2713\u2717\u25B6\u25B8\uFE0F]")


def test_default_app_name_and_page_injection(client):
    assert client.get("/ui/api/app", headers=UI).json()["name"] == "CaYaDev Agent"
    html = client.get("/").text
    assert "<title>CaYaDev Agent</title>" in html and "{{APP_NAME}}" not in html
    assert "Tilvar</title>" not in html


def test_app_name_configurable(client, app):
    r = client.put("/ui/api/settings/app", headers=UI, json={"name": "Deneme Adı", "tagline": "alt"})
    assert r.status_code == 200
    assert "<title>Deneme Adı</title>" in client.get("/").text
    assert client.put("/ui/api/settings/app", headers=UI, json={"name": "  "}).status_code == 400


def test_system_prompt_uses_app_name(app):
    from tilvar.prompts import DEFAULT_SYSTEM_PROMPT
    assert "{name}" in DEFAULT_SYSTEM_PROMPT and "Tilvar" not in DEFAULT_SYSTEM_PROMPT


def test_conversation_preview(client):
    with client.stream("POST", "/ui/api/chat", headers=UI, json={"message": "merhaba", "model": "tilvar-mock"}) as r:
        list(r.iter_lines())
    conv = client.get("/ui/api/conversations", headers=UI).json()[0]
    assert "Merhaba" in conv["preview"]


def test_no_emoji_or_old_name_in_ui_files():
    for f in ("index.html", "app.js", "style.css"):
        text = (STATIC / f).read_text(encoding="utf-8")
        assert not EMOJI.search(text), f
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    visible = re.sub(r"<[^>]+>", " ", html)
    assert "Tilvar" not in visible
    assert (STATIC / "cayadev-logo.svg").exists() and (STATIC / "cayadev-mark.svg").exists()
