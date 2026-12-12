## CaYaDev Agent {{VERSION}}

Ollama ile çalışan, araçlarını kendi çalıştıran yerel yapay zekâ ajanı. Artık Windows masaüstü uygulaması olarak da kurulabiliyor.

### Öne çıkanlar
- Windows masaüstü uygulaması: kendi penceresinde açılır, sunucuyu kendisi başlatır ve kapatır.
- Yeni araçlar: `view_image` (resmi görme), `download_file` (her türden dosya indirme), `run_command` (proje klasöründe komut çalıştırma; her komut için onay kartı, sohbet başına "Komutlar" ayarı).
- Yeni kaynaklar görünümü: kapalı tek satır, açınca kullanılan kaynaklar ve "Diğer sonuçlar".
- Araç çağrıları arasındaki ara cevap metinleri korunur; Durdur ile kesilen cevap o ana kadarki işleriyle "Durduruldu" etiketiyle kalır.
- `run_command` komutları proje klasöründe çalışır, onay kartında "Klasör: ..." görünür.
- Görseller kaldırılmaz (yüklenemezse yedek kutu), bağlam sıkıştırma notu, takılma ve boşta kalma işleme iyileştirmeleri.
- Botlar, görevler paneli, mesaj düzenleme, arka planda devam eden cevaplar.

### İndirme
- **CaYaDev-Agent-Setup-{{VERSION}}.exe**: Windows kurulum dosyası (yönetici izni gerekmez, kullanıcıya kurulur).
- **CaYaDev-Agent-Portable-{{VERSION}}.zip**: Kurulumsuz sürüm; klasörü açıp `CaYaDev Agent.exe` çalıştırın.

### Gereksinimler
- Windows 10/11 (64 bit), Microsoft Edge WebView2 Runtime (Windows 11'de hazır gelir)
- [Ollama](https://ollama.com/download) ve en az bir model (ör. `ollama pull qwen3.5:4b`)

### Notlar
- Kurulum dosyası dijital olarak imzalı değildir. Windows SmartScreen "Windows bilgisayarınızı korudu" uyarısı gösterebilir: **Ek bilgi > Yine de çalıştır**.
- Veriler ve ayarlar: `%LOCALAPPDATA%\CaYaDev Agent` (kaldırınca silinmez).
- Uygulama varsayılan olarak `127.0.0.1:8810` adresinde çalışır; port doluysa boş bir port seçer.

![CaYaDev Agent](https://raw.githubusercontent.com/CaYatur/CaYaDev-Agent/main/docs/screenshots/01-start.png)

---
**English:** Local AI agent for Ollama with server-side tools (web search, URL reader, files, MCP), bots and an OpenAI-compatible API. Download the Setup .exe (per-user, no admin) or the portable zip. Requires Ollama. The installer is unsigned, so SmartScreen may warn: More info > Run anyway.
