
import base64


UI = {"X-Tilvar-UI": "1"}


import pytest


@pytest.fixture
def vclient(client):
    """Mock model flagged as vision-capable (the chat endpoint rejects images for non-vision models)."""
    for m in client.app.state.tilvar.config.models:
        if m.id == "tilvar-mock":
            m.vision = True
    return client
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def test_upload_and_fetch_attachment(client, tmp_path):
    r = client.post("/ui/api/attachments", headers=UI, files={"file": ("nokta.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["mime"] == "image/png" and d["size"] == len(PNG) and d["name"] == "nokta.png"
    assert (tmp_path / "attachments" / (d["id"] + ".png")).exists()
    g = client.get(d["url"], headers=UI)
    assert g.status_code == 200 and g.content == PNG and g.headers["content-type"].startswith("image/png")


def test_upload_rejects_non_image_and_spoofed_type(client):
    r = client.post("/ui/api/attachments", headers=UI, files={"file": ("a.png", b"not an image at all", "image/png")})
    assert r.status_code == 415


def test_upload_size_limit(client):
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (10 * 1024 * 1024)
    r = client.post("/ui/api/attachments", headers=UI, files={"file": ("big.png", big, "image/png")})
    assert r.status_code == 413


def test_attachments_are_local_only(client, remote_client):
    assert client.post("/ui/api/attachments", files={"file": ("a.png", PNG, "image/png")}).status_code == 403  # missing UI header
    assert remote_client.post("/ui/api/attachments", headers=UI, files={"file": ("a.png", PNG, "image/png")}).status_code == 403
    assert remote_client.get("/ui/api/attachments/" + "0" * 32, headers=UI).status_code == 403


def test_attachment_id_validation(client):
    assert client.get("/ui/api/attachments/..%2F..%2Fconfig", headers=UI).status_code in (403, 404)
    assert client.get("/ui/api/attachments/" + "f" * 32, headers=UI).status_code == 404


def test_chat_with_attachment_id_persists_reference_not_base64(vclient):
    client = vclient
    aid = client.post("/ui/api/attachments", headers=UI, files={"file": ("nokta.png", PNG, "image/png")}).json()["id"]
    with client.stream("POST", "/ui/api/chat", headers=UI, json={"message": "bu ne", "model": "tilvar-mock", "attachment_ids": [aid]}) as r:
        assert r.status_code == 200
        body = "".join(r.iter_text())
    assert '"type": "error"' not in body and '"type":"error"' not in body
    convs = client.get("/ui/api/conversations", headers=UI).json()
    msgs = client.get("/ui/api/conversations/" + convs[0]["id"], headers=UI).json()["messages"]
    att = msgs[0]["meta"]["attachments"][0]
    assert att["id"] == aid and "data_url" not in att and att["url"] == "/ui/api/attachments/" + aid
    # follow-up turn reloads the stored image for history without error
    with client.stream("POST", "/ui/api/chat", headers=UI, json={"message": "tekrar", "model": "tilvar-mock", "conversation_id": convs[0]["id"]}) as r:
        assert r.status_code == 200
        assert "Sunucu hatası" not in "".join(r.iter_text())


def test_chat_with_unknown_attachment_id(vclient):
    client = vclient
    r = client.post("/ui/api/chat", headers=UI, json={"message": "x", "model": "tilvar-mock", "attachment_ids": ["a" * 32]})
    assert r.status_code == 400


def test_inline_image_path_still_works(vclient):
    client = vclient
    url = "data:image/png;base64," + base64.b64encode(PNG).decode()
    with client.stream("POST", "/ui/api/chat", headers=UI, json={"message": "bu ne", "model": "tilvar-mock", "images": [{"name": "a.png", "data_url": url}]}) as r:
        assert r.status_code == 200
    convs = client.get("/ui/api/conversations", headers=UI).json()
    msgs = client.get("/ui/api/conversations/" + convs[0]["id"], headers=UI).json()["messages"]
    assert msgs[0]["meta"]["attachments"][0]["data_url"] == url
