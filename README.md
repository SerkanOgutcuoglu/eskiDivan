# Eski Divan Şiiri Video Zinciri

Eski divan şiirlerini (gazel) beyit beyit şerh eden, edebiyat danışmanının
onayından geçiren, sahne planı ve anahtar kareler üreten, Google Flow (Veo)
kliplerini altyazılı videoya dönüştüren TÜBİTAK proje altyapısı.

## Kurulum (Google Colab + Drive)

1. **Google Drive klasörü:** Drive'ında `eskiDivan/veri/gazeller/` klasörünü
   oluştur (ya da `00_kurulum.ipynb` çalıştığında otomatik oluşur).
2. **Gemini API anahtarı:** [Google AI Studio](https://aistudio.google.com/)'dan
   bir API anahtarı al. Google Colab'da sol menüdeki **Secrets** (anahtar simgesi)
   kısmına `GEMINI_API_KEY` adıyla ekle ve notebook erişimini aç. Anahtarı asla
   kod içine yazma.
3. **Google Sheets inceleme dosyası:** Drive'ında boş bir Google E-Tablolar
   dosyası aç, danışman hocanla **Düzenleyici** yetkisiyle paylaş ve bağlantısını
   notebook'lardaki `SHEET_URL` değişkenine yapıştır.
4. **Notebook'ları aç:** `notebooks/` klasöründeki dosyaları Google Colab'da
   (`Dosya → Not defterini aç → GitHub → SerkanOgutcuoglu/eskiDivan`) aç.

## Yeni gazel ekleme

Drive'da `eskiDivan/veri/gazeller/<gazel_id>/gazel.yaml` dosyası oluştur
(`<gazel_id>` yalnızca küçük ASCII harf, rakam ve tire içermelidir):

```yaml
id: baki-gazel-1
sair: Bâkî
baslik: Fermân-ı Aşk
donem: 16. yüzyıl Osmanlı
kaynak: Sabahattin Küçük, Bâkî Dîvânı
beyitler:
  - id: b01
    misra1: "Fermân-ı aşka cân iledür inkiyâdumuz"
    misra2: "Hükm-i kazâya zerre kadar yok inâdumuz"
```

## Çalıştırma sırası

1. `notebooks/00_kurulum.ipynb` — Drive, `divan` paketi, `ffmpeg`, font ve API duman testi.
2. `notebooks/01_serh.ipynb` — Şerh üretimi, tabloya yazma, hoca onayı ve düzeltme turu.
3. `notebooks/02_sahne.ipynb` — Sahne planı, stil/karakter kartları ve hoca onayı.
4. `notebooks/03_kare.ipynb` — Karakter referansları, anahtar kareler ve `flow_listesi.md`.
5. **Elle adım (Flow):** `docs/flow-kilavuzu.md` adımlarıyla Veo kliplerini üretip `klipler/<cekim_id>.mp4` olarak Drive'a koy.
6. `notebooks/04_kurgu.ipynb` — Eksik klip denetimi, `.srt` altyazı ve 1080p gazel + beyit videoları.
7. `notebooks/05_olcum.ipynb` — Düzeltme oranları (`ozet.csv`), taban doğruluk tablosu ve izleyici değerlendirme materyali.

## Danışman hoca için: inceleme tablosu nasıl doldurulur?

1. Paylaşılan Google E-Tablolar dosyasında ilgili sekmeyi açın (`<gazel_id>-serh` veya `<gazel_id>-sahne`).
2. `oge_id`, `metin` ve `oneri` sütunlarına dokunmayın.
3. Uygun bulduğunuz satırların `onay` sütununa `evet` yazın.
4. Hatalı veya eksik bulduğunuz satırların `onay` sütununa `hayır` yazıp `duzeltme` sütununa kısa notunuzu ekleyin (`evet` yazsanız bile `duzeltme` doluysa o satır yeniden üretilir).
5. İşiniz bitince öğrenciye haber verin; sistem yalnızca düzeltilen satırları yenileyip yeni turu açar.

## Yerel geliştirme ve test

```powershell
uv run -p 3.12 pytest -v
```
