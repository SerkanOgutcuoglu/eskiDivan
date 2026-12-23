# Google Flow (Veo) Video Üretim Kılavuzu

Bu adım, onaylı anahtar kareleri Google AI Pro öğrenci aboneliğindeki Veo kredisiyle
hareketli kliplere çevirmek içindir. Ekran etiketleri zamanla değişebileceğinden
adımlar genel kavramlarla yazılmıştır.

## Ön koşullar

- `03_kare.ipynb` tamamlanmış olmalı.
- Gazel klasöründe `kareler/<cekim_id>.png` görselleri ve `flow_listesi.md` hazır olmalı.

## Adım adım üretim

1. **Flow'u aç:** Google AI Pro hesabınla Google Flow'a giriş yap ve gazel için yeni bir proje aç.
2. **Modu seç:** "Kareden videoya" (*Frames to Video* / *Image to Video*) moduna geç.
3. **Biçimi ayarla:** En-boy oranını **16:9** (yatay), süreyi standart klip süresi (**8 sn**) olarak seç. Kurgu adımı her klibi sahne planındaki süreye otomatik kırpar veya uzatır.
4. **Kareyi yükle ve prompt'u yapıştır:**
   - `flow_listesi.md` dosyasını aç.
   - Her satırdaki `kareler/<cekim_id>.png` dosyasını başlangıç karesi olarak yükle.
   - Aynı satırdaki `video_prompt` metnini prompt kutusuna yapıştır ve üretimi başlat.
5. **Kontrol et:** Çıktıda bozulma, anlamla çelişen hareket veya dönem dışı unsur varsa yalnızca o çekimi yeniden üret. Deneme sayısını rapor için not et.
6. **İndir ve adlandır:** Beğendiğin klibi indir ve dosyayı `flow_listesi.md`'deki `kaydedilecek_ad` sütununa birebir uyacak şekilde adlandır (ör. `b01-c1.mp4`).
7. **Drive'a yükle:** Adlandırılmış `.mp4` dosyalarını Google Drive'daki ilgili gazel klasörünün altına koy:
   `MyDrive/eskiDivan/veri/gazeller/<gazel_id>/klipler/`

## Kredi notu

- Kredi sınırlıdır; Flow'a geçmeden önce anahtar karelerin tamamının onaylanmış olduğundan emin ol.
- Tüm klipler `klipler/` klasörüne konduktan sonra `04_kurgu.ipynb` notebook'u eksik veya yanlış adlandırılmış klipleri otomatik denetler.
