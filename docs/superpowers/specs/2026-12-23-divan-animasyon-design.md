# Divan Şiirini Anlatan Video Üretim Sistemi — Tasarım

Tarih: 2026-12-23 · Durum: kullanıcı onayı bekliyor (inceleme yapıldı)

## 1. Amaç ve neden

Eski divan şiirleri (gazel) bugünün okuru için zor: Osmanlı Türkçesi, yoğun mecaz
ve sembol dili (mey, sâkî, gül-bülbül, zülf, mum-pervane…). Proje, bir gazeli
**beyit beyit anlamını doğru aktaran kısa videolara** çeviren bir sistem kurar.

Bağlam: **TÜBİTAK öğrenci projesi**. Bu yüzden asıl çıktı tek tek videolar değil,
**tekrarlanabilir, ölçülebilir bir üretim zinciri** ve bu zincirin işe yaradığının
gösterilmesidir. Danışman bir edebiyatçıdır ve zincirde uzman denetçi rolündedir.

Ücretli hazır AI video siteleri pahalı; öğrencinin **Google AI Pro (öğrenci)**
aboneliği ve ücretsiz/ucuz araçlar kullanılır.

## 2. Hedefler

1. **Anlamı doğru aktarmak** — birinci öncelik. Video, beytin kastedilen anlamını
   (mecazın arkasındaki anlamı) göstermeli; kelimeleri birebir resmetmemeli.
2. **Sistemin çalışabilirliğini göstermek** — birkaç gazel (2–4) uçtan uca işlenir.
3. Detaylı, gerçekçi, profesyonel görünen görüntü.
4. Her adımın çıktısı kayıtlı olmalı (rapor için veri ve tekrarlanabilirlik).

## 3. Kapsam dışı (şimdilik)

- Seslendirme, müzik, ses efekti.
- Çok sayıda şiir / ölçeklenebilirlik.
- Tam otomatik video üretimi (video adımı elle yapılabilir; bkz. §6).
- Web sitesi, uygulama, son kullanıcı arayüzü.

## 4. Başarısızlık sayılacak durumlar (anti-hedefler)

- Video güzel ama beyti **yanlış veya yüzeysel** anlatıyor (ör. tasavvufi "mey"i
  sadece şarap içen adam olarak göstermek).
