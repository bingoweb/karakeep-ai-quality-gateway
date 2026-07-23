# Karakeep AI Kalite Geçidi

[English README](README.md)

Karakeep’in release container’ına dokunmadan çalışan, OpenAI uyumlu bağımsız **etiket ve özet kalite geçidi** ile AI tarafından üretilen `liste:<kategori>` etiketlerini gerçek manuel liste üyeliğine dönüştüren idempotent otomasyon.

> Bu bir topluluk projesidir; Karakeep projesiyle resmî bağlantısı veya onayı yoktur.

## Neden gerekli?

Karakeep OpenAI uyumlu çıkarım sağlayıcılarını destekler. Ancak JSON şemasına uyan bir model cevabı her zaman iyi bir kategori, doğal Türkçe veya tutarlı etiket anlamına gelmez. Bu proje Karakeep ile model sunucusu arasına küçük bir kalite katmanı koyar ve Karakeep’i yamalamadan şu sorunları çözer:

- yabancı adlardaki ASCII `I` harfinin Türkçe küçük harfe çevrilirken bozulması;
- gereksiz yeni liste kategorileri;
- aynı ya da çok benzer etiketler;
- modelin `liste:` öneki, tire veya alt çizgi kullanması;
- eksik, genel veya doğal olmayan etiketler;
- kısa ya da tekrarlı özetler;
- kısa aralıklı timer’ın mevcut liste üyeliklerini yeniden yazması.

## Mimari

```text
Karakeep
   │ OpenAI uyumlu istek
   ▼
Karakeep AI Kalite Geçidi
   ├─ istek türünü tanır
   ├─ güçlü iç JSON şeması uygular
   ├─ Türkçe ve özel ad normalizasyonu yapar
   ├─ semantik kaliteyi doğrular
   ├─ en fazla bir düzeltme/karar çağrısı yapar
   └─ isteğe bağlı, yalnız özet için Gemini fallback
   │
   ▼
OpenAI uyumlu model sunucusu (genellikle Ollama)

Karakeep REST API ◀── systemd liste otomasyonu
```

Gateway ayrı bir Docker Compose projesidir. Karakeep veritabanı, volume’leri, release imajı ve kaynak kodu değişmez.

## Etiket sözleşmesi

Modelden beklenen iç çıktı:

```json
{
  "listCategory": "Yazılım Geliştirme",
  "primaryTag": "Karakeep",
  "secondaryTags": ["self hosted", "yer imi yönetimi"]
}
```

Karakeep’e dönen dış çıktı:

```json
{
  "tags": [
    "liste:yazılım-geliştirme",
    "karakeep",
    "self-hosted",
    "yer-imi-yönetimi"
  ]
}
```

Kalite kuralları:

- tam bir kategori, bir ana etiket ve iki yardımcı etiket;
- her ifade 1–3 kelime;
- tekrar ve yakın tekrar reddi;
- fazla genel ya da eksik ifadelerin reddi;
- Unicode NFC normalizasyonu;
- doğal boşluklu ifadelerin güvenli slug’a dönüştürülmesi;
- Türkçe harfleri doğru küçültürken `OpenAI`, `CTI`, `Threat Intelligence` gibi yabancı adlarda ASCII `I` harfinin korunması;
- worker promptundaki mevcut `liste:` kategorilerinin çıkarılması;
- `liste:ana-kategori` gibi örnek yer tutucuların yok sayılması;
- yeni kategori önerisinde, ikinci çağrının yalnız mevcut kategorilerden birini veya açık “yeni kategoriyi koru” kararını seçebilmesi.

## Özet sözleşmesi

İç JSON alanları:

- `subject`
- `mainPoint`
- `keyDetail`
- `significance`

Nihai özet:

- 120–260 kelime;
- 7–10 cümle;
- doğal Türkçe;
- Markdown ve başlık içermez;
- alanlar arasında aşırı tekrar içermez;
- Qwen için en fazla iki deneme kullanır;
- yalnız yerel doğrulama başarısızlığından sonra, yapılandırılmışsa Gemini fallback kullanır;
- başarılı kaynak metnin sonunda `(QW)` veya `(GEM)` olarak görünür.

## Liste otomasyonu

Otomasyon yalnız Karakeep’in resmî REST API’sini kullanır:

1. başarılı etiketlenmiş yer imlerini okur;
2. AI tarafından eklenmiş tek `liste:` etiketini bulur;
3. aynı adlı manuel listeyi kullanır veya yoksa oluşturur;
4. aynı adla akıllı liste varsa güvenli biçimde atlar;
5. listenin mevcut üyelerini bir kez okuyup bellekte önbelleğe alır;
6. yer imi zaten listedeyse `ZATEN LİSTEDE` yazar ve `PUT` göndermez;
7. yalnız eksik üyeliği ekler.

Karakeep’in üyelik `PUT` endpoint’i zaten idempotenttir. Buradaki ek kontrol, iki dakika gibi kısa timer aralıklarında gereksiz API çağrısını ve yanıltıcı logları azaltır.

