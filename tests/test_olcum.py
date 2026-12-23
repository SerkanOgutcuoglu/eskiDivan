import csv
from pathlib import Path

from divan.models import GazelSerhi, InceKayit, InceTuru, KelimeAnlam, Mecaz, Serh
from divan.olcum import (
    degerlendirme_materyali,
    genel_ozet,
    inceleme_ozeti,
    ozet_csv,
    taban_puanlama_tablosu,
)
from divan.store import GazelDeposu


def _gazel_olustur(kok: Path, gid: str, beyit_sayisi: int = 4) -> GazelDeposu:
    d = kok / gid
    d.mkdir(parents=True, exist_ok=True)
    beyit_satirlari = []
    for i in range(1, beyit_sayisi + 1):
        bid = f"b{i:02d}"
        beyit_satirlari.append(
            f'  - id: {bid}\n    misra1: "Birinci mısra {bid}"\n    misra2: "İkinci mısra {bid}"'
        )
    (d / "gazel.yaml").write_text(
        f"id: {gid}\nsair: Fuzûlî\nbaslik: Deneme\ndonem: 16. yy\nkaynak: X\nbeyitler:\n"
        + "\n".join(beyit_satirlari)
        + "\n",
        encoding="utf-8",
    )
    return GazelDeposu(kok, gid)


def _serh(gid: str, adet: int, etiket: str) -> GazelSerhi:
    return GazelSerhi(
        gazel_id=gid,
        tema=f"{etiket} tema",
        serhler=[
            Serh(
                beyit_id=f"b{i:02d}",
                kelimeler=[KelimeAnlam(kelime=f"eşk{i}", anlam="gözyaşı")],
                mecazlar=[Mecaz(ifade="od", tur="istiare", kastedilen="aşk ateşi")],
                duz_anlam=f"{etiket} düz {i}",
                kastedilen_anlam=f"{etiket} GİZLİ_KASTEDİLEN_{i}",
                katman="tasavvufi",
                aciklama=f"{etiket} GİZLİ_AÇIKLAMA_{i}",
            )
            for i in range(1, adet + 1)
        ],
    )


def test_duzeltme_orani(tmp_path: Path):
    depo = _gazel_olustur(tmp_path, "g1", beyit_sayisi=4)
    tur1 = InceTuru(
        tur=1,
        kayitlar=[
            InceKayit(oge_id="b01", onay=True),
            InceKayit(oge_id="b02", onay=False, duzeltme="mecaz yanlış"),
            InceKayit(oge_id="b03", onay=True),
            InceKayit(oge_id="b04", onay=True),
        ],
    )
    tur2 = InceTuru(
        tur=2,
        kayitlar=[InceKayit(oge_id=f"b{i:02d}", onay=True) for i in range(1, 5)],
    )
    depo.yaz("inceleme_serh.json", [tur1, tur2])
    depo.yaz(
        "inceleme_sahne.json",
        [
            InceTuru(
                tur=1,
                kayitlar=[
                    InceKayit(oge_id="stil", onay=True),
                    InceKayit(oge_id="b01-c1", onay=False, duzeltme="karanlık"),
                    InceKayit(oge_id="b01-c2", onay=True),
                ],
            )
        ],
    )
    depo.logla("kare", cekim_id="b01-c1", model="m", yeniden=False)
    depo.logla("kare", cekim_id="b01-c1", model="m", yeniden=True)

    ozet = inceleme_ozeti(depo)
    assert ozet["gazel_id"] == "g1"
    assert ozet["beyit_sayisi"] == 4
    assert ozet["serh_tur_sayisi"] == 2
    assert ozet["ilk_turda_onaylanan_beyit"] == 3
    assert ozet["duzeltilen_beyit"] == 1
    assert ozet["duzeltme_orani"] == 0.25
    assert ozet["sahne_tur_sayisi"] == 1
    assert ozet["duzeltilen_cekim"] == 1
    assert ozet["kare_uretim_sayisi"] == 2
    assert ozet["kare_yeniden_uretim"] == 1
    assert len(genel_ozet(tmp_path)) == 1


def test_taban_tablosu_ham_ve_onayliyi_yan_yana_koyar(tmp_path: Path):
    depo = _gazel_olustur(tmp_path, "g1", beyit_sayisi=2)
    depo.yaz("serh_zeroshot.json", _serh("g1", 2, "HAM"))
    depo.yaz("serh_onayli.json", _serh("g1", 2, "ONAYLI"))

    tablo = taban_puanlama_tablosu(tmp_path)
    assert tablo[0] == [
        "gazel_id",
        "beyit_id",
        "beyit",
        "ham_serh",
        "onayli_serh",
        "puan_1_5",
        "not",
    ]
    assert len(tablo) == 3
    assert tablo[1][0] == "g1" and tablo[1][1] == "b01"
    assert "HAM" in tablo[1][3]
    assert "ONAYLI" in tablo[1][4]


def test_metin_sayfasi_serh_icermez(tmp_path: Path):
    depo = _gazel_olustur(tmp_path, "g1", beyit_sayisi=2)
    depo.yaz("serh_onayli.json", _serh("g1", 2, "ONAYLI"))

    dosyalar = degerlendirme_materyali(depo, tmp_path / "paket")
    html_yol = next(p for p in dosyalar if p.name == "metin_sayfasi.html")
    icerik = html_yol.read_text(encoding="utf-8")
    assert "Birinci mısra b01" in icerik
    assert "eşk1" in icerik
    assert "GİZLİ_KASTEDİLEN" not in icerik
    assert "GİZLİ_AÇIKLAMA" not in icerik


def test_csv_basliklari(tmp_path: Path):
    depo = _gazel_olustur(tmp_path, "g1", beyit_sayisi=2)
    depo.yaz("serh_onayli.json", _serh("g1", 2, "ONAYLI"))

    ozet_yol = ozet_csv(tmp_path, tmp_path / "ozet.csv")
    with ozet_yol.open(encoding="utf-8", newline="") as f:
        satirlar = list(csv.reader(f))
    assert satirlar[0][0] == "gazel_id"
    assert "duzeltme_orani" in satirlar[0]
    assert len(satirlar) == 2

    dosyalar = degerlendirme_materyali(depo, tmp_path / "paket")
    puanlama_yol = next(p for p in dosyalar if p.name == "puanlama.csv")
    anlam_yol = next(p for p in dosyalar if p.name == "anlam_dogrulugu.csv")

    with puanlama_yol.open(encoding="utf-8", newline="") as f:
        assert next(csv.reader(f)) == [
            "katilimci_id",
            "grup",
            "soru_no",
            "cevap",
            "puan",
        ]
    with anlam_yol.open(encoding="utf-8", newline="") as f:
        anlam_satirlar = list(csv.reader(f))
    assert anlam_satirlar[0] == [
        "degerlendirici",
        "gazel_id",
        "beyit_id",
        "puan_1_5",
        "not",
    ]
    assert len(anlam_satirlar) == 3
