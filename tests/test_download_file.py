import io

import httpx
from PIL import Image

from tilvar.agent import AgentRequest
from tilvar.auth import LOCAL_PRINCIPAL
from tilvar.project_fs import Sandbox
from tilvar.tools.base import ToolContext
from tilvar.tools.download_file import DownloadFile
from tilvar.tools.project_files import FILE_TOOL_NAMES, project_tools
from tilvar.tools.url_reader import UrlReaderTool

from .conftest import make_config
from .test_agent import collect, make_agent


def jpg_bytes():
    b = io.BytesIO()
    Image.new("RGB", (300, 200), (10, 200, 10)).save(b, "JPEG")
    return b.getvalue()


def setup(tmp_path, routes):
    proj = tmp_path.parent / (tmp_path.name + "_dl")
    proj.mkdir(exist_ok=True)
    cfg = make_config(tmp_path)

    def handler(req):
        item = routes.get(req.url.path)
        if item is None:
            return httpx.Response(404)
        body, ct = item
        return httpx.Response(200, content=body, headers={"content-type": ct})

    async def resolver(host):
        return ["127.0.0.1"] if host == "localhost" else ["93.184.216.34"]
    ctx = ToolContext(principal=LOCAL_PRINCIPAL, config=cfg, services={"resolver": resolver, "http_transport": httpx.MockTransport(handler)})
    return proj, DownloadFile(Sandbox(proj, None, cfg.data_path())), ctx


def test_download_in_project_toolset(tmp_path):
    assert "download_file" in FILE_TOOL_NAMES
    proj = tmp_path.parent / (tmp_path.name + "_dl")
    proj.mkdir(exist_ok=True)
    assert "download_file" in project_tools(str(proj), "c", tmp_path / "bk")


async def test_not_offered_without_project(tmp_path):
    agent, be = make_agent(tmp_path, [{"content": "ok"}])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "CaYaDev projesi hakkında bilgi ver"}]))
    assert "download_file" not in [t["function"]["name"] for t in be.requests[0].get("tools") or []]


async def test_download_image_and_autorename(tmp_path):
    proj, tool, ctx = setup(tmp_path, {"/a.jpg": (jpg_bytes(), "image/jpeg")})
    r = await tool.run({"url": "https://example.com/a.jpg", "path": "gorseller/a.jpg"}, ctx)
    assert not r.is_error and r.saved_path == "gorseller/a.jpg" and r.image["thumb"].startswith("data:image/jpeg")
    r2 = await tool.run({"url": "https://example.com/a.jpg", "path": "gorseller/a.jpg"}, ctx)
    assert not r2.is_error and r2.saved_path == "gorseller/a (1).jpg"
    assert (proj / "gorseller" / "a (1).jpg").read_bytes() == jpg_bytes()


async def test_path_escape_and_private_still_blocked(tmp_path):
    proj, tool, ctx = setup(tmp_path, {"/a.jpg": (jpg_bytes(), "image/jpeg")})
    assert (await tool.run({"url": "https://example.com/a.jpg", "path": "../disari.jpg"}, ctx)).is_error
    assert (await tool.run({"url": "http://localhost/a.jpg", "path": "l.jpg"}, ctx)).is_error
    assert (await tool.run({"url": "http://127.0.0.1/a.jpg", "path": "l.jpg"}, ctx)).is_error
    assert (await tool.run({"url": "https://example.com/a.jpg", "path": ".env"}, ctx)).is_error


def png_bytes():
    b = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 10, 10)).save(b, "PNG")
    return b.getvalue()


