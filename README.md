<p align="center">
  <img src="tilvar/static/cayadev-logo.svg" alt="CaYaDev" height="56">
</p>

<h1 align="center">CaYaDev Agent</h1>

<p align="center">
  Ollama ile kendi bilgisayarında çalışan, araçlarını kendisi çalıştıran Türkçe yapay zekâ ajanı.<br>
  Masaüstü uygulaması, web arayüzü ve OpenAI uyumlu API tek pakette.
</p>

<p align="center">
  <a href="https://github.com/CaYatur/CaYaDev-Agent/releases/latest"><b>İndir (Windows)</b></a> ·
  <a href="#kaynak-koddan-çalıştırma">Kaynak koddan çalıştır</a> ·
  <a href="docs/KILAVUZ.md">Ayrıntılı kılavuz</a> ·
  <a href="#english">English</a>
</p>

<p align="center">
  <img src="docs/screenshots/01-start.png" alt="CaYaDev Agent başlangıç ekranı" width="900">
</p>

## Nedir?

CaYaDev Agent, [Ollama](https://ollama.com) üzerinde çalışan yerel dil modelleri için bir **ajan sunucusu ve sohbet arayüzüdür**. Model bir araca ihtiyaç duyduğunda (web araması, sayfa okuma, hesap, dosya işlemleri, MCP araçları) aracı **sunucu kendisi çalıştırır** ve sonucu modele geri verir. Her şey senin bilgisayarında çalışır; sohbetlerin ve ayarların yerel bir SQLite veritabanında durur.

CaYaDev'in kendi modeli **Tilvar v1** tek tıkla arayüzden indirilip kurulabilir (harici sunucu veya terminal komutu gerekmez). Ayrıca Ollama'da yüklü **tüm modeller** otomatik listelenir: Qwen, Gemma, Llama, Phi, GPT-OSS, GLM ve diğerleri.

## Özellikler

- **Masaüstü uygulaması:** Kendi penceresinde açılır (Microsoft Edge WebView2), sunucuyu arka planda kendisi başlatır, kapatınca durdurur. Tek tıkla kurulum, Başlat menüsü kısayolu, kaldırıcı.
- **Sunucu tarafı araçlar:** web araması (DuckDuckGo, Bing, Mojeek, Wikipedia zinciri ve yedekleri), URL okuyucu (SSRF korumalı), görsel arama, hesap makinesi, tarih ve saat, kişisel notlar.
- **Görsel görme (`view_image`):** Model bir web adresindeki ya da proje klasöründeki resmi açıp gerçekten görebilir (görsel destekli modellerle).
- **Dosya indirme (`download_file`):** Herhangi bir türde dosyayı (görsel, belge, arşiv) proje klasörüne indirir; var olan dosyanın üzerine yazmaz, uzantı içerikle uyuşmuyorsa otomatik düzeltir. İndirilen dosyalar asla kendiliğinden çalıştırılmaz.
- **Komut çalıştırma (`run_command`) ve onay kartları:** Model proje klasöründe PowerShell / cmd komutu çalıştırmak istediğinde sohbette bir **onay kartı** çıkar; sen onaylamadan hiçbir komut çalışmaz. Sohbet başına "Komutlar" seçeneğiyle "Onay iste" ya da "Onaysız çalıştır" seçilebilir; tehlikeli komutlar ve indirilen çalıştırılabilir dosyalar her zaman onay ister. Komut her zaman proje klasöründe (isteğe bağlı olarak onun bir alt klasöründe) çalışır ve onay kartında "Klasör: ..." olarak gösterilir. Ortam gizli değerlerden temizlenir, çıktı canlı akar, zaman aşımı vardır.
- **Kaynaklı cevaplar ve görseller:** Cevabın altında tek satırlık, kapalı gelen "Kaynaklar" düğmesi (site simgeleri ve sayı); açınca cevapta kullanılan kaynaklar üstte, diğer arama sonuçları "Diğer sonuçlar" altında listelenir. Okunan sayfalardaki görseller cevabın içinde galeri olarak gösterilir; yüklenemeyen görselin yerine kaynak bağlantısı çıkar.
- **Proje klasörü:** Sohbet başlamadan önce bir klasör seçilebilir (yerel Windows klasör penceresi). Dosya listeleme, okuma, arama, yazma ve düzenleme; her değişiklik için yedek ve "Geri al".
- **Botlar:** Her bot tek bir kişi gibi davranır: tek sürekli zaman çizelgesi, otomatik özetleme, botlar arası görev gönderme, Görevler paneli, döngü algılama ve esnek mesaj sınırları (sınıra gelince durdurur, öldürmez).
- **Ollama sağlamlığı:** boşta kalma tabanlı zaman aşımları, yeniden deneme, bağlam penceresi algılama ve otomatik sıkıştırma, uzun cevapların otomatik devamı, toleranslı araç çağrısı ayrıştırma, döngü algılama.
- **Model ayarları:** sohbet başına model, düşünme (kapalı / açık, gpt-oss için seviye) ve bağlam penceresi (2K - 256K, KV bellek tahmini).
- **Sohbet arayüzü:** akan cevap, düşünme kutuları, araç çağrısı kartları, kod blokları, tablolar, mesaj düzenleme ve yeniden oluşturma, her araç çağrısı arasındaki ara metinlerin korunması, **Durdur**'a basınca o ana kadar yapılanların "Durduruldu" etiketiyle saklanması, Ctrl+K komut paleti, arka planda devam eden cevaplar, hız ve bağlam göstergeleri.
- **MCP:** Bilgisayarında çalışan yerel MCP sunucularını (npx / uvx) tek ekrandan bağlama.
- **OpenAI uyumlu API:** `/v1/chat/completions` ve `/v1/models`; OpenAI istemcisi kullanan her uygulama sadece adresi değiştirerek bağlanır. Araçları yine sunucu çalıştırır.

## Ekran görüntüleri

<p align="center"><img src="docs/screenshots/06-desktop.png" alt="Masaüstü uygulaması" width="900"><br><sub>Windows masaüstü uygulaması (görselli cevap)</sub></p>

| Kaynaklar (kapalı) | Kaynaklar (açık) |
| --- | --- |
| <img src="docs/screenshots/02-search-sources.png" alt="Web araması, kapalı kaynaklar satırı" width="440"> | <img src="docs/screenshots/02b-sources-open.png" alt="Açılmış kaynak listesi" width="440"> |
| **Komut onay kartı** | **Cevaplarda görsel galerisi** |
| <img src="docs/screenshots/07-approval.png" alt="run_command onay kartı" width="440"> | <img src="docs/screenshots/03-images.png" alt="Görsel galerisi" width="440"> |
| **Botlar ve Görevler** | **Model ayarları** |
| <img src="docs/screenshots/04b-tasks.png" alt="Görevler paneli" width="440"> | <img src="docs/screenshots/05-model-settings.png" alt="Düşünme ve bağlam penceresi ayarları" width="440"> |
| **Model seçici** | **Botlar** |
| <img src="docs/screenshots/05-model-picker.png" alt="Model seçici" width="440"> | <img src="docs/screenshots/04-bots.png" alt="Bot sohbeti" width="440"> |

## CaYaDev Tilvar (tek tıkla indirme ve kurulum)

[CaYatur/Tilvar](https://huggingface.co/CaYatur/Tilvar) (v1, 183M parametre, Apache-2.0) artık aktif! Tilvar yüklü olmayan bir bilgisayarda:

1. Model seçicide, açılış ekranında veya **Ayarlar > Modeller** bölümünde **Tilvar modelini indir** düğmesi görünür.
2. Tıkladığınızda resmi model dosyaları (~701 MB) canlı ilerleme göstergesiyle indirilir (iptal edilebilir, yarıda kalırsa kaldığı yerden devam eder), SHA-256 doğrulamasından geçer ve otomatik kurulur.
3. Kurulum biter bitmez **Tilvar v1** seçilebilir hale gelir; sohbet, düşünme modu ve araç çağırma doğrudan çalışır (Ollama kurulu olmasa bile). Ayarlar > Modeller altından varsayılan yapılabilir, yeniden indirilebilir veya kaldırılabilir.

> **Not:** Tilvar'ın özel mimarisi (`relu2`, `qk_norm`, `value_embed`, `unet_skip`) standart Ollama sürümlerinde henüz desteklenmediği için CaYaDev Agent, Tilvar'ı yerleşik yerel PyTorch + KV önbellek motoruyla çalıştırır. Kaynak koddan çalıştırırken gerekirse `pip install torch safetensors "tokenizers>=0.20,<1.0"` komutunu kullanın.

## Gereksinimler

- **Ollama (isteğe bağlı — Tilvar tek başına da çalışır):** https://ollama.com/download adresinden kurun ve en az bir model indirin:
  ```
  ollama pull qwen3.5:4b
  ```
  Araç çağırmayı destekleyen modeller (Qwen 3.x, Llama 3.1+, GPT-OSS, GLM) en iyi sonucu verir. Görsel anlamak için görsel destekli bir model (ör. `qwen3-vl:8b`) kullanın.
- **Masaüstü uygulaması için:** Windows 10/11 64 bit ve Microsoft Edge WebView2 Runtime (Windows 11'de hazır gelir).
- **Kaynak koddan çalıştırmak için:** Python 3.11 veya üstü.

## Kurulum (Windows, Releases)

1. [Releases](https://github.com/CaYatur/CaYaDev-Agent/releases/latest) sayfasından `CaYaDev-Agent-Setup-<sürüm>.exe` dosyasını indirin.
2. Çalıştırın. Kurulum yönetici izni istemez, sadece sizin kullanıcınıza kurulur.
3. Başlat menüsünden **CaYaDev Agent** uygulamasını açın.

Kurulum dosyası dijital olarak imzalı değildir; Windows SmartScreen "Windows bilgisayarınızı korudu" uyarısı gösterebilir. **Ek bilgi > Yine de çalıştır** ile devam edebilirsiniz.

Kurulum istemiyorsanız `CaYaDev-Agent-Portable-<sürüm>.zip` dosyasını açıp `CaYaDev Agent.exe` dosyasını çalıştırın.

**Veriler nerede?** Ayarlar, sohbetler, loglar ve yedekler: `%LOCALAPPDATA%\CaYaDev Agent` (`config.yaml`, `data\`, `logs\`). Uygulamayı kaldırmak bu klasörü silmez. Farklı bir klasör için `CAYADEV_HOME` ortam değişkenini ayarlayın.

Masaüstü uygulaması varsayılan olarak `http://127.0.0.1:8810` adresinde çalışır (port doluysa boş bir port seçer, `CAYADEV_PORT` ile sabitlenebilir). Uygulama açıkken aynı arayüzü tarayıcıdan da açabilirsiniz.

## Kaynak koddan çalıştırma

```powershell
git clone https://github.com/CaYatur/CaYaDev-Agent.git
cd CaYaDev-Agent
powershell -ExecutionPolicy Bypass -File .\start.ps1     # ya da: start.bat
```

İlk çalıştırmada sanal ortam (`.venv`) oluşturulur, bağımlılıklar kurulur, `config.example.yaml` dosyası `config.yaml` olarak kopyalanır ve sunucu **http://127.0.0.1:8800** adresinde başlar. Linux / macOS için `./start.sh`.

Elle:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt     # Windows: .venv\Scripts\pip
python -m tilvar                              # --port 8800 --config config.yaml --demo
```

`--demo` Ollama olmadan sahte bir modelle arayüzü denemenizi sağlar.

Terminalde sohbet (sunucu gerekmez, aynı ajan ve araçlar): `python -m tilvar chat` (`--model ID`, `--think`, `--no-tools`). Sohbet içinde `/yeni`, `/model`, `/dusun`, `/araclar`, `/cik`.

Tilvar modelini (GGUF) llama-server ile çalıştırmak için `type: tilvar` uç noktası kullanılır: [kılavuz](docs/KILAVUZ.md#tilvarı-çalıştırma-llama-server).

Masaüstü penceresini kaynak koddan açmak için: `pip install -r requirements-desktop.txt` ve `python -m desktop`.

### Masaüstü uygulamasını derleme

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1 -Version 1.0.0
```

PyInstaller ile `dist\CaYaDev Agent\` klasörünü, [Inno Setup 6](https://jrsoftware.org/isinfo.php) kuruluysa `dist\CaYaDev-Agent-Setup-1.0.0.exe` kurulum dosyasını üretir. `v*` etiketi gönderildiğinde GitHub Actions aynı adımları çalıştırır ve sürümü Releases'e yükler.

## Yapılandırma

Tüm ayarlar tek bir `config.yaml` dosyasındadır; uygulamadaki **Ayarlar** ekranı da bu dosyayı günceller (önceki sürüm `.bak` olarak saklanır). Açıklamalı örnek: [`config.example.yaml`](config.example.yaml).

```yaml
app:
  name: "CaYaDev Agent"
server:
  host: 127.0.0.1
  port: 8800
  data_dir: data
default_model: tilvar          # "tilvar" bir takma addır; models listesinde gerçek Ollama modeline bağlanır
endpoints:
  - id: ollama
    type: ollama
    base_url: http://localhost:11434
    auto_discover: true        # Ollama'daki tüm modeller otomatik listelenir
```

Ayrıntılar (zaman aşımları, bağlam, araçlar, MCP, botlar, güvenlik): [docs/KILAVUZ.md](docs/KILAVUZ.md).

## API (OpenAI uyumlu)

Ayarlar > API anahtarları ekranından bir anahtar oluşturun (`tlv_` ile başlar), sonra:

```bash
curl http://127.0.0.1:8800/v1/chat/completions \
  -H "Authorization: Bearer tlv_..." -H "Content-Type: application/json" \
  -d '{"model": "qwen3.5:4b", "messages": [{"role": "user", "content": "İstanbul'da hava nasıl?"}], "stream": true}'
```

```python
from openai import OpenAI
client = OpenAI(base_url="http://127.0.0.1:8800/v1", api_key="tlv_...")
r = client.chat.completions.create(model="qwen3.5:4b", messages=[{"role": "user", "content": "Merhaba"}])
print(r.choices[0].message.content)
```

Model araçları sunucuda kendisi çalıştırır; isterseniz kendi araçlarınızı (`tools`) da gönderebilirsiniz. `reasoning_effort` ve `reasoning_content` desteklenir. Masaüstü uygulamasında port `8810`'dur.

## Güvenlik

- Sunucu varsayılan olarak yalnızca `127.0.0.1` adresini dinler. Sohbet arayüzü ve ayarlar (`/ui/api/*`) sadece bu bilgisayardan erişilebilir.
- `/v1` API'si API anahtarı ister; anahtar başına hız sınırı ve araç izinleri vardır. Hassas araçlar (dosyalar, MCP) varsayılan olarak API anahtarlarına kapalıdır.
- URL okuyucu yerel ağ ve özel IP adreslerine gitmez (SSRF koruması), boyut ve yönlendirme sınırları vardır.
- Dosya araçları sadece seçilen proje klasöründe çalışır; silme ve taşıma yoktur. Komut çalıştırma yalnızca proje klasöründe ve varsayılan olarak her komut için senin onayınla çalışır; `/v1` API'sine kapalıdır. `.env`, anahtar dosyaları, uygulamanın kendi `config.yaml` dosyası ve veri klasörü engellenir. Her değişiklik yedeklenir.
- Loglarda API anahtarları ve gizli değerler maskelenir.
- `config.yaml` ve `data/` klasörü kişisel bilgiler içerebilir; depoya eklemeyin (`.gitignore` bunları dışarıda bırakır).

## Testler

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

## Lisans

[MIT](LICENSE) © 2026 Çağan Turgut / [CaYaDev](https://cayadev.com)

---

## English

**CaYaDev Agent** is a local AI agent for [Ollama](https://ollama.com) models. It runs tools on the server side (web search, URL reader, image search and `view_image`, `download_file`, calculator, date/time, project-folder file tools, `run_command` with approval cards, local MCP servers), shows sourced answers with image galleries, supports multi-bot workflows with a task panel, and exposes an **OpenAI-compatible API** (`/v1/chat/completions`, `/v1/models`). The UI is in Turkish.

- **Install (Windows):** download `CaYaDev-Agent-Setup-<version>.exe` from [Releases](https://github.com/CaYatur/CaYaDev-Agent/releases/latest). Per-user install, no admin rights. The installer is not code-signed, so SmartScreen may warn: *More info > Run anyway*. A portable zip is also provided.
- **Requirements:** Ollama with at least one model (e.g. `ollama pull qwen3.5:4b`); WebView2 Runtime for the desktop app (built into Windows 11).
- **Data:** `%LOCALAPPDATA%\CaYaDev Agent` (override with `CAYADEV_HOME`). The desktop app listens on `127.0.0.1:8810` by default.
- **From source:** Python 3.11+, `pip install -r requirements.txt`, `python -m tilvar` (web UI at http://127.0.0.1:8800). Desktop window: `pip install -r requirements-desktop.txt`, `python -m desktop`.
- **Security:** binds to localhost only, the UI API is local-only, `/v1` requires API keys, SSRF-protected URL reader, sandboxed file tools without delete, and shell commands only after per-command approval in the local UI.
- **License:** MIT © 2026 Çağan Turgut / CaYaDev.
