import base64
import io

from PIL import Image

from tilvar.agent import AgentRequest
from tilvar.config import ModelConfig
from tilvar.tools.view_image import ViewImageTool, prepare_image

from .test_agent import call, collect, make_agent


def png(path, size=(1600, 900), color=(200, 30, 30)):
    Image.new("RGB", size, color).save(path, "PNG")
    return path


def vision_agent(tmp_path, turns):
    agent, be = make_agent(tmp_path, turns)
    agent.config.models.append(ModelConfig(id="mock-vision", endpoint="mock", model="mock-vision"))
    return agent, be


def names(req):
    return [t["function"]["name"] for t in req.get("tools") or []]


async def test_view_image_only_offered_to_vision_models(tmp_path):
    agent, be = vision_agent(tmp_path, [{"content": "a"}, {"content": "b"}])
    await collect(agent, AgentRequest(messages=[{"role": "user", "content": "CaYaDev projesi hakkında bilgi ver"}]))
    assert "view_image" not in names(be.requests[0])
    await collect(agent, AgentRequest(model="mock-vision", messages=[{"role": "user", "content": "CaYaDev projesi hakkında bilgi ver"}]))
    assert "view_image" in names(be.requests[1])


async def test_project_image_attached_then_placeholder(tmp_path):
    proj = tmp_path.parent / (tmp_path.name + "_proj")
    proj.mkdir()
    png(proj / "logo.png")
    agent, be = vision_agent(tmp_path, [
        {"tool_calls": [call("view_image", {"path": "logo.png"})]},
        {"tool_calls": [call("datetime", {})]},
        {"content": "Kırmızı bir logo."},
    ])
    evs = await collect(agent, AgentRequest(model="mock-vision", project_dir=str(proj), project_local=True,
                                            messages=[{"role": "user", "content": "logo.png ne gösteriyor?"}]))
    res = [e for e in evs if e["type"] == "tool_result" and e["name"] == "view_image"][0]
    assert not res["is_error"] and res["thumb"].startswith("data:image/jpeg;base64,")
    second = be.requests[1]["messages"]
    imgs = [m for m in second if isinstance(m.get("content"), list) and any(p.get("type") == "image_url" for p in m["content"])]
    assert len(imgs) == 1
    url = [p for p in imgs[0]["content"] if p.get("type") == "image_url"][0]["image_url"]["url"]
    im = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
    assert max(im.size) <= 1024
    third = be.requests[2]["messages"]
    assert not any(isinstance(m.get("content"), list) and any(p.get("type") == "image_url" for p in m["content"]) for m in third)
    assert any("yer tutucu" in (m.get("content") or "") for m in third if isinstance(m.get("content"), str))
    final = evs[-1]
    assert final["type"] == "final"
    assert not any(m.get("_viewed") for m in final["new_messages"])
    assert "data:image" not in str([m.get("content") for m in final["new_messages"]])


async def test_project_path_rules_and_types(tmp_path):
    proj = tmp_path.parent / (tmp_path.name + "_proj")
    proj.mkdir()
    (proj / "a.txt").write_text("x")
    png(tmp_path / "outside.png")
    tool = ViewImageTool()
    from tilvar.tools.base import ToolContext
    agent, _ = make_agent(tmp_path, [])
    ctx = ToolContext(principal=None, config=agent.config, services={"project_dir": str(proj)})
    for args in ({"path": "../outside.png"}, {"path": "a.txt"}, {"path": "yok.png"}):
        r = await tool.run(args, ctx)
        assert r.is_error, args
    r = await tool.run({"path": "a.png"}, ToolContext(principal=None, config=agent.config, services={}))
    assert r.is_error and "proje klasörü" in r.content
    (proj / ".env.png").write_bytes((proj / "a.txt").read_bytes())
    r = await tool.run({"path": ".env.png"}, ctx)
    assert r.is_error


async def test_url_rejects_private_and_non_image(tmp_path):
    agent, _ = make_agent(tmp_path, [])
    from tilvar.tools.base import ToolContext
    tool = ViewImageTool()
    ctx = ToolContext(principal=None, config=agent.config, services={})
    for u in ("http://127.0.0.1/x.png", "file:///etc/passwd", "http://localhost:8800/a.png"):
        r = await tool.run({"url": u}, ctx)
        assert r.is_error, u


def test_prepare_downscales():
    buf = io.BytesIO()
    Image.new("RGB", (3000, 1500), (0, 0, 255)).save(buf, "JPEG")
    data, thumb, size = prepare_image(buf.getvalue())
    assert size == (3000, 1500)
    im = Image.open(io.BytesIO(base64.b64decode(data.split(",", 1)[1])))
    assert max(im.size) == 1024
    th = Image.open(io.BytesIO(base64.b64decode(thumb.split(",", 1)[1])))
    assert max(th.size) <= 240
