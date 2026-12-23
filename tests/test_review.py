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


def test_onayli_serh_tekrar_onaylaninca_gecmis_kirlenmez(tmp_path: Path):
    from divan.store import ZatenVar

    depo, _, _ = _depo_hazirla(tmp_path)
    kayitlar = [InceKayit(oge_id="b01", onay=True), InceKayit(oge_id="b02", onay=True)]
    onayla_serh(depo, kayitlar)
    with pytest.raises(ZatenVar):
        onayla_serh(depo, kayitlar)
    gecmis = depo.oku_liste("inceleme_serh.json", InceTuru)
    assert gecmis is not None and len(gecmis) == 1

    plan = _ornek_plan()
    depo.yaz("sahne.json", plan)
    s_kayit = [InceKayit(oge_id="stil", onay=True), InceKayit(oge_id="b01-c1", onay=True)]
    onayla_sahne(depo, s_kayit)
    with pytest.raises(ZatenVar):
        onayla_sahne(depo, s_kayit)
    s_gecmis = depo.oku_liste("inceleme_sahne.json", InceTuru)
    assert s_gecmis is not None and len(s_gecmis) == 1


def test_satirlari_birlestir_degismeyen_onaylari_korur():
    from divan.review import satirlari_birlestir

    eski = [
        BASLIK,
        ["b01", "m1", "öneri 1", "evet", ""],
        ["b02", "m2", "eski öneri 2", "hayır", "mecazı düzelt"],
    ]
    yeni = [
        BASLIK,
        ["b01", "m1", "öneri 1", "", ""],
        ["b02", "m2", "yeni öneri 2", "", ""],
    ]
    birlesik = satirlari_birlestir(yeni, eski)
    assert birlesik[1][3] == "evet" and birlesik[1][4] == ""
    assert birlesik[2][3] == "" and birlesik[2][4] == ""


def test_tabloya_yaz_hoca_girisini_korur_ve_sadece_worksheet_not_found_yakalar(monkeypatch):
    import types
    import sys
    from divan import sheets

    class SahteWorksheetNotFound(Exception):
        pass

    class SahteWS:
        def __init__(self, degerler):
            self.degerler = list(degerler)
            self.temizlendi = False
            self.yazilan = None

        def get_all_values(self):
            return self.degerler

        def clear(self):
            self.temizlendi = True

        def update(self, range_name, values):
            self.yazilan = values

    ws_dolu = SahteWS([BASLIK, ["b01", "m", "o", "evet", ""]])

    class SahteKitap:
        def __init__(self, mod="dolu"):
            self.mod = mod
            self.eklenen = None

        def worksheet(self, ad):
            if self.mod == "yok":
                raise SahteWorksheetNotFound(ad)
            if self.mod == "ag_hatasi":
                raise ConnectionError("ağ koptu")
            return ws_dolu

        def add_worksheet(self, title, rows, cols):
            self.eklenen = SahteWS([])
            return self.eklenen

    sahte_gspread = types.SimpleNamespace(WorksheetNotFound=SahteWorksheetNotFound)
    monkeypatch.setitem(sys.modules, "gspread", sahte_gspread)

    # 1. Dolu sekmede ustune_yaz=False ise korur
    monkeypatch.setattr(sheets, "_istemci", lambda: types.SimpleNamespace(open_by_url=lambda _: SahteKitap("dolu")))
    with pytest.raises(RuntimeError):
        sheets.tabloya_yaz("http://sheet", "g1-serh", [BASLIK, ["b01", "m", "o", "", ""]])
    assert ws_dolu.temizlendi is False

    # 2. ustune_yaz=True ise yazar
    sheets.tabloya_yaz("http://sheet", "g1-serh", [BASLIK, ["b01", "m", "o", "evet", ""]], ustune_yaz=True)
    assert ws_dolu.temizlendi is True and ws_dolu.yazilan is not None

    # 3. Ağ hatası yutulmaz, add_worksheet çağrılmaz
    monkeypatch.setattr(sheets, "_istemci", lambda: types.SimpleNamespace(open_by_url=lambda _: SahteKitap("ag_hatasi")))
    with pytest.raises(ConnectionError):
        sheets.tabloya_yaz("http://sheet", "g1-serh", [BASLIK])

    # 4. WorksheetNotFound yakalanır ve yeni sekme açılır
    kitap_yok = SahteKitap("yok")
    monkeypatch.setattr(sheets, "_istemci", lambda: types.SimpleNamespace(open_by_url=lambda _: kitap_yok))
    sheets.tabloya_yaz("http://sheet", "g1-serh", [BASLIK])
    assert kitap_yok.eklenen is not None and kitap_yok.eklenen.yazilan == [BASLIK]

