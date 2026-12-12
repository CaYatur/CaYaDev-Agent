import sys
from pathlib import Path

from tilvar.config import McpServerConfig
from tilvar.mcp_manager import McpManager
from tilvar.tools import ToolContext, ToolRegistry

ROOT = Path(__file__).resolve().parent.parent


async def test_mcp_stdio_example_server():
    reg = ToolRegistry()
    mgr = McpManager(reg)
    await mgr.start([McpServerConfig(name="ornek", command=sys.executable,
                                     args=[str(ROOT / "examples" / "mcp_example_server.py")], sensitive=False, timeout=30)])
    try:
        assert "ornek__selamla" in reg.mcp_tools, mgr.status()
        t = reg.mcp_tools["ornek__selamla"]
        assert t.sensitive is False and t.parameters["properties"]["isim"]
        res = await t.run({"isim": "Çağan"}, ToolContext(principal=None, config=None))
        assert "Merhaba Çağan" in res.content and not res.is_error
    finally:
        await mgr.stop()
    assert reg.mcp_tools == {}


async def test_mcp_bad_server_does_not_crash():
    reg = ToolRegistry()
    mgr = McpManager(reg)
    await mgr.start([McpServerConfig(name="bozuk", command="olmayan-komut-xyz", timeout=5)])
    assert "hata" in mgr.status()["bozuk"]["status"] and reg.mcp_tools == {}
    await mgr.stop()