## Uyumluluk

Referans sürüm, 23 Temmuz 2026 tarihinde Karakeep v0.32.0 API belgeleri ve OpenAI uyumlu sağlayıcı yapılandırmasıyla doğrulanmıştır:

- <https://docs.karakeep.app/configuration/different-ai-providers/>
- <https://docs.karakeep.app/configuration/environment-variables/>
- <https://docs.karakeep.app/api/karakeep-api/>

Karakeep yoğun biçimde geliştirildiği için her güncellemeden sonra `scripts/post-update-check.sh` çalıştırılmalı ve yeni ana sürümlerde API değişiklikleri incelenmelidir.

## Hızlı kurulum

### Gereksinimler

- Docker Engine ve Compose eklentisi;
- çalışan Karakeep;
- OpenAI uyumlu upstream, genellikle Ollama;
- JSON Schema structured output destekleyen model;
- liste otomasyonu için Python 3.11+ ve systemd.

### Gateway

```bash
git clone https://github.com/bingoweb/karakeep-ai-quality-gateway.git
cd karakeep-ai-quality-gateway
cp .env.example .env
```

`.env` içinde en az şu değerleri düzenleyin:

```dotenv
UPSTREAM_BASE_URL=http://ollama:11434/v1
TEXT_MODEL=qwen3.6:35b-a3b
KARAKEEP_DOCKER_NETWORK=karakeep_default
```

Gateway’i başlatın:

```bash
docker compose up -d --build
```

Health kontrolü:

```bash
docker compose exec -T gateway python - <<'PY'
import json, urllib.request
with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=10) as r:
    print(json.loads(r.read()))
PY
```

### Karakeep yönlendirmesi

Karakeep web servisi ortamına ekleyin:

```dotenv
OPENAI_API_KEY=local-gateway
OPENAI_BASE_URL=http://karakeep-ai-gateway:8000/v1
INFERENCE_TEXT_MODEL=qwen3.6:35b-a3b
```

Yalnız ortamı değişen Karakeep servisini yeniden oluşturun. Release container içinde kaynak dosyası düzenlemeyin.

### Liste otomasyonu

Karakeep arayüzünden bir API anahtarı oluşturun. Anahtarı root tarafından okunabilen ayrı dosyada saklayın:

```bash
sudo install -d -m 0700 /etc/karakeep-list-automation
sudo sh -c 'umask 077; cat > /etc/karakeep-list-automation/api-key'
# Anahtarı yapıştırın, Enter ve Ctrl-D.
```

Kurulum:

```bash
sudo install -m 0755 list-automation/karakeep-list-automation.py \
  /usr/local/sbin/karakeep-list-automation.py
sudo install -m 0644 systemd/karakeep-list-automation.service \
  /etc/systemd/system/karakeep-list-automation.service
sudo install -m 0644 systemd/karakeep-list-automation.timer \
  /etc/systemd/system/karakeep-list-automation.timer
sudo systemctl daemon-reload
sudo systemctl enable --now karakeep-list-automation.timer
```

Bir kez elle çalıştırıp sonucu inceleyin:

```bash
sudo systemctl start karakeep-list-automation.service
sudo journalctl -u karakeep-list-automation.service -n 100 --no-pager
```

## Testler

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_*.py' -v
```

Pakette slug, kategori çıkarma, mevcut kategori kararı, mekanik normalizasyon, istek yönlendirme, özet sözleşmesi ve liste üyeliği idempotency davranışını kapsayan 24 test bulunur.

## Ayrıntılı belgeler

- [Kurulum](docs/INSTALL.md)
- [Yapılandırma](docs/CONFIGURATION.md)
- [Mimari](docs/ARCHITECTURE.md)
- [Karakeep promptları](docs/KARAKEEP_PROMPTS.md)
- [Test ve doğrulama](docs/VALIDATION.md)
- [İşletim](docs/OPERATIONS.md)
- [Güncelleme ve geri dönüş](docs/UPGRADE.md)
- [Sorun giderme](docs/TROUBLESHOOTING.md)
- [Güvenlik](SECURITY.md)
- [Katkı rehberi](CONTRIBUTING.md)

## Sınırlamalar

- İstek sınıflandırması Karakeep tarzı promptlara göre hazırlanmıştır; özel promptlar üretimden önce test edilmelidir.
- Mevcut kategori eşleşmesi normalize edilmiş tam eşleşmedir; semantik eş anlamlı taksonomisi değildir.
- Gateway kendi istemci kimlik doğrulamasını yapmaz. Özel Docker ağında tutulmalı veya ayrıca kimlik doğrulamalı proxy kullanılmalıdır.
- Otomasyon manuel liste oluşturabilir. Timer etkinleştirilmeden önce test hesabında denenmelidir.
- Gemini etkinleştirildiğinde özet kaynağı Google API’sine gönderilir.
- Görsel çıkarım istekleri passthrough’dur; bu paket metin etiketleme ve özetlemeye odaklanır.

## Lisans

MIT — [LICENSE](LICENSE).
