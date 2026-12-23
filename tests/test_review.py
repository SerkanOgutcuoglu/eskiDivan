from pathlib import Path

import pytest

from divan.models import (
    Beyit,
    Cekim,
    Gazel,
    GazelSerhi,
    InceKayit,
    InceTuru,
    KarakterKarti,
    KelimeAnlam,
    Mecaz,
    SahnePlani,
    Serh,
    StilKarti,
)
from divan.review import (
    BASLIK,
    OnayEksik,
    duzeltmeler,
    onayla_sahne,
    onayla_serh,
    sahne_satirlari,
    satirlari_oku,
    serh_satirlari,
)
from divan.store import GazelDeposu


def _depo_hazirla(tmp_path: Path) -> tuple[GazelDeposu, Gazel, GazelSerhi]:
    d = tmp_path / "g1"
    d.mkdir()
    (d / "gazel.yaml").write_text(
        """id: g1
sair: Fuzûlî
baslik: Su
donem: 16. yy
kaynak: X
beyitler:
  - id: b01
    misra1: "Mısra 1"
    misra2: "Mısra 2"
  - id: b02
    misra1: "Mısra 3"
    misra2: "Mısra 4"
""",
        encoding="utf-8",
    )
    depo = GazelDeposu(tmp_path, "g1")
    gazel = depo.gazel()
    serhi = GazelSerhi(
        gazel_id="g1",
        tema="Aşk",
        serhler=[
            Serh(
                beyit_id=bid,
                kelimeler=[KelimeAnlam(kelime="od", anlam="ateş")],
                mecazlar=[Mecaz(ifade="od", tur="istiare", kastedilen="aşk ateşi")],
                duz_anlam="Düz",
                kastedilen_anlam="Kastedilen",
                katman="asik",
                aciklama="Açıklama",
            )
            for bid in ("b01", "b02")
        ],
    )
    depo.yaz("serh.json", serhi)
    return depo, gazel, serhi


def _ornek_plan() -> SahnePlani:
    return SahnePlani(
        gazel_id="g1",
        stil=StilKarti(
            donem="16. yy",
            mekan="Avlu",
            kostum="Kaftan",
            isik="Mum",
            renk_paleti="Kehribar",
            kamera_dili="Yavaş",
            yasaklar=["Kutsal figür yok"],
        ),
        karakterler=[KarakterKarti(id="asik", ad="Âşık", tarif="Genç şair")],
        cekimler=[
            Cekim(
                id="b01-c1",
                beyit_id="b01",
                sure_sn=4.0,
                gorunen="Mum ışığı",
                kamera="Sabit",
                mecaz_gosterimi="Ateş sembolü",
                gosterim="sembolik",
                politika_gerekcesi="Sembolik gösterim",
                karakterler=["asik"],
                kare_prompt="Candlelight",
                video_prompt="Slow zoom",
            )
        ],
    )


def test_satir_basligi_ve_beyit_sayisi(tmp_path: Path):
    _, gazel, serhi = _depo_hazirla(tmp_path)
    satirlar = serh_satirlari(gazel, serhi)
    assert satirlar[0] == BASLIK
    assert len(satirlar) == 3
    assert satirlar[1][0] == "b01"
    assert "Mısra 1" in satirlar[1][1]
    assert "Kastedilen" in satirlar[1][2]
    assert satirlar[1][3] == "" and satirlar[1][4] == ""

    plan_satirlari = sahne_satirlari(_ornek_plan())
    assert plan_satirlari[0] == BASLIK
    assert plan_satirlari[1][0] == "stil"
    assert plan_satirlari[2][0] == "b01-c1"


def test_onay_varyantlari():
    satirlar = [
        BASLIK,
        ["b01", "m", "o", "EVET", ""],
        ["b02", "m", "o", "e", ""],
        ["b03", "m", "o", "✓", ""],
        ["b04", "m", "o", "ONAY", ""],
        ["b05", "m", "o", "Evet ", ""],
        ["b06", "m", "o", "HAYIR", "yanlış"],
        ["b07", "m", "o", "hayır", ""],
        ["b08", "m", "o", "red", ""],
        ["b09", "m", "o"],  # gspread kısa satır
        ["b10", "m", "o", "x", ""],
    ]
    kayitlar = satirlari_oku(satirlar)
    harita = {k.oge_id: k for k in kayitlar}
    for bid in ("b01", "b02", "b03", "b04", "b05", "b10"):
        assert harita[bid].onay is True
    for bid in ("b06", "b07", "b08"):
        assert harita[bid].onay is False
    assert harita["b09"].onay is None
    assert harita["b06"].duzeltme == "yanlış"
    assert set(duzeltmeler(kayitlar).keys()) == {"b06", "b07", "b08"}


def test_duzeltmeli_beyit_onaylanmis_sayilmaz(tmp_path: Path):
    depo, _, _ = _depo_hazirla(tmp_path)
    kayitlar = [
        InceKayit(oge_id="b01", onay=True, duzeltme=""),
        InceKayit(oge_id="b02", onay=True, duzeltme="şu mecazı düzelt"),
    ]
    with pytest.raises(OnayEksik) as exc:
        onayla_serh(depo, kayitlar)
    assert exc.value.ogeler == ["b02"]
    assert "b02" in str(exc.value)
    assert depo.oku("serh_onayli.json", GazelSerhi) is None


def test_hepsi_onayliysa_serh_onayli_yazilir(tmp_path: Path):
    depo, _, _ = _depo_hazirla(tmp_path)
    kayitlar = [
        InceKayit(oge_id="b01", onay=True),
        InceKayit(oge_id="b02", onay=True),
    ]
    sonuc = onayla_serh(depo, kayitlar)
    assert sonuc.gazel_id == "g1"
    assert depo.oku("serh_onayli.json", GazelSerhi) == sonuc


def test_inceleme_gecmisi_turlari_korur(tmp_path: Path):
    depo, _, _ = _depo_hazirla(tmp_path)
    tur1 = [
        InceKayit(oge_id="b01", onay=True),
        InceKayit(oge_id="b02", onay=False, duzeltme="eksik"),
    ]
    with pytest.raises(OnayEksik):
        onayla_serh(depo, tur1)

    tur2 = [
        InceKayit(oge_id="b01", onay=True),
        InceKayit(oge_id="b02", onay=True),
    ]
    onayla_serh(depo, tur2)

    gecmis = depo.oku_liste("inceleme_serh.json", InceTuru)
    assert gecmis is not None
    assert [t.tur for t in gecmis] == [1, 2]
    assert gecmis[0].kayitlar[1].duzeltme == "eksik"
    assert gecmis[1].kayitlar[1].onay is True


def test_sahne_onayinda_stil_satiri_zorunlu(tmp_path: Path):
    depo, _, _ = _depo_hazirla(tmp_path)
    plan = _ornek_plan()
    depo.yaz("sahne.json", plan)

    with pytest.raises(OnayEksik) as exc:
        onayla_sahne(depo, [InceKayit(oge_id="b01-c1", onay=True)])
    assert "stil" in exc.value.ogeler

    sonuc = onayla_sahne(
        depo,
        [
            InceKayit(oge_id="stil", onay=True),
            InceKayit(oge_id="b01-c1", onay=True),
        ],
    )
    assert sonuc == plan
    assert depo.oku("sahne_onayli.json", SahnePlani) == plan
