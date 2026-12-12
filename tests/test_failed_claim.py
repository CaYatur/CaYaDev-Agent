from tilvar.agent import failed_write_note


def test_note_when_failed_download_claimed_success():
    produced = [{"role": "tool", "name": "download_file", "content": "Hata: indirilemedi (HTTP 404).", "_tool_error": True}]
    note = failed_write_note("Görselleri yeniledim.", produced)
    assert note and "download_file" in note and "404" in note


def test_no_note_when_answer_mentions_failure_or_no_failure():
    produced = [{"role": "tool", "name": "download_file", "content": "Hata: indirilemedi.", "_tool_error": True}]
    assert failed_write_note("Görsel indirilemedi, hata oluştu.", produced) is None
    ok = [{"role": "tool", "name": "download_file", "content": "İndirildi ve kaydedildi: a.png"}]
    assert failed_write_note("Görselleri indirdim.", ok) is None
    assert failed_write_note("Dosyayı bulamadım.", produced) is None
