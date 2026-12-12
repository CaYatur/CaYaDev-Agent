import asyncio
import sys

import pytest

from tilvar.config import BotSettings
from tilvar.toolselect import is_datetime_question, needs_search
from tilvar.tools.web_search import parse_bing
from tilvar import native_dialog

BING = """<ol id="b_results"><li class="b_ad"><h2><a href="https://www.bing.com/aclick?ld=x">Reklam</a></h2></li>
<li class="b_algo" data-id=""><h2><a href="https://www.bing.com/ck/a?!&&p=1&u=a1aHR0cHM6Ly9jYXlhZGV2LmNvbS9wcm9qZWN0L2NheWFkZXYtc291bmQtdmlzdWFsaXplcg&ntb=1">CaYaDev SoundVisualizer – Ücretsiz Müzik Görselleştirici ve VJ</a></h2>
<div class="b_caption"><p class="b_lineclamp2">Ücretsiz müzik görselleştirici.</p></div></li>
<li class="b_algo"><h2><a href="https://cayadev.com/shares/cayadev-visualizer-rehberleri">CaYaDev Visualizer rehberleri</a></h2><div class="b_caption"><p>Rehber</p></div></li></ol>"""


def test_bing_parser_decodes_redirect_and_skips_ads():
    rows = parse_bing(BING, 10)
    assert rows[0]["url"] == "https://cayadev.com/project/cayadev-sound-visualizer"
    assert "SoundVisualizer" in rows[0]["title"] and rows[0]["snippet"].startswith("Ücretsiz")
    assert len(rows) == 2 and all("bing.com" not in r["url"] for r in rows)


def test_datetime_questions_skip_search():
    for q in ["Bugün günlerden ne, saat kaç?", "Saat kaç?", "bugün ayın kaçı"]:
        assert is_datetime_question(q) and needs_search(q) is None
    assert needs_search("CaYaDev soundvisualizer nedir") == "force"
    assert not is_datetime_question("CaYaDev soundvisualizer nedir")


def test_bot_limit_defaults_never_zero():
    assert BotSettings().max_messages_per_task == 100
    assert BotSettings(max_messages_per_task=0).max_messages_per_task == 100
    assert BotSettings(max_messages_per_task=None).max_messages_per_task == 100
    assert BotSettings(max_messages_per_task=7).max_messages_per_task == 7


@pytest.mark.skipif(sys.platform == "win32", reason="non-Windows behaviour")
def test_native_dialog_hidden_off_windows():
    assert native_dialog.available() is False


def test_native_dialog_one_at_a_time(monkeypatch):
    calls = []

    def slow(initial, timeout):
        import time
        calls.append(initial); time.sleep(0.3); return None

    monkeypatch.setattr(native_dialog, "_run_blocking", slow)

    async def main():
        t1 = asyncio.create_task(native_dialog.pick_folder("a"))
        await asyncio.sleep(0.05)
        with pytest.raises(native_dialog.DialogBusy):
            await native_dialog.pick_folder("b")
        assert await t1 is None
    asyncio.run(main())
    assert calls == ["a"]
