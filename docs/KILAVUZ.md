# CaYaDev Agent

CaYaDev Agent (ürün adı geçici, `app.name` ile değiştirilebilir), Tilvar adlı sıfırdan eğitilen küçük Türkçe dil modeli (ve Ollama'daki diğer modeller) için **ajan sunucusu + sohbet arayüzüdür**. Tek bir arka uç iki şeyi birden sunar:

1. **Türkçe web sohbet arayüzü** (http://127.0.0.1:8800): konuşma geçmişi, model seçici, akan (stream) cevap, açılır araç çağrısı kutuları, kaynak bağlantıları ve ayarlar ekranı.
2. **OpenAI uyumlu API** (http://127.0.0.1:8800/v1): OpenAI'ya bağlanabilen her istemci sadece adresi değiştirerek bağlanır.

Model araçlarını **sunucu tarafında kendisi çalıştırır**: çağıran hizmet sadece mesaj gönderir; araç çağırma, aracın çalıştırılması ve sonucun modele geri verilmesi sunucuda otomatik olur.

> Model henüz eğitiliyor. Şimdilik Ollama'daki küçük, araç destekli bir model (varsayılan `qwen2.5:3b`) kullanılır. Tilvar hazır olunca `config.yaml` içinde sadece model adı değişir. Ollama'da yüklü **tüm modeller** de otomatik listelenir ve seçilebilir.

## Görünüm ve ürün adı

Arayüz CaYaDev tasarım diline göre hazırlandı (nötr koyu kömür/siyah zemin, parlama ve kırmızı vurgu yok, Inter yazı tipi ve Cascadia Code başlıklar, CaYaDev logosu `tilvar/static/cayadev-logo.svg`). Tüm ikonlar satır içi SVG'dir, emoji kullanılmaz. Ürün adı henüz kesin değil; sayfa başlığı, üst bilgi, boş durum ve sistem promptundaki ad `config.yaml` içinden değişir:

```yaml
app:
  name: "CaYaDev Agent"
  tagline: "Araçlarını kendi çalıştıran Türkçe yapay zekâ ajanı"
```

(Ayarlar > Ajan sekmesinden de değiştirilebilir.) Python paketi adı (`tilvar`) ve model adı (`tilvar`) aynı kalır.

## İçindekiler
- Kurulum (Windows 11)
- Ollama'ya model ekleme
- Yapılandırma
- API kullanımı
- Ollama sağlamlığı
- Model seçici, komut paleti ve MCP bağlama
- Güvenlik
- Yeni araç ekleme
- Yeni adapter ekleme (Tilvar özel token formatı)
- MCP sunucuları
- Testler
- Mimari

---

## Kurulum (Windows 11)

Gereksinimler: **Python 3.11+** (python.org, kurulumda "Add to PATH" işaretli) ve **Ollama** (https://ollama.com/download).

```bat
cd C:\CaYaDev-Agent
start.bat
```

`start.bat` ilk çalıştırmada sanal ortamı (`.venv`) oluşturur, bağımlılıkları kurar, `config.example.yaml` dosyasını `config.yaml` olarak kopyalar ve sunucuyu başlatır. Sonra tarayıcıda **http://127.0.0.1:8800** adresini açın.

PowerShell ile:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Ollama olmadan denemek için (sahte model ile): `start.bat --demo`

Elle (her işletim sisteminde):

```bash
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m tilvar                # seçenekler: --port 8800 --host 127.0.0.1 --config config.yaml --demo
```

### Docker (opsiyonel)

```bash
mkdir config
copy config.example.yaml config\config.yaml
docker compose up -d --build
```
Konteynerde Ollama adresi olarak `http://host.docker.internal:11434` kullanın. Arayüzün çalışması için `security.local_networks` listesine Docker ağını (örn. `172.16.0.0/12`) ekleyin; port sadece 127.0.0.1'e açılır.

---

## Ollama'ya model ekleme

```bash
ollama pull qwen2.5:3b        # geliştirme için önerilen küçük araç destekli model
ollama pull llama3.2:3b       # alternatif
ollama list                   # yüklü modeller
```

Yüklü bütün modeller arayüzdeki model seçicide ("Ollama / sunucuda yüklü" grubu) ve `GET /v1/models` listesinde otomatik görünür (model seçicinin yanındaki yenile düğmesi listeyi günceller). Araç desteği olmayan bir model seçilirse Tilvar bunu algılar ve o model için araçsız devam eder.

### CaYaDev Tilvar'ı indirme ve çalıştırma

CaYaDev Tilvar v1 (183M parametre, Apache-2.0) Hugging Face üzerinde yayımlandı (`CaYatur/Tilvar`). Tilvar mimarisi (`relu2`, `qk_norm`, `value_embed`, `unet_skip`) henüz standart Ollama / llama.cpp sürümlerinde yerleşik olmadığı için CaYaDev Agent, Tilvar'ı **yerleşik yerel PyTorch + KV önbellek arka ucuyla (`tilvar_local`)** harici sunucu veya terminal komutu gerektirmeden doğrudan çalıştırır:

1. Arayüzdeki **Model seçici**de, açılış ekranında veya **Ayarlar > Modeller** sekmesinde **Tilvar modelini indir** düğmesine tıklayın.
2. Uygulama resmi `CaYatur/Tilvar` dosyalarını (`config.json`, `tokenizer.json`, `model.safetensors`, toplam ~701 MB) ilerleme göstergesiyle indirir, kesilirse kaldığı yerden devam eder ve her dosyanın SHA-256 özetini doğrular.
3. Kurulum tamamlandığında `tilvar` modeli hem arayüzde (**CaYaDev** grubu) hem de `GET /v1/models` listesinde otomatik görünür; sohbet, düşünme modu ve yerel `<|tool_call|>` araç çağırma doğrudan çalışır.
4. **Ayarlar > Modeller** ekranından Tilvar'ı varsayılan yapabilir, yeniden indirebilir veya kaldırabilirsiniz.

Kaynak koddan çalıştırırken eksik paket uyarısı görürseniz:
```bash
pip install torch safetensors "tokenizers>=0.20,<1.0"
```

#### İsteğe bağlı: Tilvar'ı yamalı llama-server ile çalıştırma

Tilvar yaması uygulanmış `llama-server` kullanmak isterseniz `tilvar` türündeki uç noktayı da kullanabilirsiniz:

```bash
llama-server -m tilvar-Q8_0.gguf --port 8080 -c 2048
```

`config.yaml`:

```yaml
endpoints:
  - id: tilvar
    type: tilvar
    base_url: http://localhost:8080
    auto_discover: false
    options:
      temperature: 0.3
      tilvar_system: short   # short (eğitimdeki kısa sistem istemi + tarih, önerilen) | keep (ajanın sistem istemi) | none
models:
  - id: tilvar
    endpoint: tilvar
    model: tilvar
```

- Arama araçlarının (`web_search`, `search_docs`, `image_search`) sonuçları modele numaralı kaynaklar olarak verilir; modelin `<|cite|>2<|/cite|>` atıfları cevapta `[2]` olarak görünür.
- Düşünme modu (`think: true` ya da arayüzdeki düşünme seçeneği) istemi `<|assistant|><|think|>` ile bitirir; düşünce açılır kutuda gösterilir.
- Sunucudaki modelin tokenizer'ı Tilvar'ınki değilse (özel token kimlikleri uyuşmazsa) açık bir hata verilir.

### llama.cpp server

```bash
llama-server -m tilvar.gguf --jinja --port 8080
```
`config.yaml` içindeki `llamacpp` uç noktasını `enabled: true` yapın (tür `openai`, adres `http://localhost:8080/v1`).

---

## Yapılandırma

Tüm ayarlar **tek dosyada**: `config.yaml` (açıklamalı örnek: `config.example.yaml`). Ayarlar ekranındaki değişiklikler bu dosyaya yazılır (önceki sürüm `config.yaml.bak`; ekran kaydederken dosyadaki yorum satırları kaybolur, açıklamalar örnek dosyada durur).

| Bölüm | Açıklama |
|---|---|
| `endpoints` | Model sunucuları. `type`: `ollama` (yerel Ollama API), `openai` (OpenAI uyumlu: llama.cpp, Ollama /v1, LM Studio, vLLM), `mock` (sahte model). `auto_discover: true` yüklü modelleri otomatik listeler. Birden fazla uç nokta tanımlanabilir. |
| `models` | Elle tanımlanan modeller: `id` (API/arayüz adı), `model` (sunucudaki ad), `adapter`, `options` (temperature, num_ctx, keep_alive, think...). |
| `agent` | `max_steps` (varsayılan 8), `timeout_seconds`, `tool_timeout_seconds`, sistem promptu. |
| `tools` | Yerleşik araçları açma/kapama ve seçenekleri (ör. arama sağlayıcısı: duckduckgo / searxng / brave). |
| `mcp_servers` | MCP sunucuları (stdio veya http). |
| `security` | API anahtarı zorunluluğu, varsayılan istek sınırı, yerel ağlar, URL okuyucu sınırları. |

Veri dosyaları `data/` klasöründedir: `data/tilvar.db` (SQLite: sohbet geçmişi, API anahtarlarının özetleri, kişisel notlar) ve `data/logs/tilvar.log`.

---

## API kullanımı

Önce arayüzde **Ayarlar > API anahtarları** bölümünden bir anahtar oluşturun (anahtar sadece bir kez gösterilir).

### curl (stream olmadan)

```bat
curl http://127.0.0.1:8800/v1/chat/completions ^
  -H "Authorization: Bearer tlv_..." -H "Content-Type: application/json" ^
  -d "{\"model\":\"tilvar\",\"messages\":[{\"role\":\"user\",\"content\":\"(17+3)*4 kaç eder?\"}]}"
```
(Linux/macOS'ta satır sonundaki `^` yerine ters bölü kullanın.)

Cevap standart `chat.completion` nesnesidir, ek olarak:

```json
{
  "choices": [{"message": {"role": "assistant", "content": "..."}, "finish_reason": "stop"}],
  "sources": [{"url": "https://...", "title": "...", "tool": "web_search"}],
  "tilvar": {"steps": 2, "server_tool_calls": [{"name": "calculator", "arguments": "{...}"}]}
}
```

### curl (stream / SSE)

```bat
curl -N http://127.0.0.1:8800/v1/chat/completions -H "Authorization: Bearer tlv_..." -H "Content-Type: application/json" -d "{\"model\":\"tilvar\",\"stream\":true,\"messages\":[{\"role\":\"user\",\"content\":\"Bugün günlerden ne?\"}]}"
```

Standart `chat.completion.chunk` parçaları gelir. Sunucu araçlarının ilerleyişi boş `delta` içeren parçalarda `tilvar` alanıyla bildirilir (OpenAI istemcileri bunu yok sayar). `finish_reason` içeren son parçada `sources` alanı vardır. `stream_options.include_usage` desteklenir. Akış `data: [DONE]` ile biter.

### Python (resmi OpenAI istemcisi)

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8800/v1", api_key="tlv_...")

r = client.chat.completions.create(model="tilvar",
        messages=[{"role": "user", "content": "Türkiye'nin başkenti neresi? Kaynak ver."}])
print(r.choices[0].message.content)
print(r.model_extra.get("sources"))   # kaynaklar

for chunk in client.chat.completions.create(model="tilvar", stream=True,
        messages=[{"role": "user", "content": "Saat kaç?"}]):
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="")
    if (chunk.model_extra or {}).get("sources"):
        print("\nKaynaklar:", chunk.model_extra["sources"])
```

### İstemci araçları (kendi araçlarınız)

İstekte `tools` gönderirseniz model bu araçları da çağırabilir. Bu araçlar **sunucuda çalıştırılmaz**; standart OpenAI davranışıyla `finish_reason: "tool_calls"` ve `message.tool_calls` olarak size döner. Sonucu `role: "tool"` mesajıyla geri gönderirsiniz:

```python
tools = [{"type": "function", "function": {
    "name": "siparis_durumu", "description": "Sipariş durumunu getirir",
    "parameters": {"type": "object", "properties": {"siparis_no": {"type": "string"}}, "required": ["siparis_no"]}}}]
messages = [{"role": "user", "content": "12345 numaralı siparişim nerede?"}]
r = client.chat.completions.create(model="tilvar", messages=messages, tools=tools)
if r.choices[0].finish_reason == "tool_calls":
    msg = r.choices[0].message
    messages.append(msg.model_dump(exclude_none=True))
    for tc in msg.tool_calls:
        messages.append({"role": "tool", "tool_call_id": tc.id, "content": '{"durum": "kargoda"}'})
    r = client.chat.completions.create(model="tilvar", messages=messages, tools=tools)
print(r.choices[0].message.content)
```

Tam örnek: `examples/client_openai.py`.

**Sunucu + istemci araçları aynı istekte:**
- Sunucu araçları döngüde otomatik çalışır.
- Model aynı adımda hem sunucu hem istemci aracı çağırırsa: önce sunucu araçları çalıştırılır, sonra **sadece istemci araç çağrıları** size döner.
- Gizlenen sunucu adımları (çağrılar + sonuçları) bellekte 1 saat saklanır. Takip isteğinizde (asistan mesajı + `role: tool` sonuçları) sunucu bunları otomatik geri ekler; model sunucu araçlarının sonuçlarını da görür. Önbellek API anahtarına özeldir; sunucu yeniden başlarsa model gerekirse aracı yeniden çağırır.
- İstemci aracı bir sunucu aracıyla aynı adı taşırsa o istekte **istemci aracı geçerlidir**.
- `tool_choice: "none"` hiçbir araç sunmaz. Ek alan `"tilvar": {"server_tools": false}` sunucu araçlarını kapatır, `["web_search"]` sadece belirtilenleri açar.

### Modeller

```bash
curl http://127.0.0.1:8800/v1/models -H "Authorization: Bearer tlv_..."
```

### Hatalar
OpenAI biçiminde döner: `{"error": {"message": "...", "type": "...", "code": "..."}}` (401 geçersiz anahtar, 429 istek sınırı + `Retry-After`, 404 bilinmeyen model, 502/503/504 model sunucusu hataları).

---

## Ollama sağlamlığı

Bu bölüm, Ollama yolunun (native `/api/chat`) uzun üretimlerde kesilmemesi, bağlantı zaman aşımlarına dayanması ve küçük modellerin araçlarda şaşırmaması için yapılan işleri anlatır. Yaklaşımın büyük kısmı **CaYaDev AI Hub** (https://github.com/CaYatur/cayadev-ai-hub) dokümanlarındaki derslerden alındı; onlara teşekkürler. Aşağıda hangi derslerin alındığı ve üzerine nelerin eklendiği ayrı ayrı yazılıdır.

### Zaman aşımları ve canlı tutma
- Toplam süre yerine **boşta kalma (idle) tabanlı** zaman aşımları: bağlanma (`connect_timeout`, 10 sn), **ilk token** bekleme (`first_token_timeout`, 300 sn; büyük modelin yüklenmesi ve uzun istem işleme için cömert) ve token arası sessizlik (`idle_timeout`, 120 sn). Üretim ne kadar uzun sürerse sürsün token geldikçe süre sıfırlanır.
- Arka uca her zaman **stream** ile gidilir (stream kapalı isteklerde bile içeride stream). Sessizlik sırasında her 15 sn bir `/api/version` ile Ollama'nın hayatta olduğu yoklanır; ölüyse hemen anlaşılır hata verilir.
- Ajan döngüsünün genel süresi `agent.timeout_seconds` (varsayılan 1800 sn) ile ayrıdır.
- Arayüz akışına ve `/v1` stream'ine her `agent.keepalive_seconds` (10 sn) saniyede bir SSE yorumu (`: keepalive`) gönderilir; araya giren proxy'ler uzun istem işlemede bağlantıyı kesmez. (Stream olmayan `/v1` yanıtında canlı tutma gönderilemez; uzun işler için `stream: true` kullanın.)

### Yeniden deneme ve hata mesajları
- Bağlantı hatası, 5xx ve "model yükleniyor" durumlarında **geri çekilmeli otomatik yeniden deneme** (`max_retries`, `retry_backoff`). Yeniden deneme yalnızca **henüz hiçbir içerik iletilmediyse** yapılır; böylece araç iki kez çalıştırılmaz ve cevap yinelenmez. Akış ortasında kopma yeniden denenmez, kullanıcıya bildirilir.
- Türkçe, anlaşılır hata sınıfları: model bulunamadı (`ollama pull ...` önerisiyle), bellek yetersiz (OOM), bağlam aşımı, araç çağrısı ayrıştırılamadı, model araç desteklemiyor, akış takıldı.
- Bağlam aşımında konuşma daha sert sıkıştırılıp yeniden denenir; ayrıştırılamayan araç çağrısında önce sıcaklık düşürülür, sonra metin tabanlı JSON biçimine geçilir.

### Bağlam yönetimi
- Modelin üst sınırı `/api/show` içindeki `model_info.<mimari>.context_length` değerinden okunur (önbelleğe alınır); `num_ctx` her istekte **açıkça** gönderilir ve model sınırını aşamaz. Sohbet başına ayarlanabilir (aşağıya bakın).
- Token tahmini (≈ karakter/3) ile doluluk izlenir. Eşik (`agent.context_threshold`, 0,75) aşılınca **otomatik sıkıştırma**: sistem promptu, güncel talimat ve son `keep_recent_steps` araç adımı birebir korunur; eski araç çağrıları/sonuçları tek satıra indirilir; çok eski konuşma **model tarafından özetlenir**. Özet sohbetle birlikte veritabanına yazılır ve sonraki turlarda yeniden kullanılır (sohbet içinde "Önceki konuşma özetlendi" işareti, tıklayınca özet açılır). Dev araç çıktıları baş+son korunarak kırpılır; base64/data-URI içerikler temizlenir.
- Stateless `/v1` isteklerinde sıkıştırma yalnızca o istek içinde yapılır (özet kalıcı değildir).

### Uzun cevaplar
- `done_reason == "length"` gelirse cevap **sınırlı otomatik devam** ile (`agent.max_continuations`, 3) tek cevaba dikilir; tekrar eden kuyruk çakışması temizlenir. Tek cevap üst sınırı `agent.max_output_tokens` (8192).

### keep_alive, ısıtma, düşünme
- `keep_alive` (varsayılan 15m) her istekte gönderilir; model arada boşalmaz. İsteğe bağlı **ısıtma**: açılışta (`warmup_on_start`) ve model seçilince (`warmup_on_select`).
- Modelin `thinking` alanı ve satır içi `<think>...</think>` içeriği asla cevaba karışmaz; ayrı olay olarak akar (aşağıda "Düşünme").

### Araç dayanıklılığı (küçük modeller için)
- Toleranslı ayrıştırma: `<tool_call>` etiketi, kod çiti içinde JSON, çıplak JSON, `ad(arg=...)` biçimi; **JSON onarımı** (tek tırnak, tırnaksız anahtar, sondaki virgül, Python `True/None`, eksik kapanış).
- **Bulanık araç adı düzeltme** (büyük/küçük harf, ayraç, ön ek, MCP kuyruk eşleşmesi, `difflib`), argüman **doğrulama/dönüştürme** (şemaya göre; hata modele Türkçe ve imza ile geri verilir), **döngü tespiti** (aynı çağrı tekrarlanınca uyarı, `loop_limit`'te zorla cevap).
- Selamlaşma gibi araç gerektirmeyen mesajlarda **araç sunulmaz**; sunulan araç listesi `max_offered_tools` ile kırpılır (gizli araçlar adıyla yine çağrılabilir).
- Ollama `tools` yeteneği olmayan modeller için (`/api/show`) **katı JSON adapter** otomatik seçilir (`adapter: auto`).

### Durdur, düşünme, hız ve bağlam göstergeleri
- **Durdur**: gönder düğmesi üretim sırasında kare "durdur" düğmesine dönüşür (Esc de durdurur). Her aşamada çalışır: model yükleniyor, düşünme, cevap akışı, araç çalışırken. Arayüz hem `fetch` isteğini iptal eder hem de `POST /ui/api/chat/{run_id}/cancel` çağırır; sunucu Ollama'ya giden httpx akışını **hemen kapatır** (Ollama üretimi bırakır) ve çalışan araç görevini iptal eder. O ana kadarki cevap ve düşünce "Durduruldu" işaretiyle kaydedilir; yeni mesaj hemen gönderilebilir. İstemci bağlantıyı kesse bile aynı yol çalışır.
- **Düşünme kutusu**: ajan **her adımı için** ayrı bir "Düşünüyor…" kutusu (sol çizgili, soluk küçük yazı, yanıp sönen nokta, parlama yok) canlı akar; cevap başlayınca "N sn düşündü" başlığıyla otomatik kapanır, tıklayınca açılır. Düşünce metni mesajla birlikte kaydedilir (eski sohbetlerde de görünür) ve **modele geri gönderilmez**. `/v1` yanıtlarında `reasoning_content` olarak (delta ve mesaj) sunulur.
- **Düşünme çabası**: `/api/show` `capabilities` içinde `thinking` varsa model seçicinin yanında denetim görünür. gpt-oss ailesi için **Düşük/Orta/Yüksek** (`think: "low"|"medium"|"high"`; gpt-oss tamamen kapatılamadığı için "Kapalı" yoktur, asgari "low"), diğer düşünen modeller için **Kapalı/Açık** (`think: true|false`). Düşünmeyen modellerde gizlidir. Ayar sohbetle birlikte saklanır. OpenAI uyumlu API'de `reasoning_effort` (`none|minimal|low|medium|high`) aynı şekilde eşlenir.
- **Hız ve süreler**: her cevabın altında soluk bir satır: üretim hızı (`eval_count/eval_duration`), çıktı token, istem token ve istem işleme hızı, ilk token süresi, toplam süre, gerekirse "Model 6,2 sn'de yüklendi" ve adım sayısı (adımlar toplanır). Değerler mesajla birlikte kaydedilir. Akış sırasında canlı tok/sn gösterilir. Modelin yüklenmesi gerekiyorsa (`/api/ps` ile önceden kontrol edilir; `num_ctx` değişimi de yeniden yükleme sayılır) ilk tokenden önce "Model yükleniyor… (N sn)" görünür.
- **Bağlam göstergesi**: oluşturucunun üstünde kullanılan / `num_ctx` ve doluluk çubuğu (%75 üstü uyarı, %90 üstü kırmızı).

### Sohbet başına model ve ayarlar
Seçili model, düşünme ayarı ve bağlam penceresi (`num_ctx`) **sohbetle birlikte** SQLite'a yazılır (`conversations.model/think/num_ctx`; eski veritabanları açılışta otomatik göç ettirilir, modeli olmayan eski sohbetler varsayılan modele düşer). Sohbet açılınca ayarlar geri yüklenir; model artık yüklü değilse varsayılan modele dönülür ve küçük bir bildirim gösterilir. Yeni sohbet **son seçilen modelle** başlar (yoksa config'teki varsayılan). Kenar çubuğunda ve arama paletinde her sohbetin modeli soluk alt başlık olarak görünür.

**Model ayarları** penceresi (model seçicinin yanındaki kaydırıcı düğmesi): bağlam penceresi kaydırıcısı + 2K/4K/8K/16K/32K/64K/128K ön ayarları (modelin `context_length` üst sınırıyla sınırlı, model değişince değer kırpılır). Not: büyük bağlam daha fazla VRAM/RAM kullanır ve değer değişince Ollama modeli yeniden yükler. API'de: UI gövdesine `num_ctx`, `/v1` isteğinde `tilvar.num_ctx`.

### Canlı doğrulama (bu kutuda)
Resmi Ollama (v0.40.22, yalnızca CPU) ve Qwen2.5-0.5B (Q4) ile uçtan uca denendi: gerçek akış, `/api/show` bağlam uzunluğu (32768), gerçek araç çağrısı ve araç sonucu, soğuk başlangıçta "Model yükleniyor" ve yükleme süresi, `num_ctx` değerinin Ollama'ya ulaşması (`ollama ps` CONTEXT = 2048), iptal uç noktası (akış 0,02 sn'de biter, Ollama isteği aynı anda kapanır, kısmi cevap "Durduruldu" ile kaydedilir) ve istemcinin bağlantıyı kesmesi. **Denenemeyenler:** gerçek bir düşünen model (gpt-oss/Qwen3) bu kutuda yoktu; düşünme akışı ve düşünme çabası eşlemesi birim testleri ve sahte model ile doğrulandı. Bu Ollama sürümü Modelfile `TEMPLATE` yerine GGUF içindeki şablonu kullandığı için "araç desteği olmayan model" yolu canlı denenemedi (birim testlerde var).

---

## Model seçici, komut paleti ve MCP bağlama

- **Model seçici**: yerel açılır pencere (yerel `<select>` yok): arama kutusu, aileye göre gruplar (Tanımlı modeller, Qwen, Gemma, Llama, Phi, GPT-OSS, GLM, Diğer), `ollama list` / `/api/tags` boyutu ve parametre sayısı, görsel/araç/düşünme rozetleri (`/api/show` yetenekleri, önbellekli). Ok tuşları, Enter, Esc ve dışarı tıklama desteklenir. Sahte (mock) model, `server.debug: true` (veya `--demo`) olmadıkça gizlenir.
- **Komut paleti**: `Ctrl+K` veya kenar çubuğundaki arama düğmesi. Sohbetler, Modeller ve Eylemler (Yeni sohbet, Ayarlar, MCP bağla, Klavye kısayolları…) gruplarında yazdıkça süzer; ok/Enter/Esc.
- **MCP bağla** ("Araç bağla" penceresi): bilgisayarınızda `npx`/`uvx` ile yerel çalışan hazır sunucular, kategori çipleri (Dosya, Web, Geliştirici, Veri, Diğer), arama, "Bağlan" / "Bağlı → Kaldır". Bağlamak = ilgili hazır sunucuyu config'te etkinleştirmek; Kaldır = config'ten silmek. Node.js/uv yoksa açıklamada net uyarı görünür. Barındırılan bulut hizmetleri (GitHub MCP gibi) bu ekranda yoktur; Ayarlar > MCP sunucularından eklenir. Hazır sunucular: zaman, adım adım düşünme, fetch, bellek, dosya sistemi, git, Brave Search, Playwright, markitdown, SQLite, Excel, Desktop Commander (paket adları npm/PyPI'de doğrulanmıştır).

---

## Güvenlik

- **API anahtarları**: `tlv_` önekli rastgele anahtarlar; veritabanında sadece SHA-256 özeti saklanır, tam anahtar sadece oluşturulurken bir kez gösterilir.
- **İstek sınırı**: anahtar başına dakikada N istek (kayan pencere); aşılınca 429.
- **Araç yetkileri**: her anahtar için izin verilen sunucu araçları ayrı tanımlanır. `*` = kişisel veri içermeyen tüm araçlar.
- **Kişisel veri araçları** (`sensitive`; örn. `personal_notes` ve varsayılan olarak tüm MCP sunucuları) dış anahtarlara kapalıdır, sadece yerel sohbet arayüzünde açıktır. Açmak için hem `security.allow_sensitive_tools_for_api_keys: true` hem de anahtarda aracın tam adı gerekir.
- **Yerel arayüz**: `/ui/api/*` sadece `security.local_networks` (varsayılan 127.0.0.1 ve ::1) adreslerinden ve `X-Tilvar-UI` başlığıyla (CSRF koruması) çalışır.
- **SSRF koruması (URL okuyucu)**: sadece http/https; localhost, özel ağlar, link-local (169.254.x, bulut metadata), CGNAT, multicast, ayrılmış adresler, IPv6 ULA/link-local, IPv4-eşlemeli IPv6, 6to4/NAT64 içindeki iç adresler engellenir. Kontrol DNS çözümlemesinden **sonra** yapılır, bağlantı doğrulanan IP'ye kurulur (DNS rebinding'e karşı) ve **her yönlendirmede** tekrarlanır (en fazla 5). Port listesi, boyut (3 MB) ve süre (15 sn) sınırı vardır.
  - Clash benzeri "fake-IP" VPN kullanıyorsanız tüm adresler 198.18.0.0/15'e çözülür ve engellenir; bu durumda `security.url_reader_allow_networks: ["198.18.0.0/15"]` ekleyin.
- **Loglar**: araç çağrıları (araç, çağıran, kısaltılmış argümanlar, süre, sonuç) ve hatalar `data/logs/tilvar.log` dosyasına yazılır. API anahtarları, `Authorization` başlıkları, token'lar ve MCP ortam değişkenlerindeki gizli değerler loglara yazılmadan önce maskelenir.
- Ağdan erişim için `server.host: 0.0.0.0` yapabilirsiniz; `/v1` API anahtarı ister, arayüz yine sadece yerel kalır.

---

## Yeni araç ekleme

`tilvar/tools/` klasörüne yeni bir dosya ekleyin; paket içindeki tüm modüller otomatik yüklenir.

```python
# tilvar/tools/doviz.py
from .base import Tool, ToolContext, ToolResult, register_tool
from ..types import Source

@register_tool
class DovizTool(Tool):
    name = "doviz_kuru"
    description = "Verilen para biriminin TL karşılığını getirir."
    parameters = {"type": "object",
                  "properties": {"kod": {"type": "string", "description": "USD, EUR..."}},
                  "required": ["kod"]}
    sensitive = False          # kişisel veriye erişiyorsa True yapın

    async def run(self, args, ctx: ToolContext) -> ToolResult:
        kod = args["kod"].upper()
        # ctx.options -> config.yaml: tools.doviz_kuru.options
        ...
        return ToolResult(content=f"1 {kod} = ... TL",
                          sources=[Source(url="https://...", title="Kaynak")])
```

İsterseniz `config.yaml` içinde ayarlayın: `tools: {doviz_kuru: {enabled: true, options: {...}}}`. Araç ayarlar ekranında görünür ve anahtarlara ayrı ayrı izin verilebilir. Hata durumunda `ToolResult(content="Hata: ...", is_error=True)` döndürün; araç çökse bile ajan döngüsü devam eder. Testlerinizi `tests/` altına ekleyin.

---

## Yeni adapter ekleme (Tilvar özel token formatı)

Araç çağrısı ayrıştırma katmanı değiştirilebilir (`tilvar/adapters/`) ve model başına `models[].adapter` ile seçilir.

| Adapter | Ne zaman |
|---|---|
| `openai_tools` (varsayılan) | Ollama/OpenAI yerel `tools` ve `tool_calls` formatı. Küçük modeller çağrıyı metin içinde JSON olarak yazarsa onu da yakalar (`parse_json_in_content`). |
| `tagged_json` | Araç desteği olmayan modeller: araçlar prompta yazılır, çağrılar `adapter_options` ile verilen işaretler arasındaki JSON'dan okunur. İşaretler yapılandırmadan gelir, sabit kodlanmamıştır. |
| `tilvar_native` | Gerekmez: Tilvar, `tilvar` türündeki uç noktayla yerel araç çağırma destekleyen bir model gibi çalışır (yukarıdaki "Tilvar'ı çalıştırma" bölümü). Şablon başka özel token biçimleri için duruyor: `tilvar/adapters/tilvar_template.py`. |

Arayüz (`ToolCallAdapter`):
- `native_tools`: araçlar API'nin `tools` alanıyla mı gönderilecek?
- `prepare(messages, tools)`: OpenAI formatındaki mesajları/araçları modelin beklediği hale çevirir (örn. araç listesini sistem promptuna, araç sonuçlarını özel token'lara).
- `stream_parser()`: akan metinden özel token'ları ve araç çağrılarını gizler.
- `parse(text, native_tool_calls)`: bir adımın çıktısını `content` ve `tool_calls` olarak ayırır.

Adımlar: `tilvar_template.py` dosyasını kopyalayın, `@register_adapter("tilvar_native")` satırını açın, metotları doldurun, modülü `tilvar/adapters/__init__.py` içinde içe aktarın, `tests/test_adapters.py` dosyasına test ekleyin ve `config.yaml` içinde `adapter: tilvar_native` yazın.

---

## MCP sunucuları

`config.yaml` (veya Ayarlar > MCP sunucuları):

```yaml
mcp_servers:
  - name: dosyalar
    transport: stdio
    command: npx
    args: ["-y", "@modelcontextprotocol/server-filesystem", "D:\\Belgeler"]
    sensitive: true            # varsayılan: true (sadece yerel arayüz)
  - name: uzak
    transport: http            # Streamable HTTP
    url: http://localhost:9000/mcp
    headers: {Authorization: "Bearer ..."}
```

Araçlar modele `<sunucu>__<araç>` adıyla otomatik sunulur. Örnek sunucu: `examples/mcp_example_server.py` (`mcp_servers` içindeki `ornek` girdisinde `enabled: true` yaparak deneyin). Resmi `mcp` Python paketi kullanılır (1.x ve 2.x ile uyumlu).

---

## Paketleme

`python scripts/make_zip.py --name CaYaDev-Agent` komutunda zip üst klasör adı `--name` ile ayarlanır; venv, önbellek, `data/` ve `config.yaml` dahil edilmez.

## Testler

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Testler gerçek model gerektirmez (Ollama sağlamlığı, düşünme/num_ctx/sohbet başına ayarlar, Durdur ve iptal uç noktası, MCP bağlama için tests/test_ollama_hardening.py, tests/test_ui_hardening.py ve tests/test_v4_features.py): `MockBackend` (config'te `type: mock`) ve senaryo tabanlı `ScriptedBackend` kullanılır. Kapsam: ajan döngüsü (adım sınırı, zaman aşımı, sunucu/istemci/karışık araçlar ve takip isteği, kaynaklar, araçsız modele geri düşme), adapter'lar, yetki kontrolü, istek sınırı, SSRF koruması (DNS ve yönlendirme dahil), log maskeleme, Ollama ve OpenAI uyumlu arka uçların stream ayrıştırması, model otomatik listeleme, MCP (gerçek stdio sunucusuyla) ve HTTP API uçtan uca.

---

## Mimari

```
            ┌──────────────── tek süreç (FastAPI + uvicorn) ────────────────┐
 Tarayıcı ──┤ /           statik arayüz (HTML/JS/CSS, derleme gerekmez)     │
 (yerel)    │ /ui/api/*   sohbet (SSE), geçmiş, ayarlar  [yalnız yerel+CSRF] │
            │                     │                                         │
 Dış hizmet ┤ /v1/chat/completions, /v1/models  [API anahtarı + sınır]      │
            │                     ▼                                         │
            │              Agent (ajan döngüsü) ── yetki: can_use_tool()    │
            │               │            │                                  │
            │   ToolCallAdapter    ToolRegistry: yerleşik araçlar + MCP     │
            │               │                                               │
            │   ModelRegistry ── ChatBackend: Ollama | OpenAI uyumlu | Mock │
            └───────────────────────────────────────────────────────────────┘
```

| Dosya | Görev |
|---|---|
| `tilvar/agent.py` | Ajan döngüsü, adım/zaman sınırı, istemci araçları, gizli sunucu adımları önbelleği |
| `tilvar/backends/` | Ollama, OpenAI uyumlu, mock arka uçlar; model kayıt defteri ve otomatik listeleme |
| `tilvar/adapters/` | Araç çağrısı ayrıştırma adapter'ları |
| `tilvar/tools/` | Yerleşik araçlar (web_search, url_reader, calculator, datetime, personal_notes) ve SSRF koruması |
| `tilvar/mcp_manager.py` | MCP istemcisi (stdio + HTTP) |
| `tilvar/auth.py` | API anahtarları, yetkiler, istek sınırı |
| `tilvar/api_openai.py`, `tilvar/api_ui.py` | HTTP uç noktaları |
| `tilvar/prompts.py` | Türkçe sistem promptu ("uydurma, bilmiyorum de, kaynak göster") |
