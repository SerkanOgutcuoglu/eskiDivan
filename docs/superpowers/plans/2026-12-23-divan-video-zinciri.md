# Divan Şiiri Video Zinciri — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bir gazeli beyit → şerh → hoca onayı → sahne planı → anahtar kare → (Flow'da elle Veo) → altyazılı video zincirinden geçiren, her adımı kaydeden Python paketi + Colab notebook'ları.

**Architecture:** `divan` Python paketi saf, test edilebilir fonksiyonlar içerir; dış servisler (Gemini metin/görsel, Google Sheets, ffmpeg) ince katmanların arkasındadır ve testlerde sahtesiyle değiştirilir. Her gazelin verisi kendi klasöründe JSON olarak durur; Colab notebook'ları bu fonksiyonları sırayla çağıran ince kabuklardır. Video adımı (Veo/Flow) elle yapılır; paket bunun için liste üretir ve eksik klipleri denetler.

**Tech Stack:** Python 3.12, pydantic v2, google-genai, gspread (sadece Colab), PyYAML, ffmpeg, pytest. Yerelde `uv`, Colab'da `pip`.

**Spec:** `docs/superpowers/specs/2026-12-23-divan-animasyon-design.md`

## Global Constraints

- Python `>=3.12,<3.13` (3.15 için wheel yok; yerelde `uv` ile `-p 3.12`).
- Kod tanımlayıcıları ASCII (`serh`, `sahne`, `kare`); veri ve metin içerikleri Türkçe, UTF-8.
- Tüm dosya okuma/yazma `encoding="utf-8"`; JSON `ensure_ascii=False`.
- Onaylanmamış şerhten sahne planı, onaylanmamış sahne planından kare üretilemez (kod düzeyinde kapı).
- Her model çağrısı `log.jsonl`'a yazılır: zaman, adım, model adı, prompt sürümü, mod.
- Altyazı: her beyit için önce beytin aslı (2 mısra), sonra günümüz Türkçesi açıklama.
- Okuma süresi: `max(3.0, round(len(metin) / 14, 1))` saniye.
- Beyit başına 2–4 çekim; çekim süresi 2–8 sn (Veo klibi 8 sn).
- Video: 1920×1080, 24 fps, 16:9; beyitler arası 0.5 sn karartma geçişi, beyit içinde düz kesme.
- Tasvir politikası spec §7.6; mecaz varsayılanı `sembolik`.
- Gizli anahtarlar (Gemini API key) koda/dosyaya yazılmaz; ortam değişkeni `GEMINI_API_KEY` ya da Colab Secrets.
- Varsayılan modeller `divan/config.py`'de: metin `gemini-2.5-pro`, görsel `gemini-2.5-flash-image`; `DIVAN_METIN_MODELI` / `DIVAN_GORSEL_MODELI` ile değiştirilebilir.

## Review Focus

1. Türkçe karakterler (â î û ş ğ ı İ ç ö ü) — gazel/beyit metninde, SRT dosyasında ve videoya gömülü altyazıda bozulmadan çıkmalı (Task 2, Task 9 testleri).
2. Gemini geçersiz/eksik JSON döner ya da güvenlik filtresine takılır — tekrar dener, sonra hangi beyit/çekimde olduğunu söyleyen `UretimHatasi` verir; o ana kadarki ilerleme kaybolmaz (Task 3, Task 4, Task 7).
3. Notebook yeniden çalıştırılır — onaylı şerh/plan, hoca düzeltmeleri ve üretilmiş kareler üstüne yazılmaz (Task 2, Task 7).
4. Flow'dan indirilen klip eksik ya da yanlış adlandırılmış — kurgu başlamaz, eksik çekim kimliklerini listeler (Task 8).
5. Klipler farklı çözünürlük/fps/süre ile gelir ya da altyazı toplamı çekimlerden uzundur — normalize edilir, son kare dondurularak uzatılır (Task 9).

---

## Dosya Yapısı

```text
pyproject.toml
divan/
  __init__.py
  config.py          # model adları, okuma hızı vb. sabitler
  models.py          # pydantic veri modelleri
  store.py           # gazel klasörü, JSON okuma/yazma, log
  llm.py             # LLM protokolü, GeminiLLM, UretimHatasi
  serh.py            # şerh üretimi, örnek havuzu
  review.py          # hoca inceleme tablosu satırları, onay kapısı
  sheets.py          # gspread yapıştırıcısı (sadece Colab, test yok)
  sahne.py           # altyazı blokları, sahne planı üretimi ve doğrulaması
  kare.py            # karakter referansları + anahtar kareler
  flow.py            # Flow listesi, eksik klip denetimi
  altyazi.py         # zaman çizelgesi + SRT
  kurgu.py           # ffmpeg komutları, gazel videosu
  olcum.py           # düzeltme oranları, değerlendirme materyali
  prompts/serh.md
  prompts/sahne.md
tests/
  fakes.py           # FakeLLM
  test_*.py
notebooks/
  00_kurulum.ipynb 01_serh.ipynb 02_sahne.ipynb 03_kare.ipynb 04_kurgu.ipynb 05_olcum.ipynb
docs/flow-kilavuzu.md
veri/gazeller/<gazel_id>/
  gazel.yaml  serh_zeroshot.json  serh.json  inceleme_serh.json  serh_onayli.json
  sahne.json  inceleme_sahne.json  sahne_onayli.json
  karakterler/<karakter_id>.png  kareler/<cekim_id>.png  klipler/<cekim_id>.mp4
  flow_listesi.md  cikti/  log.jsonl
```