- Hoca onayından geçmemiş bir şerh videoya dönüşüyor.
- Dinî hassasiyetleri zedeleyen tasvir (peygamber/kutsal figür tasviri vb.).
- Sahneden sahneye karakter/üslup tutarsızlığı yüzünden izleyicinin kopması.
- Sonuç tekrar üretilemiyor (hangi prompt'la, hangi modelle yapıldığı belli değil).

## 5. Kısıtlar

- Bütçe: Google AI Pro öğrenci aboneliği (Gemini, Veo/Flow kredisi, muhtemelen
  Colab Pro avantajları). Ek ödeme yok ya da asgari.
- Veo kredisi sınırlı → video sadece onaylanmış sahnelere harcanır.
- Abonelik kredisi Gemini uygulaması/Flow içindir; Veo'nun API üzerinden kullanımı
  büyük ihtimalle ayrı ücretlidir (**doğrulanmalı**). Bu yüzden video adımı Flow'da
  elle yapılır varsayılır.
- Kullanıcı kodu Colab'da çalıştırır; kodu yapay zekâ asistanı yazar.
- Şiir metni güvenilir bir edisyondan (hocanın verdiği) alınır; OCR/Osmanlıca
  harf çevirisi kapsam dışı.

## 6. Değerlendirilen yaklaşımlar

| | A. Google ağırlıklı | B. Tamamen açık kaynak (Colab) | C. Karma |
|---|---|---|---|
| Şerh + sahne planı | Gemini | Gemini | Gemini |
| Anahtar kare | Nano Banana / Imagen | Flux | ikisi |
| Video | Veo (Flow) | Wan 2.2 (ComfyUI, A100) | Veo + Wan |
| Kalite | en yüksek | orta | yüksek |
| Otomasyon | video adımı elle | tam | kısmi |
| Risk | kredi sınırı | kurulum zahmeti, compute unit | karmaşıklık |

**Seçilen: A.** Neden: kapsam küçük (birkaç gazel), öncelik anlam ve kalite.
Projenin özgün ve ölçülebilir kısmı (beyit → şerh → onay → sahne planı → kare)
tamamen otomatik; video üretimi zincirin sonunda **değiştirilebilir motor**
olarak kalır (raporda B alternatif olarak anılabilir). B, teknik uğraşla anlam
işinden zaman çalar; C bu kapsam için gereksiz karmaşık.

## 7. Sistem tasarımı

### 7.1 Zincir

```mermaid
flowchart LR
  A["Beyit metni"] --> B["Gemini: şerh"]
  B --> C{"Hoca onayı"}
  C -- düzeltme --> B
  C -- onay --> D["Gemini: sahne planı"]
  D --> E{"Hoca onayı"}
  E -- düzeltme --> D
  E -- onay --> F["Anahtar kareler"]
  F --> G{"Görsel onay"}
  G -- yeniden --> F
  G -- onay --> H["Veo (Flow): kare → video"]
  H --> I["Kurgu + altyazı (ffmpeg)"]
  I --> J["Gazel videosu"]
```

### 7.2 Adımlar

1. **Girdi.** Gazel, beyitlere bölünmüş Latin harfli transkripsiyonla girilir;
   şair, dönem, kaynak edisyon bilgisiyle.
2. **Şerh (Gemini).** Her beyit için yapılandırılmış çıktı:
   kelime/terkip anlamları, mecaz ve semboller (ve hangi anlamda kullanıldıkları),
   düz anlam, kastedilen anlam (tasavvufi/aşk/felsefi katman), günümüz Türkçesiyle
   kısa açıklama. Gazelin bütün teması da çıkarılır (beyitler bağımsız olsa da
   üslup tutarlılığı için).
3. **Hoca denetimi (şerh).** Şerhler hocaya okunaklı biçimde sunulur; hoca
   onaylar ya da düzeltir. Onaylanmamış beyit sonraki adıma geçemez.
4. **Sahne planı (Gemini).** Onaylı şerhten her beyit için 2–4 çekim. Her çekimde:
   ne görünür, kamera açısı/hareketi, hangi mecazı nasıl görselleştirdiği (birebir
   mi, sembolik mi ve neden), süre, altyazı metni, kare ve video prompt'ları.
   Her gazel için bir **stil kartı** (dönem, mekân, kostüm, ışık, renk paleti) ve
   **karakter kartları** (tekrar eden figürlerin tarifi + referans görseli) üretilir;
   tüm prompt'lar bunlara dayanır.
5. **Hoca denetimi (sahne planı).** Hata en ucuz burada yakalanır.
6. **Anahtar kareler.** Her çekim için başlangıç karesi (gerekirse bitiş karesi)
   üretilir, stil/karakter referanslarıyla. Öğrenci ve gerekirse hoca kareleri
   onaylar/yeniden ürettirir.
7. **Video (Veo, Flow).** Onaylı kare + video prompt'u Flow'a yüklenir
   (kareden videoya), klip indirilir ve adlandırma kuralına göre klasöre konur.
   Kısa bir el kılavuzu (adım adım) hazırlanır.
8. **Kurgu.** Python + ffmpeg: klipleri sahne planı sırasına göre birleştirir,
   geçişler ekler, altyazıyı hem ayrı `.srt` hem videoya gömülü olarak üretir.
   Çıktı: beyit başına video + gazelin tamamı.

### 7.3 Kayıt ve veri

Her gazel kendi klasöründe; her adımın girdisi, çıktısı, kullanılan model ve
prompt sürümü, hoca düzeltmeleri dosyada saklanır. Bundan rapor için şunlar
çıkarılabilir: Gemini şerhinin hoca tarafından ne oranda düzeltildiği, düzeltme
türleri, beyit başına deneme/kredi sayısı. Onaylı şerh ve düzeltmeler, sonraki
beyitlerde Gemini'ye örnek olarak verilir.

### 7.4 Değerlendirme (kapsamda, küçük ölçekli)

Küçük bir anlama testi: bir grup sadece metni (ve isterse sözlük) okur, diğer grup
videoyu izler; aynı sorularla anlama ölçülür. Soruları hoca hazırlar. Ayrıca hoca
ve birkaç edebiyat öğrencisi videoları "anlam doğruluğu" ölçeğinde puanlar.
Katılımcı onamı / etik kurul gerekliliği danışmanla netleştirilir. Sistem tarafı
bunun için test materyalini (videolar, metin sayfaları) ve puanlama tablolarını üretir;
katılımcı toplama ve uygulama öğrenci ile danışmandadır.

### 7.5 Altyazı

Ses olmadığından anlamı altyazı taşır. Her beyit için önce **beytin aslı**
(Latin harfli transkripsiyon, iki mısra), ardından **günümüz Türkçesiyle kısa
açıklama** gösterilir. Okuma süresi çekim süresini belirler: sahne planı her
altyazı bloğu için gerekli okuma süresini hesaplar ve çekim sayısı/süresi buna
göre ayarlanır.

### 7.6 Tasvir politikası (uygulayıcının varsayılanı; son söz danışmanda)

- Peygamber, kutsal figür, kutsal mekân içi tasviri yok.
- Mecazlar varsayılan olarak **sembolik** gösterilir (mey → ışık/kadeh içinde ışık,
  meyhane → sohbet meclisi vb.); birebir gösterim ancak şerh düz anlamı
  kastediyorsa ve hoca onaylarsa.
- Sevgili, sâkî, derviş gibi figürler gösterilebilir; yüzler gerçekçi ama mütevazı
  kostüm, dönem uygun. Sevgili gerektiğinde silüet/arkadan/uzak plan ile.
- Sahne planı her çekimde bu politikaya uyumu gerekçelendirir; hoca sahne planı
  onayında politikayı fiilen uygular. Model güvenlik filtresi bir sahneyi engellerse
  sembolik alternatif üretilir.

## 8. Kararlaştırılanlar

- Yaklaşım A (Gemini + Nano Banana/Imagen + Veo/Flow + Python/ffmpeg, Colab).
- Şerh: Gemini yazar, edebiyatçı danışman denetler ve düzeltir (karma model).
- Altyazı var; seslendirme yok.
- Kapsam: birkaç gazel; amaç çalışabilirlik ve anlamın iyi aktarımı.
- Görüntü: gerçekçi, detaylı, profesyonel.
- Altyazı: beytin aslı + günümüz Türkçesiyle kısa açıklama.
- Bütçe: abonelik + küçük API harcaması (yaklaşık 5–10 $). Anahtar kareler API'den
  üretilir; beyit → kare zinciri otomatik kalır. Video Flow'da elle.
- İzleyici testi kapsamda, küçük ölçekli; etik/onam danışmanla.

## 9. Uygulayıcıya bırakılanlar (yapay zekâ asistanının kararları — itiraz edilebilir)

- Kod: Colab notebook(lar)ı + yardımcı Python modülü; veriler Google Drive'da.
- Ara dosya biçimi: gazel başına JSON/YAML dosyaları.
- Hoca denetim arayüzü: Google Sheets (her beyit bir satır, "onay" ve "düzeltme"
  sütunları; Colab okur/yazar). Alternatif: Google Docs.
- Gemini model seçimi, prompt tasarımı, yapılandırılmış çıktı şeması.
- **Ölçüm temeli:** her beyit önce örneksiz (zero-shot) şerh edilir ve ayrı
  kaydedilir; raporda "Gemini'nin ham doğruluğu" bu kayıttan ölçülür. Onaylı
  örneklerle (few-shot) üretilen şerh, sistemin üretim çıktısıdır ve ayrıca
  ölçülür. Böylece hem model hem gelişen sistem raporlanabilir.
- **Hoca denetim ritmi:** beyit beyit değil, gazel bazında toplu tur (bir gazelin
  tüm şerhleri tek turda, sonra tüm sahne planı tek turda). Kareler hocaya sadece
  şüpheli durumlarda gider. Takvim ve gazel sayısı (2–4) hocanın dönüş hızına göre.
- Tasvir politikasının ayrıntısı (§7.6), danışman değiştirebilir.
- Klip süresi, çözünürlük, en-boy oranı (varsayılan 16:9), geçiş türleri,
  altyazı yerleşimi ve yazı tipi.
- Hangi gazellerin seçileceği: danışmanla birlikte.
