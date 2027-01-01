## CaYaDev Agent {{VERSION}}

Yerel yapay zekâ ajanı. Artık CaYaDev'in kendi dil modeli **Tilvar** tek tıkla indirilebiliyor ve harici sunucu gerektirmeden doğrudan uygulamanın içinde çalışıyor; Ollama modelleri de aynı şekilde desteklenmeye devam ediyor.

### Öne çıkanlar
- **Tilvar artık aktif:** Model seçicide, açılış ekranında ve Ayarlar > Modeller'de tek tıkla **"Tilvar modelini indir"** kartı. İndirme düğmesi modeli ve gerekli çalışma paketlerini (CPU PyTorch, safetensors, tokenizers) uygulama veri klasörüne otomatik indirir, SHA-256 ile doğrular ve kurar — Ollama veya terminal komutu gerekmez. İşlemcide yüksek hızda (test makinesinde ~100 token/sn) çalışır, hesap makinesi gibi araçları kendisi çağırabilir.
- **İşin sessizce yarıda kalması düzeltildi:** Model boş döndüğünde veya uzunluk sınırına takıldığında uygulama otomatik olarak devam ister; hâlâ boş kalırsa durma nedenini (uzunluk, adım, döngü veya süre sınırı) Türkçe ve kalıcı not olarak gösterir. Adım sınırına ulaşıldığında uyarı verir.
- **Büyük bağlamda ~25 sn yeniden yükleme giderildi:** Önceden yükleme (`warm_up`) artık `num_ctx` değerini gönderiyor; model aynı bağlam ayarıyla zaten bellekteyse her turda baştan yüklenmiyor.
- **Gerçek bağlam sıkıştırması:** Bağlam göstergesi ve otomatik sıkıştırma artık tahmin yerine gerçek token sayılarını kullanıyor.

### İndirme
- **CaYaDev-Agent-Setup-{{VERSION}}.exe**: Windows kurulum dosyası (yönetici izni gerekmez, kullanıcıya kurulur).
- **CaYaDev-Agent-Portable-{{VERSION}}.zip**: Kurulumsuz sürüm; klasörü açıp `CaYaDev Agent.exe` çalıştırın.

### Gereksinimler
- Windows 10/11 (64 bit), Microsoft Edge WebView2 Runtime (Windows 11'de hazır gelir)
- Yerel **Tilvar** için ek kurulum gerekmez (uygulama içinden tek tıkla indirilir); diğer modeller için isteğe bağlı olarak [Ollama](https://ollama.com/download)

### Notlar
- Kurulum dosyası dijital olarak imzalı değildir. Windows SmartScreen "Windows bilgisayarınızı korudu" uyarısı gösterebilir: **Ek bilgi > Yine de çalıştır**.
- Veriler, ayarlar ve indirilen Tilvar dosyaları: `%LOCALAPPDATA%\CaYaDev Agent` (kaldırınca silinmez).
- Uygulama varsayılan olarak `127.0.0.1:8810` adresinde çalışır; port doluysa boş bir port seçer.

![CaYaDev Agent](https://raw.githubusercontent.com/CaYatur/CaYaDev-Agent/main/docs/screenshots/01-start.png)

---
**English:** Local AI agent with server-side tools (web search, URL reader, files, MCP), bots and an OpenAI-compatible API. v{{VERSION}} activates the built-in **Tilvar** model with one-click automatic download of both the model and its CPU runtime packages (no Ollama or terminal needed), fixes silent mid-task stalls with automatic continuation and clear stop reasons, eliminates the ~25 s large-context reload on each turn by passing `num_ctx` during warm-up, and switches context compaction to real token counts. Download the Setup .exe (per-user, no admin) or the portable zip. The installer is unsigned, so SmartScreen may warn: More info > Run anyway.