---

### Task 1: Proje iskeleti ve veri modelleri

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `divan/__init__.py`, `divan/config.py`, `divan/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces (`divan/models.py`, hepsi pydantic `BaseModel`):
  - `Beyit(id: str, misra1: str, misra2: str)` — `id` deseni `^b\d{2}$`
  - `Gazel(id: str, sair: str, baslik: str, donem: str, kaynak: str, beyitler: list[Beyit])` — `id` deseni `^[a-z0-9-]+$`, en az 1 beyit, beyit id'leri benzersiz
  - `KelimeAnlam(kelime: str, anlam: str)`
  - `Mecaz(ifade: str, tur: str, kastedilen: str)`
  - `Serh(beyit_id: str, kelimeler: list[KelimeAnlam], mecazlar: list[Mecaz], duz_anlam: str, kastedilen_anlam: str, katman: Literal["asik","tasavvufi","felsefi","karma"], aciklama: str)` — `aciklama` en fazla 220 karakter
  - `GazelSerhi(gazel_id: str, tema: str, serhler: list[Serh], model: str = "", prompt_surumu: str = "", mod: Literal["zero-shot","few-shot"] = "zero-shot")`
  - `StilKarti(donem, mekan, kostum, isik, renk_paleti, kamera_dili: str, yasaklar: list[str])`
  - `KarakterKarti(id: str, ad: str, tarif: str)`
  - `Cekim(id: str, beyit_id: str, sure_sn: float, gorunen: str, kamera: str, mecaz_gosterimi: str, gosterim: Literal["sembolik","birebir"], politika_gerekcesi: str, karakterler: list[str], kare_prompt: str, video_prompt: str)` — `id` deseni `^b\d{2}-c\d$`, `2 <= sure_sn <= 8`
  - `AltyaziBlogu(beyit_id: str, tur: Literal["beyit","aciklama"], metin: str, sure_sn: float)`
  - `SahnePlani(gazel_id: str, stil: StilKarti, karakterler: list[KarakterKarti], cekimler: list[Cekim], altyazilar: list[AltyaziBlogu] = [], model: str = "", prompt_surumu: str = "")`
  - `InceKayit(oge_id: str, onay: bool | None, duzeltme: str = "")` — `None` = henüz bakılmadı
- Produces (`divan/config.py`): `METIN_MODELI: str`, `GORSEL_MODELI: str` (env ile değişir), `OKUMA_HIZI = 14`, `MIN_OKUMA_SN = 3.0`, `CEKIM_MIN_SN = 2.0`, `CEKIM_MAX_SN = 8.0`, `VIDEO_GENISLIK = 1920`, `VIDEO_YUKSEKLIK = 1080`, `FPS = 24`, `BEYIT_GECIS_SN = 0.5`

- [ ] **Step 1: Araçları kur ve depoyu başlat**

Run: `winget install --id Git.Git -e --silent` (git yoksa), sonra `git init`. `pyproject.toml`'u elle yaz (`requires-python = ">=3.12,<3.13"`, paket `divan`, build backend `hatchling`): bağımlılıklar `pydantic>=2.7`, `google-genai>=1.0`, `pyyaml>=6`; geliştirme grubu `pytest>=8`. `.gitignore`: `.venv/`, `__pycache__/`, `veri/gazeller/*/kareler/`, `veri/gazeller/*/klipler/`, `veri/gazeller/*/karakterler/`, `veri/gazeller/*/cikti/`, `.env`.
Expected: `uv run -p 3.12 python -c "import pydantic"` hatasız.

- [ ] **Step 2: Failing testleri yaz** (`tests/test_models.py`)

```python
def test_gazel_turkce_karakterleri_korur():
    g = Gazel(id="fuzuli-1", sair="Fuzûlî", baslik="Su Kasidesi", donem="16. yy", kaynak="X",
              beyitler=[Beyit(id="b01", misra1="Saçma ey göz eşkden gönlümdeki odlara su", misra2="Kim bu denlü dutuşan odlara kılmaz çâre su")])
    assert Gazel.model_validate_json(g.model_dump_json()).beyitler[0].misra2.endswith("çâre su")

def test_gazel_id_ascii_slug_olmali():
    with pytest.raises(ValidationError): Gazel(id="Fuzûlî 1", ...)

def test_beyit_idleri_benzersiz_olmali(): ...  # iki "b01" → ValidationError
def test_cekim_suresi_2_ile_8_arasi():         # 1.5 ve 8.5 → ValidationError, 8.0 geçer
def test_aciklama_220_karakteri_asamaz():      # 221 karakter → ValidationError
def test_ince_kayit_varsayilan_bakilmadi():
    assert InceKayit(oge_id="b01", onay=None).duzeltme == ""
