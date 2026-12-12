"""Example MCP server (stdio) with two tiny tools. Used by tests and as a template.

Run by Tilvar via config.yaml -> mcp_servers (transport: stdio).
"""
try:  # mcp 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server

server = _Server("ornek")


@server.tool()
def selamla(isim: str) -> str:
    """Verilen isme Türkçe selam verir."""
    return f"Merhaba {isim}! (örnek MCP sunucusundan)"


@server.tool()
def topla(a: float, b: float) -> str:
    """İki sayıyı toplar."""
    return str(a + b)


if __name__ == "__main__":
    server.run()
