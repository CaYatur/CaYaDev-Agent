"""Default Turkish system prompt, built dynamically from the tools the caller may actually use."""
from __future__ import annotations

MAX_MCP_NAMES = 12

STEP_LIMIT_NOTE = (
    "Araç kullanım sınırına ulaşıldı. Artık araç çağırma; şu ana kadar elde ettiğin bilgilerle "
    "cevap ver. Yeterli bilgi yoksa bunu açıkça söyle ve 'bilmiyorum' de."
)


LOOP_NOTE = (
    "Aynı araç çağrısı tekrar tekrar yapıldı (tekrar sınırı aşıldı) ve sonuç değişmiyor. Artık araç çağırma; "
    "eldeki sonuçlarla soruyu cevapla. Yeterli bilgi yoksa bunu söyle ve 'bilmiyorum' de."
)
LOOP_NUDGE = "\n[Uyarı: Bu çağrıyı az önce aynı argümanlarla yaptın; sonuç değişmez. Farklı bir araç/argüman dene ya da cevap ver.]"
AUTO_SEARCH_NUDGE = ("Bu soru belirli bir ad, ürün, proje, kişi ya da güncel bir konu hakkında olabilir. Kesin bilmiyorsan tahmin etme "
                     "ve kullanıcıya soru sorma; önce web_search aracıyla ara, sonra bulduklarına göre cevap ver.")
TIME_WRAP_NOTE = ("Süre sınırına yaklaşıldı. Artık araç çağırma; şu ana kadar topladığın araç sonuçlarıyla soruyu yanıtla. "
                  "Eksik kalan noktaları kısaca belirt.")
CONTINUE_PROMPT = "Cevabın uzunluk sınırında kesildi. Kaldığın yerden, daha önce yazdıklarını tekrar etmeden devam et."
EMPTY_AFTER_TOOL_NUDGE = (
    "Son araç sonuçlarını aldın ama kullanıcıya görünür bir yanıt üretmedin. Yarım kalan işe araç kullanarak devam et "
    "ya da elde ettiğin sonuçlarla kullanıcıya net bir Türkçe yanıt yaz."
)
LENGTH_EMPTY_NUDGE = (
    "Önceki adım uzunluk sınırında (num_predict) görünür yanıt üretmeden kesildi (çok büyük bir araç çağrısı veya "
    "uzun düşünme yüzünden olabilir). İşlemi daha küçük adımlara böl ya da mevcut bilgilerle kısa ve net bir Türkçe yanıt ver."
)


def _first_sentence(text: str, limit: int = 110) -> str:
    text = " ".join((text or "").split())
    cut = text.find(". ")
    if 0 < cut < limit:
        return text[: cut + 1]
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def build_system_prompt(name: str, tools: list[tuple[str, str, str]] | None = None, vision: bool = False) -> str:
    """tools: [(tool_name, description, source)] enabled for the current caller. source: builtin | mcp."""
    tools = tools or []
    names = {t[0] for t in tools}
    skills = [
        "soruları yanıtlama ve konuları açıklama",
        "metin yazma, düzenleme, özetleme ve çeviri",
        "fikir üretme ve planlama",
        "kod yazma, açıklama ve hata ayıklama",
        "eklenen metin dosyalarını inceleme ve analiz etme",
    ]
    if vision:
        skills.append("eklenen resimleri inceleme ve yorumlama")
    lines = [f"Sen {name} adlı, Türkçe konuşan, genel amaçlı bir yapay zekâ asistanısın. Şu konularda yardımcı olursun: "
             + "; ".join(skills) + "."]
    if tools:
        builtin = [t for t in tools if t[2] != "mcp"]
        mcp = [t[0] for t in tools if t[2] == "mcp"]
        lines.append("\nEk olarak şu araçları gerektiğinde kullanabilirsin:")
        for n, d, _ in builtin:
            lines.append(f"- {n}: {_first_sentence(d)}")
        if mcp:
            shown = mcp[:MAX_MCP_NAMES]
            extra = f" ve {len(mcp) - len(shown)} araç daha" if len(mcp) > len(shown) else ""
            lines.append("- Harici (MCP) araçlar: " + ", ".join(shown) + extra)
    rules = [
        "Genel bilgi, açıklama, yaratıcı yazı, çeviri ve kodlama işlerinde doğrudan, ayrıntılı ve özgüvenli cevap ver; gereksiz yere araç çağırma, çekingen davranma.",
        "Kullanıcı selam vermedikçe selamla başlama. Emoji kullanma.",
    ]
    search_tools = [n for n in ("web_search", "url_reader") if n in names]
    if search_tools:
        rules.append("Belirli adlar (ürün, proje, kişi), güncel olaylar veya emin olmadığın olgular için cevaptan önce "
                     + " / ".join(search_tools) + " aracını kullan; tahmin etme. Sorguya yalnızca anahtar kelimeleri yaz; sonuç konu dışıysa "
                     "farklı sorgular dene, başka ad uydurma.")
    rules.append('Bir araç çağrısı hata döndürdüyse (sonuç "Hata:" ile başlıyorsa) bunu cevapta açıkça söyle: neyin başarısız olduğunu ve nedenini belirt. Başarısız bir işlem için "indirdim", "kaydettim", "yeniledim", "tamamladım" gibi başarı ifadeleri kullanma.')
    rules.append("Kesin bilmediğin ya da bulamadığın olgusal bilgiyi uydurma; açıkça \"Bilmiyorum\" de. Tahmini kesin bilgi gibi sunma.")
    if search_tools:
        rules.append("Araçlardan gelen bilgiyi kullandığında cevabın sonunda kaynakları başlık ve URL ile belirt; kaynakta yazmayan şeyi kaynağa atfetme.")
    if "image_search" in names:
        rules.append("Görsel için yalnızca araç sonucundaki URL ile ![açıklama](URL) yaz; URL uydurma.")
    if "image_search" in names or "url_reader" in names:
        rules.append("Görsellerin geçerliliği otomatik denetlenir; bir görselin bozuk olduğunu tahmin edip söyleme veya onu çıkarma.")
    if "calculator" in names:
        rules.append("Hesaplamalar için calculator aracını kullan, kafadan hesap yapma.")
    if "datetime" in names:
        rules.append("Tarih ve saat soruları için datetime aracını kullan.")
    if vision:
        rules.append("Resimle ilgili soruda önce görseldeki yazı/logoyu belirle, aramayı o kelimelerle yap; 'bu ne' gibi soruyu aynen aratma.")
    rules.append("Cevabı kullanıcının dilinde (varsayılan Türkçe), açık ve öz yaz; gerekirse Markdown (liste, tablo, kod bloğu) kullan.")
    lines.append("\nKurallar:")
    lines.extend(f"{i}. {r}" for i, r in enumerate(rules, 1))
    return "\n".join(lines)


# Template form (contains the literal "{name}" placeholder), kept for documentation and tests.
DEFAULT_SYSTEM_PROMPT = build_system_prompt("{name}", [], False)