```

- [ ] **Step 3: Çalıştır, FAIL gör** — `uv run pytest tests/test_models.py -v` → ImportError.
- [ ] **Step 4: `divan/models.py` ve `divan/config.py`'yi yaz** (yukarıdaki imzalar; doğrulamalar `Field(pattern=..., ge=, le=, max_length=)` ve `model_validator`).
- [ ] **Step 5: Çalıştır, PASS gör** — `uv run pytest tests/test_models.py -v`.
- [ ] **Step 6: Commit** — `git add -A; git commit -m "proje iskeleti ve veri modelleri"`

---

### Task 2: Gazel deposu ve kayıt

**Files:**
- Create: `divan/store.py`, `veri/gazeller/ornek-gazel/gazel.yaml`
- Test: `tests/test_store.py`

**Interfaces:**
- Consumes: Task 1 modelleri.
- Produces (`divan/store.py`):
  - `KORUNAN = {"serh_onayli.json", "sahne_onayli.json", "inceleme_serh.json", "inceleme_sahne.json"}`
  - `class ZatenVar(Exception)`
  - `class GazelDeposu(kok: Path, gazel_id: str)`:
    - `dizin: Path` (`kok / gazel_id`)
    - `gazel() -> Gazel` (`gazel.yaml`'dan)
    - `yaz(ad: str, veri: BaseModel | list[BaseModel], ustune_yaz: bool = False) -> Path` — `ad in KORUNAN` ve dosya varsa ve `ustune_yaz=False` ise `ZatenVar`
    - `oku(ad: str, sema: type[T]) -> T | None`, `oku_liste(ad: str, sema: type[T]) -> list[T] | None`
    - `logla(adim: str, **alanlar) -> None` — `log.jsonl`'a `{"zaman": ISO8601, "adim": adim, **alanlar}` satırı
    - `kare_yolu(cekim_id) -> Path`, `klip_yolu(cekim_id) -> Path`, `karakter_yolu(karakter_id) -> Path`, `cikti_dizini() -> Path` (gerekirse oluşturur)
  - `tum_gazeller(kok: Path) -> list[str]` — `gazel.yaml` olan klasör adları, sıralı

- [ ] **Step 1: Failing testler**

```python
def test_gazel_yaml_utf8_okunur(tmp_path): # "Bâkî" içeren yaml → gazel().sair == "Bâkî"
def test_json_turkce_karakterleri_kacislamaz(tmp_path):
    depo.yaz("serh.json", serhi); assert "kastedilen" in (depo.dizin/"serh.json").read_text("utf-8") and "\\u" not in ...
def test_korunan_dosya_ustune_yazilmaz(tmp_path):
    depo.yaz("serh_onayli.json", s); with pytest.raises(ZatenVar): depo.yaz("serh_onayli.json", s)
def test_korunan_dosya_bilerek_ustune_yazilir(tmp_path): # ustune_yaz=True geçer
def test_log_satir_ekler(tmp_path): # iki logla → 2 satır, her biri geçerli JSON, "adim" alanı var
def test_oku_yoksa_none(tmp_path)
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_store.py -v`
- [ ] **Step 3: `divan/store.py`'yi yaz**; `ornek-gazel/gazel.yaml`'a 2 beyitlik deneme gazeli (Fuzûlî "Su Kasidesi"nin ilk iki beyti) koy.
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Commit** — `git commit -m "gazel deposu ve log"`

---

### Task 3: LLM katmanı (Gemini + sahte)

**Files:**
- Create: `divan/llm.py`, `tests/fakes.py`
- Test: `tests/test_llm.py`

**Interfaces:**
- Produces (`divan/llm.py`):
  - `class UretimHatasi(Exception)` — mesajında hangi öğe (`oge_id`) olduğu yazar
  - `class LLM(Protocol)`: `metin_modeli: str`, `gorsel_modeli: str`, `json_uret(prompt: str, sema: type[T], oge_id: str = "") -> T`, `gorsel_uret(prompt: str, referanslar: list[Path], oge_id: str = "") -> bytes`
  - `class GeminiLLM(api_key: str | None = None, metin_modeli: str = config.METIN_MODELI, gorsel_modeli: str = config.GORSEL_MODELI, deneme: int = 3)` — `google.genai.Client`; `json_uret` `response_mime_type="application/json"` + `response_schema=sema` kullanır, yanıtı `sema.model_validate_json` ile doğrular; geçersiz JSON, boş yanıt, güvenlik engeli veya API hatasında üstel bekleme (1, 2, 4 sn) ile `deneme` kez tekrar, sonra `UretimHatasi`. `gorsel_uret` referans görselleri `Part.from_bytes` ile ekler, 16:9 ister, ilk görsel parçasının baytlarını döner; görsel yoksa aynı tekrar/hata kuralı.
- Produces (`tests/fakes.py`): `class FakeLLM(yanitlar: list[str | Exception] = [], gorsel: bytes = PNG_1x1)` — `json_uret` sıradaki yanıtı `sema.model_validate_json` ile döner ya da istisnayı fırlatır; `cagrilar: list[tuple[str, str]]` (tür, prompt) kaydeder; `metin_modeli = "fake-metin"`.

- [ ] **Step 1: Failing testler** — `GeminiLLM` iç istemcisi `_client` öznitelik olarak enjekte edilebilir olmalı (testte sahte `models.generate_content`).

```python
def test_gecersiz_json_sonra_gecerli_yanit_tekrar_dener(): # 1. çağrı "{bozuk", 2. geçerli → sonuç döner, 2 çağrı
def test_hep_gecersizse_uretim_hatasi_oge_id_ile(): # 3 bozuk → UretimHatasi, "b03" mesajda
def test_bos_yanit_guvenlik_engeli_hata_sayilir():   # text=None → tekrar
def test_fake_llm_sirali_yanit_verir()
```
Testlerde `time.sleep` monkeypatch ile sıfırlanır.

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_llm.py -v`
- [ ] **Step 3: `divan/llm.py` ve `tests/fakes.py`'yi yaz.**
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Gerçek API duman testi (elle, isteğe bağlı)** — `GEMINI_API_KEY` varken `uv run python -c "from divan.llm import GeminiLLM; ..."` ile küçük bir `KelimeAnlam` üretimi; model adı geçersizse `config.py` varsayılanını AI Studio'daki güncel ada göre düzelt.
- [ ] **Step 6: Commit** — `git commit -m "LLM katmanı"`