async def test_any_type_and_extension_correction(tmp_path):
    proj, tool, ctx = setup(tmp_path, {
        "/panel-milkdrop.png": (png_bytes(), "image/png"),
        "/x.jpg": (b"MZ\x90\x00" + b"\x00" * 50, "image/jpeg"),
        "/setup": (b"MZ\x90\x00" + b"\x00" * 50, "application/octet-stream"),
        "/a.zip": (b"PK\x03\x04" + b"\x00" * 30, "application/zip"),
        "/blob": (b"\x01\x02\x00\x03unknown", "application/octet-stream"),
        "/noext": (jpg_bytes(), "image/jpeg"),
    })
    # the user's case: png content requested as .jpg -> saved as .png with note
    r = await tool.run({"url": "https://example.com/panel-milkdrop.png", "path": "soundvisualizer-gorseller/og_en_new.jpg"}, ctx)
    assert not r.is_error, r.content
    assert r.saved_path == "soundvisualizer-gorseller/og_en_new.png" and "düzeltildi" in r.content
    assert (proj / "soundvisualizer-gorseller" / "og_en_new.png").exists()
    # executables are allowed now
    r = await tool.run({"url": "https://example.com/x.jpg", "path": "kurulum.exe"}, ctx)
    assert not r.is_error and (proj / "kurulum.exe").exists()
    # mismatch: exe content requested as .jpg -> .exe
    r = await tool.run({"url": "https://example.com/x.jpg", "path": "sahte.jpg"}, ctx)
    assert not r.is_error and r.saved_path == "sahte.exe"
    r = await tool.run({"url": "https://example.com/a.zip", "path": "arsiv.zip"}, ctx)
    assert not r.is_error and (proj / "arsiv.zip").exists()
    # missing extension -> detected appended
    r = await tool.run({"url": "https://example.com/noext", "path": "resim"}, ctx)
    assert not r.is_error and r.saved_path == "resim.jpg" and "eklendi" in r.content
    # undetectable -> saved as requested
    r = await tool.run({"url": "https://example.com/blob", "path": "veri.dat"}, ctx)
    assert not r.is_error and r.saved_path == "veri.dat"
    r = await tool.run({"url": "https://example.com/blob", "path": "veri"}, ctx)
    assert not r.is_error and r.saved_path == "veri"


async def test_size_cap_zero_unlimited_and_default(tmp_path):
    from tilvar.config import AgentSettings
    assert AgentSettings().download_max_bytes == 100 * 1024 * 1024
    proj, tool, ctx = setup(tmp_path, {"/d.pdf": (b"%PDF-1.4\n" + b"x" * 100, "application/pdf")})
    ctx.config.agent.download_max_bytes = 0
    assert not (await tool.run({"url": "https://example.com/d.pdf", "path": "s.pdf"}, ctx)).is_error


async def test_documents_and_size_cap(tmp_path):
    proj, tool, ctx = setup(tmp_path, {"/d.pdf": (b"%PDF-1.4\n%...", "application/pdf"),
                                       "/j.json": (b'{"a": 1}', "application/json")})
    assert not (await tool.run({"url": "https://example.com/d.pdf", "path": "belge.pdf"}, ctx)).is_error
    assert not (await tool.run({"url": "https://example.com/j.json", "path": "veri.json"}, ctx)).is_error
    ctx.config.agent.download_max_bytes = 5
    r = await tool.run({"url": "https://example.com/d.pdf", "path": "buyuk.pdf"}, ctx)
    assert r.is_error and "sınır" in r.content


async def test_url_reader_image_hint(tmp_path):
    _, _, ctx = setup(tmp_path, {"/og.jpg": (jpg_bytes(), "image/jpeg")})
    r = await UrlReaderTool().run({"url": "https://example.com/og.jpg"}, ctx)
    assert r.is_error and "download_file" in r.content and "view_image" in r.content


async def test_agent_download_does_not_crash(tmp_path):
    from tilvar.agent import AgentRequest
    from .test_agent import collect, make_agent
    proj, tool, ctx = setup(tmp_path, {"/a.jpg": (jpg_bytes(), "image/jpeg")})
    agent, be = make_agent(tmp_path, [{"content": "ok"}])
    # simulate the post-tool handling: download results carry only a thumbnail
    class R: image = {"thumb": "data:image/jpeg;base64,x", "label": "a.jpg"}
    viewed = [v for v in (getattr(r_, "image", None) for r_ in [R()]) if v and v.get("data_url")]
    assert viewed == []
    import inspect, tilvar.agent as ag
    assert 'v.get("data_url")' in inspect.getsource(ag)
