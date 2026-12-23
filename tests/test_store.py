import json
from pathlib import Path

import pytest

from divan.models import GazelSerhi, InceKayit, InceTuru, KelimeAnlam, Mecaz, Serh
from divan.store import KORUNAN, GazelDeposu, ZatenVar, tum_gazeller


def _ornek_serhi() -> GazelSerhi:
    return GazelSerhi(
        gazel_id="baki-1",
        tema="Aşk ve çâresizlik",
        serhler=[
            Serh(
                beyit_id="b01",
                kelimeler=[KelimeAnlam(kelime="eşk", anlam="gözyaşı")],
                mecazlar=[Mecaz(ifade="od", tur="istiare", kastedilen="aşk ateşi")],
                duz_anlam="Gönül ateşine su saçma.",
                kastedilen_anlam="Aşk ateşi gözyaşıyla sönmez, aksine büyür.",
                katman="asik",
                aciklama="Âşığın gönlündeki ateş gözyaşıyla sönmez.",
            )
        ],
    )


def test_gazel_yaml_utf8_okunur(tmp_path: Path):
    dizin = tmp_path / "baki-1"
    dizin.mkdir()
    (dizin / "gazel.yaml").write_text(
        """id: baki-1
sair: Bâkî
baslik: Gazel
donem: 16. yy
kaynak: Küçük edisyonu
beyitler:
  - id: b01
    misra1: "Fermân-ı aşka cân iledür inkiyâdumuz"
    misra2: "Hükm-i kazâya zerre kadar yok inâdumuz"
""",
        encoding="utf-8",
    )
    depo = GazelDeposu(tmp_path, "baki-1")
    g = depo.gazel()
    assert g.sair == "Bâkî"
    assert g.beyitler[0].misra1.startswith("Fermân-ı")


def test_json_turkce_karakterleri_kacislamaz(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "baki-1")
    depo.yaz("serh.json", _ornek_serhi())
    ham = (depo.dizin / "serh.json").read_text(encoding="utf-8")
    assert "çâresizlik" in ham
    assert "Âşığın" in ham
    assert "\\u" not in ham


def test_korunan_dosya_ustune_yazilmaz(tmp_path: Path):
    assert "serh_onayli.json" in KORUNAN
    depo = GazelDeposu(tmp_path, "baki-1")
    s = _ornek_serhi()
    depo.yaz("serh_onayli.json", s)
    with pytest.raises(ZatenVar):
        depo.yaz("serh_onayli.json", s)


def test_korunan_dosya_bilerek_ustune_yazilir(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "baki-1")
    s1 = _ornek_serhi()
    s2 = _ornek_serhi().model_copy(update={"tema": "Güncel tema"})
    depo.yaz("serh_onayli.json", s1)
    depo.yaz("serh_onayli.json", s2, ustune_yaz=True)
    okunan = depo.oku("serh_onayli.json", GazelSerhi)
    assert okunan is not None and okunan.tema == "Güncel tema"


def test_liste_yaz_ve_oku(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "baki-1")
    turlar = [InceTuru(tur=1, kayitlar=[InceKayit(oge_id="b01", onay=True)])]
    depo.yaz("inceleme_serh.json", turlar)
    okunan = depo.oku_liste("inceleme_serh.json", InceTuru)
    assert okunan == turlar


def test_log_satir_ekler(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "baki-1")
    depo.logla("serh", model="gemini-2.5-pro", mod="zero-shot")
    depo.logla("sahne", model="gemini-2.5-pro")
    satirlar = (depo.dizin / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(satirlar) == 2
    ilk = json.loads(satirlar[0])
    assert ilk["adim"] == "serh"
    assert "zaman" in ilk
    assert json.loads(satirlar[1])["adim"] == "sahne"


def test_oku_yoksa_none(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "baki-1")
    assert depo.oku("serh.json", GazelSerhi) is None
    assert depo.oku_liste("inceleme_serh.json", InceTuru) is None


def test_yol_yardimcilari_ve_tum_gazeller(tmp_path: Path):
    for gid in ("z-gazel", "a-gazel"):
        (tmp_path / gid).mkdir()
        (tmp_path / gid / "gazel.yaml").write_text("id: x\n", encoding="utf-8")
    (tmp_path / "bos-klasor").mkdir()
    assert tum_gazeller(tmp_path) == ["a-gazel", "z-gazel"]

    depo = GazelDeposu(tmp_path, "a-gazel")
    assert depo.kare_yolu("b01-c1").parent.is_dir()
    assert depo.klip_yolu("b01-c1").name == "b01-c1.mp4"
    assert depo.karakter_yolu("asik").name == "asik.png"
    assert depo.cikti_dizini().is_dir()