---

### Task 4: Şerh üretimi

**Files:**
- Create: `divan/serh.py`, `divan/prompts/serh.md`
- Test: `tests/test_serh.py`

**Interfaces:**
- Consumes: `Gazel`, `GazelSerhi`, `Serh`, `LLM`, `UretimHatasi`, `GazelDeposu`.
- Produces (`divan/serh.py`):
  - `PROMPT_SURUMU = "serh-v1"`
  - `serh_uret(gazel: Gazel, llm: LLM, ornekler: list[tuple[Beyit, Serh]] = [], duzeltmeler: dict[str, str] = {}, mevcut: GazelSerhi | None = None) -> GazelSerhi` — `ornekler` boşsa `mod="zero-shot"`, değilse `"few-shot"`. `duzeltmeler` ve `mevcut` verilirse sadece düzeltme olan beyitler yeniden üretilir (hocanın düzeltme metni prompt'a "uzman düzeltmesi" olarak girer), diğerleri `mevcut`tan aynen alınır. Dönen şerhler gazelin beyit id'lerini birebir kapsamalı; eksik/fazla varsa eksikleri prompt'a ekleyip bir kez tekrar, sonra `UretimHatasi`.
  - `ornek_havuzu(kok: Path, haric: str, en_fazla: int = 6) -> list[tuple[Beyit, Serh]]` — diğer gazellerin `serh_onayli.json`'larından
  - `serh_adimi(depo: GazelDeposu, llm: LLM) -> GazelSerhi` — `serh_zeroshot.json` yoksa zero-shot üretip yazar (ölçüm temeli); sonra örnek havuzu doluysa few-shot üretir, değilse zero-shot'ı kopyalar; sonucu `serh.json`'a yazar; her çağrıyı loglar.
- `prompts/serh.md`: rol (divan edebiyatı şârihi), çıktı alanlarının açıklaması, mecazların birebir değil kastedilen anlamıyla açıklanması, `aciklama` alanının günümüz Türkçesiyle ≤220 karakter olması, `{tema_talimati}`, `{ornekler}`, `{duzeltmeler}`, `{beyitler}` yer tutucuları.

- [ ] **Step 1: Failing testler**

```python
def test_zero_shot_mod_ve_surum_yazilir():   # ornekler=[] → mod=="zero-shot", prompt_surumu=="serh-v1", model=="fake-metin"
def test_ornek_varsa_few_shot_ve_prompta_girer(): # FakeLLM.cagrilar[0] prompt'ta örnek beytin mısraı geçer
def test_eksik_beyit_bir_kez_tekrar_sonra_hata(): # iki kez b02 eksik → UretimHatasi("b02")
def test_duzeltme_sadece_ilgili_beyti_yeniler():  # mevcut b01,b02; duzeltmeler={"b02": "..."} → b01 aynı nesne içeriği, prompt'ta düzeltme metni var, prompt'ta b01 mısraı yok
def test_serh_adimi_zeroshot_dosyasini_bir_kez_yazar(tmp_path): # iki kez çağır → serh_zeroshot.json ilk içerik korunur
def test_ornek_havuzu_kendi_gazelini_haric_tutar(tmp_path)
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_serh.py -v`
- [ ] **Step 3: `divan/serh.py` ve `prompts/serh.md`'yi yaz** (prompt `importlib.resources` ile okunur).
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Commit** — `git commit -m "şerh üretimi"`

---

### Task 5: Hoca inceleme tablosu ve onay kapısı

**Files:**
- Create: `divan/review.py`, `divan/sheets.py`
- Test: `tests/test_review.py`

**Interfaces:**
- Consumes: `Gazel`, `GazelSerhi`, `SahnePlani`, `InceKayit`, `GazelDeposu`.
- Produces (`divan/review.py`):
  - `BASLIK = ["oge_id", "metin", "oneri", "onay", "duzeltme"]`
  - `serh_satirlari(gazel: Gazel, serhi: GazelSerhi) -> list[list[str]]` — başlık + beyit başına satır; `metin` = iki mısra; `oneri` = okunaklı şerh (kelimeler, mecazlar, düz anlam, kastedilen anlam, açıklama, satır sonlarıyla); `onay`, `duzeltme` boş
  - `sahne_satirlari(plan: SahnePlani) -> list[list[str]]` — ilk satır `oge_id="stil"` (stil + karakter kartları), sonra çekim başına satır (`metin` = beyit id + görünen, `oneri` = kamera, mecaz gösterimi, gösterim türü, politika gerekçesi)
  - `satirlari_oku(satirlar: list[list[str]]) -> list[InceKayit]` — `onay`: `evet/e/✓/x/onay` (büyük-küçük harf duyarsız, Türkçe `İ` dahil) → `True`; `hayır/h/red` → `False`; boş → `None`
  - `class OnayEksik(Exception)` — eksik/reddedilen/düzeltmeli öğe id'lerini listeler
  - `duzeltmeler(kayitlar: list[InceKayit]) -> dict[str, str]` — düzeltme metni olan ya da `onay=False` olanlar
  - `onayla_serh(depo: GazelDeposu, kayitlar: list[InceKayit]) -> GazelSerhi` — `inceleme_serh.json` geçmişine ekler (her tur ayrı kayıt, `tur` numarasıyla); tüm beyitler `onay=True` ve düzeltmesizse `serh.json`'u `serh_onayli.json` olarak yazar, değilse `OnayEksik`
  - `onayla_sahne(depo, kayitlar) -> SahnePlani` — aynısı sahne için (`stil` dahil tüm öğeler)
- Produces (`divan/sheets.py`, Colab'a özel, test yok): `tabloya_yaz(sheet_url: str, sekme: str, satirlar)`, `tablodan_oku(sheet_url: str, sekme: str) -> list[list[str]]` — `gspread` + `google.colab.auth`.

- [ ] **Step 1: Failing testler**

```python
def test_satir_basligi_ve_beyit_sayisi()
def test_onay_varyantlari():  # "EVET","e","✓","ONAY","Evet " → True; "HAYIR","hayır","red" → False; "" → None
def test_duzeltmeli_beyit_onaylanmis_sayilmaz(tmp_path): # onay=evet ama düzeltme dolu → OnayEksik(["b02"])
def test_hepsi_onayliysa_serh_onayli_yazilir(tmp_path)
def test_inceleme_gecmisi_turlari_korur(tmp_path): # iki tur → inceleme_serh.json'da tur 1 ve 2
def test_sahne_onayinda_stil_satiri_zorunlu(tmp_path)
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_review.py -v`
- [ ] **Step 3: `review.py` ve `sheets.py`'yi yaz.** İnceleme geçmişi için `store.py`'de korunan dosya `ustune_yaz=True` ile bilinçli güncellenir.
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Commit** — `git commit -m "hoca inceleme tablosu ve onay kapısı"`

---

### Task 6: Sahne planı

**Files:**
- Create: `divan/sahne.py`, `divan/prompts/sahne.md`
- Test: `tests/test_sahne.py`

**Interfaces:**
- Consumes: Task 1 modelleri, `LLM`, `GazelDeposu`, `OnayEksik`.
- Produces (`divan/sahne.py`):
  - `PROMPT_SURUMU = "sahne-v1"`
  - `okuma_suresi(metin: str) -> float` — `max(MIN_OKUMA_SN, round(len(metin) / OKUMA_HIZI, 1))`
  - `altyazilari_hesapla(gazel: Gazel, serhi: GazelSerhi) -> list[AltyaziBlogu]` — her beyit için sırayla `beyit` bloğu (`misra1 + "\n" + misra2`) ve `aciklama` bloğu (`serh.aciklama`). Altyazıyı LLM değil kod belirler.
  - `beyit_min_suresi(altyazilar, beyit_id) -> float` — o beytin bloklarının toplamı
  - `plani_dogrula(plan: SahnePlani, gazel: Gazel) -> list[str]` — sorun listesi (Türkçe cümleler): her beyit 2–4 çekim; çekim id'si beyit id'siyle başlar; `karakterler` içindeki id'ler karakter kartlarında var; `gosterim == "birebir"` ise `politika_gerekcesi` boş değil; beyit çekim süreleri toplamı `< beyit_min_suresi` ise sorun **değil** (kurgu dondurarak uzatır) ama toplam `< beyit_min_suresi - 4` ise sorun ("çekim eksik")
  - `sahne_plani_uret(gazel: Gazel, serhi_onayli: GazelSerhi, llm: LLM, duzeltmeler: dict[str, str] = {}, mevcut: SahnePlani | None = None) -> SahnePlani` — prompt'a stil politikası (spec §7.6), her beytin onaylı şerhi ve min süresi girer; LLM `altyazilar` hariç planı döner; `altyazilar` koddan doldurulur; `plani_dogrula` sorun verirse sorunlar prompt'a eklenip bir kez tekrar, sonra `UretimHatasi`. `duzeltmeler` anahtarları çekim id'leri veya `"stil"`; verilirse sadece ilgili çekimler/stil yeniden üretilir.
  - `sahne_adimi(depo: GazelDeposu, llm: LLM) -> SahnePlani` — `serh_onayli.json` yoksa `OnayEksik`; planı `sahne.json`'a yazar, loglar.
- `prompts/sahne.md`: gerçekçi, sinematik, dönem uygun; mecaz varsayılanı sembolik; yasaklar (kutsal figür/mekân içi tasvir yok; sevgili gerekirse silüet/arkadan/uzak plan); her çekim için alanlar; `kare_prompt` ve `video_prompt` İngilizce (görsel modeller için), diğer alanlar Türkçe.

- [ ] **Step 1: Failing testler**

```python
def test_okuma_suresi_alt_sinir():      assert okuma_suresi("kısa") == 3.0
def test_okuma_suresi_uzun_metin():      assert okuma_suresi("a" * 70) == 5.0
def test_altyazi_once_beyit_sonra_aciklama():  # türler sırası ["beyit","aciklama","beyit","aciklama"]
def test_tek_cekimli_beyit_sorunlu()
def test_birebir_gosterim_gerekcesiz_sorunlu()
def test_bilinmeyen_karakter_sorunlu()
def test_llm_altyazisi_yok_sayilir_koddan_gelir()
def test_dogrulama_basarisizsa_bir_kez_tekrar_sonra_hata()
def test_onaysiz_serhle_sahne_adimi_reddedilir(tmp_path): # OnayEksik
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_sahne.py -v`
- [ ] **Step 3: `sahne.py` ve `prompts/sahne.md`'yi yaz.**
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Commit** — `git commit -m "sahne planı"`

---

### Task 7: Karakter referansları ve anahtar kareler

**Files:**
- Create: `divan/kare.py`
- Test: `tests/test_kare.py`

**Interfaces:**
- Consumes: `SahnePlani`, `LLM.gorsel_uret`, `GazelDeposu`, `OnayEksik`, `UretimHatasi`.
- Produces (`divan/kare.py`):
  - `stil_metni(stil: StilKarti) -> str` — İngilizce görsel prompt öneki (dönem, mekân, kostüm, ışık, palet, kamera dili, "photorealistic, cinematic, 16:9") + yasaklar "avoid: ..."
  - `karakter_referanslari(depo: GazelDeposu, plan: SahnePlani, llm: LLM, yeniden: list[str] = []) -> dict[str, Path]` — her karakter için tam boy, nötr arka planlı referans; dosya varsa ve `yeniden`'de değilse atlar
  - `kare_promptu(cekim: Cekim, plan: SahnePlani) -> str` — `stil_metni` + çekimdeki karakterlerin tarifleri + `cekim.kare_prompt`
  - `kareleri_uret(depo: GazelDeposu, llm: LLM, yeniden: list[str] = []) -> list[Path]` — `sahne_onayli.json` yoksa `OnayEksik`; her çekim için ilgili karakter referanslarını `referanslar` olarak verir; var olan kareyi `yeniden`'de değilse atlar; bir çekim `UretimHatasi` verirse diğerlerine devam eder, sonunda başarısızları içeren `UretimHatasi` fırlatır (üretilenler diskte kalır); her üretimi loglar (`cekim_id`, model, prompt).

- [ ] **Step 1: Failing testler**

```python
def test_onaysiz_planla_kare_uretilmez(tmp_path)
def test_var_olan_kare_atlanir(tmp_path):    # ikinci çağrıda FakeLLM görsel çağrısı 0
def test_yeniden_listesi_ustune_yazar(tmp_path)
def test_karakter_referansi_kareye_eklenir(tmp_path): # FakeLLM referanslar argümanında karakter png yolu
def test_bir_kare_hatasi_digerlerini_durdurmaz(tmp_path): # 3 çekim, 2.si hata → 2 png var, UretimHatasi("b01-c2")
def test_stil_yasaklari_prompta_girer()
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_kare.py -v`
- [ ] **Step 3: `divan/kare.py`'yi yaz.**
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Commit** — `git commit -m "karakter referansları ve anahtar kareler"`

---

### Task 8: Flow listesi ve klip denetimi

**Files:**
- Create: `divan/flow.py`, `docs/flow-kilavuzu.md`
- Test: `tests/test_flow.py`

**Interfaces:**
- Consumes: `SahnePlani`, `GazelDeposu`.
- Produces (`divan/flow.py`):
  - `flow_listesi(depo: GazelDeposu, plan: SahnePlani) -> Path` — `flow_listesi.md`: çekim sırasına göre tablo (`cekim_id`, kare dosyası, süre, `video_prompt`, kaydedilecek ad `klipler/<cekim_id>.mp4`)
  - `class KlipEksik(Exception)` — eksik çekim id'leri
  - `eksik_klipler(depo: GazelDeposu, plan: SahnePlani) -> list[str]` — `klipler/` altında `<cekim_id>.mp4` yoksa ya da 0 bayt ise listeye girer; büyük-küçük harf farkı ve `.MP4` uzantısı kabul edilir ama `<cekim_id>.mp4`'e yeniden adlandırılır
  - `klipleri_denetle(depo, plan) -> None` — eksik varsa `KlipEksik`
- `docs/flow-kilavuzu.md`: Flow'a giriş, "kareden videoya" modu, kareyi yükleme, `video_prompt`'u yapıştırma, 16:9 / 8 sn seçimi, beğenilmezse yeniden üretme, indirme ve doğru adla `klipler/`'e koyma (Drive yolu), kredi notu. Ekran adları değişebileceği için adım başlıkları genel tutulur.

- [ ] **Step 1: Failing testler**

```python
def test_liste_tum_cekimleri_sirayla_icerir(tmp_path)
def test_eksik_ve_bos_klip_raporlanir(tmp_path)   # b01-c2 yok, b02-c1 0 bayt → ["b01-c2","b02-c1"]
def test_buyuk_harf_uzanti_duzeltilir(tmp_path)   # "B01-C1.MP4" → "b01-c1.mp4" olur, eksik sayılmaz
def test_denetim_eksikte_hata_verir(tmp_path)
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_flow.py -v`
- [ ] **Step 3: `flow.py` ve `docs/flow-kilavuzu.md`'yi yaz.**
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Commit** — `git commit -m "Flow listesi ve klip denetimi"`

---

### Task 9: Altyazı ve kurgu

**Files:**
- Create: `divan/altyazi.py`, `divan/kurgu.py`
- Test: `tests/test_altyazi.py`, `tests/test_kurgu.py`

**Interfaces:**
- Consumes: `SahnePlani`, `AltyaziBlogu`, `GazelDeposu`, `klipleri_denetle`, config video sabitleri.
- Produces (`divan/altyazi.py`):
  - `Segment(beyit_id: str, baslangic: float, bitis: float, cekimler: list[tuple[str, float]])` (dataclass; `cekimler` = (çekim id, ekrandaki süre))
  - `zaman_cizelgesi(plan: SahnePlani) -> list[Segment]` — beyit süresi = `max(çekim süreleri toplamı, altyazı blokları toplamı)`; fark son çekime eklenir (son kare dondurulacak); beyitler arka arkaya, aralarında `BEYIT_GECIS_SN`
  - `srt_uret(plan: SahnePlani, cizelge: list[Segment] | None = None) -> str` — bloklar beyit başlangıcından itibaren ardışık; zaman `HH:MM:SS,mmm`; mısralar iki satır
  - `srt_yaz(depo, plan) -> Path` — `cikti/<gazel_id>.srt`, UTF-8 (BOM'suz)
- Produces (`divan/kurgu.py`):
  - `normalize_komutu(girdi: Path, cikti: Path, sure: float) -> list[str]` — `scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,fps=24,tpad=stop_mode=clone:stop_duration=<gerekirse>`, `-t <sure>`, `-an`, `libx264`, `yuv420p`
  - `birlestir_komutu(parcalar: list[Path], cikti: Path, gecis_sonrasi: list[int]) -> list[str]` — beyit sınırlarında `fade` ile 0.5 sn karartma (`gecis_sonrasi` = beyit son parçalarının indeksleri), concat
  - `altyazi_gom_komutu(girdi: Path, srt: Path, cikti: Path) -> list[str]` — `subtitles=<srt>:charenc=UTF-8:force_style='FontName=Noto Serif,FontSize=26,Outline=2,MarginV=60'`
  - `gazel_videosu(depo: GazelDeposu, beyit_videolari: bool = True) -> Path` — `sahne_onayli.json` okur, `klipleri_denetle`, çizelge, normalize → birleştir → altyazı göm; çıktı `cikti/<gazel_id>.mp4` ve istenirse `cikti/<gazel_id>-<beyit_id>.mp4`; ffmpeg hatasında stderr'in son 20 satırıyla `RuntimeError`; loglar
  - `ffmpeg_var() -> bool`

- [ ] **Step 1: Failing testler**

```python
def test_cizelge_altyazi_uzunsa_son_cekim_uzar():  # çekimler 3+3, altyazı 4+5 → son çekim 6.0, segment 9.0
def test_cizelge_beyitler_arasi_gecis():           # 2. segment başlangıcı = 1. bitiş + 0.5
def test_srt_zaman_bicimi_ve_sira():               # "00:00:00,000 --> 00:00:04,000" ilk blok
def test_srt_turkce_karakter_korunur(tmp_path):    # "çâre" dosyada aynen, BOM yok
def test_normalize_komutu_cozunurluk_fps()
def test_altyazi_komutu_utf8_ve_font()
@pytest.mark.skipif(not ffmpeg_var(), reason="ffmpeg yok")
def test_uctan_uca_renkli_kliplerle(tmp_path):     # ffmpeg ile farklı boyutlu 2 renkli klip üret (640x480 30fps, 1280x720 25fps) → gazel_videosu → ffprobe: 1920x1080, 24 fps, süre ≈ çizelge toplamı ±0.3
def test_eksik_klipte_kurgu_baslamaz(tmp_path):    # KlipEksik
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_altyazi.py tests/test_kurgu.py -v`
- [ ] **Step 3: `altyazi.py` ve `kurgu.py`'yi yaz.** Yerelde ffmpeg yoksa `winget install Gyan.FFmpeg`.
- [ ] **Step 4: PASS gör** (uçtan uca test ffmpeg kuruluyken çalışmalı)
- [ ] **Step 5: Commit** — `git commit -m "altyazı ve kurgu"`

---

### Task 10: Ölçüm ve değerlendirme materyali

**Files:**
- Create: `divan/olcum.py`
- Test: `tests/test_olcum.py`

**Interfaces:**
- Consumes: `GazelDeposu`, `tum_gazeller`, `GazelSerhi`, `InceKayit`, `Gazel`.
- Produces (`divan/olcum.py`):
  - `inceleme_ozeti(depo: GazelDeposu) -> dict` — `{"gazel_id", "beyit_sayisi", "serh_tur_sayisi", "ilk_turda_onaylanan_beyit", "duzeltilen_beyit", "duzeltme_orani", "sahne_tur_sayisi", "duzeltilen_cekim", "kare_uretim_sayisi", "kare_yeniden_uretim"}` — inceleme geçmişi ve `log.jsonl`'dan
  - `genel_ozet(kok: Path) -> list[dict]` ve `ozet_csv(kok: Path, cikti: Path) -> Path`
  - `taban_puanlama_tablosu(kok: Path) -> list[list[str]]` — başlık `["gazel_id","beyit_id","beyit","ham_serh","onayli_serh","puan_1_5","not"]`; her beyit için `serh_zeroshot.json` ile `serh_onayli.json` yan yana (hoca dönem sonunda tek seferde puanlar; Gemini'nin ham doğruluğu buradan)
  - `degerlendirme_materyali(depo: GazelDeposu, cikti: Path) -> list[Path]` — `metin_sayfasi.html` (yazdırılabilir; gazel metni + kelime sözlüğü, şerh/açıklama YOK — metin grubu için), `puanlama.csv` (başlık `["katilimci_id","grup","soru_no","cevap","puan"]`), `anlam_dogrulugu.csv` (başlık `["degerlendirici","gazel_id","beyit_id","puan_1_5","not"]`, beyit başına satır)

- [ ] **Step 1: Failing testler**

```python
def test_duzeltme_orani(tmp_path):  # 4 beyit, tur1'de 1 düzeltme → duzeltme_orani == 0.25, ilk_turda_onaylanan_beyit == 3
def test_taban_tablosu_ham_ve_onayliyi_yan_yana_koyar(tmp_path)
def test_metin_sayfasi_serh_icermez(tmp_path):  # html'de kastedilen_anlam metni geçmez, mısra geçer
def test_csv_basliklari(tmp_path)
```

- [ ] **Step 2: FAIL gör** — `uv run pytest tests/test_olcum.py -v`
- [ ] **Step 3: `divan/olcum.py`'yi yaz.**
- [ ] **Step 4: PASS gör**
- [ ] **Step 5: Commit** — `git commit -m "ölçüm ve değerlendirme materyali"`

---

### Task 11: Colab notebook'ları ve uçtan uca deneme

**Files:**
- Create: `notebooks/00_kurulum.ipynb` … `05_olcum.ipynb`, `README.md`
- Test: `tests/test_uctan_uca.py`

**Interfaces:**
- Consumes: tüm önceki task'ların `*_adimi`, `onayla_*`, `kareleri_uret`, `flow_listesi`, `gazel_videosu`, `olcum` fonksiyonları ve `sheets.py`.
- Notebook'lar ince kabuktur; her biri en üstte `GAZEL_ID` ve `SHEET_URL` hücresi içerir:
  - `00_kurulum`: Drive bağla, `%pip install -e /content/drive/MyDrive/eskiDivan`, `apt-get install -y ffmpeg fonts-noto`, Colab Secrets'tan `GEMINI_API_KEY`, `GeminiLLM` ile duman testi.
  - `01_serh`: `serh_adimi` → `serh_satirlari` → `tabloya_yaz(sekme=f"{GAZEL_ID}-serh")`; ikinci bölüm: `tablodan_oku` → `onayla_serh`; `OnayEksik` olursa `serh_uret(..., duzeltmeler=, mevcut=)` → tabloya yeni tur.
  - `02_sahne`: aynı döngü, sahne için (`sekme=f"{GAZEL_ID}-sahne"`).
  - `03_kare`: `karakter_referanslari` → `kareleri_uret` → küçük resim ızgarası gösterimi → `yeniden` listesiyle tekrar → `flow_listesi`.
  - `04_kurgu`: `klipleri_denetle` → `srt_yaz` → `gazel_videosu` → video önizleme.
  - `05_olcum`: `ozet_csv`, `taban_puanlama_tablosu` → tabloya, `degerlendirme_materyali`.
- `README.md`: kurulum (Drive'a kopyalama, API anahtarı, Sheets paylaşımı), gazel ekleme (`gazel.yaml` biçimi), notebook sırası, hoca için 5 satırlık "tabloyu nasıl doldururum" notu.

- [ ] **Step 1: Failing test** — `tests/test_uctan_uca.py::test_ornek_gazel_sahte_llm_ile_videoya_kadar`: `ornek-gazel`'i tmp'ye kopyala; FakeLLM'e geçerli şerh ve sahne JSON'ları ver; `serh_adimi` → tüm satırlar "evet" ile `onayla_serh` → `sahne_adimi` → `onayla_sahne` → `kareleri_uret` → ffmpeg ile renkli klipleri `klipler/`'e koy → `gazel_videosu`. Assert: `cikti/ornek-gazel.mp4` ve `.srt` var, `inceleme_ozeti()["duzeltme_orani"] == 0.0`, `log.jsonl`'da `serh`, `sahne`, `kare`, `kurgu` adımları var. ffmpeg yoksa skip.
- [ ] **Step 2: FAIL gör, eksik bağlantıları düzelt, PASS gör** — `uv run pytest -v` (tüm paket)
- [ ] **Step 3: Notebook'ları ve README'yi yaz**; `uv run python -c "import json,glob; [json.load(open(f, encoding='utf-8')) for f in glob.glob('notebooks/*.ipynb')]"` hatasız.
- [ ] **Step 4: Gerçek deneme (elle, kullanıcıyla)** — Colab'da `ornek-gazel` ile 00→04 sırayla: gerçek Gemini şerhi, Sheets'e yazma/okuma, 1–2 kare, Flow'da 1 klip, kurgu. Çıkan sorunlar ayrı düzeltme commit'leri olur.
- [ ] **Step 5: Commit** — `git commit -m "Colab notebook'ları ve uçtan uca deneme"`
