from tilvar.tools.ssrf import SSRFError, resolve_public
from tilvar.tools.web_search import parse_ddg_html

SAMPLE = """
<div class="result"><a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Ftr.wikipedia.org%2Fwiki%2FAnkara&amp;rut=x">Ankara - <b>Vikipedi</b></a>
<a class="result__snippet" href="#">Ankara, Türkiye'nin <b>başkenti</b>.</a></div>
<div class="result"><a rel="nofollow" class="result__a" href="https://www.ankara.bel.tr/">Ankara Büyükşehir</a>
<a class="result__snippet" href="#">Belediye</a></div>
"""


def test_parse_ddg_html():
    res = parse_ddg_html(SAMPLE, 5)
    assert res[0] == {"title": "Ankara - Vikipedi", "url": "https://tr.wikipedia.org/wiki/Ankara",
                      "snippet": "Ankara, Türkiye'nin başkenti."}
    assert res[1]["url"] == "https://www.ankara.bel.tr/"
    assert len(parse_ddg_html(SAMPLE, 1)) == 1


async def test_allow_networks_escape_hatch():
    async def fake(host):
        return ["198.18.1.2"]
    try:
        await resolve_public("x.example", 443, fake)
        raise AssertionError("should block")
    except SSRFError:
        pass
    assert await resolve_public("x.example", 443, fake, ["198.18.0.0/15"]) == ["198.18.1.2"]
