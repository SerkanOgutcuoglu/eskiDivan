from pathlib import Path

import pytest

from divan.flow import KlipEksik, eksik_klipler, flow_listesi, klipleri_denetle
from divan.models import Cekim, SahnePlani, StilKarti
from divan.store import GazelDeposu


def _cekim(cid: str, bid: str) -> Cekim:
    return Cekim(
        id=cid,
        beyit_id=bid,
        sure_sn=5.0,
        gorunen="Sahne",
        kamera="Sabit",
        mecaz_gosterimi="Sembolik",
        gosterim="sembolik",
        politika_gerekcesi="Sembolik",
        karakterler=[],
        kare_prompt="Prompt",
        video_prompt=f"Camera movement for {cid}",
    )


def _plan() -> SahnePlani:
    return SahnePlani(
        gazel_id="g1",
        stil=StilKarti(
            donem="16. yy",
            mekan="Avlu",
            kostum="Kaftan",
            isik="Mum",
            renk_paleti="Kehribar",
            kamera_dili="Yavaş",
            yasaklar=[],
        ),
        karakterler=[],
        cekimler=[
            _cekim("b01-c1", "b01"),
            _cekim("b01-c2", "b01"),
            _cekim("b02-c1", "b02"),
        ],
    )


def test_liste_tum_cekimleri_sirayla_icerir(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    plan = _plan()
    yol = flow_listesi(depo, plan)
    assert yol.name == "flow_listesi.md"
    icerik = yol.read_text(encoding="utf-8")
    p1 = icerik.index("b01-c1")
    p2 = icerik.index("b01-c2")
    p3 = icerik.index("b02-c1")
    assert p1 < p2 < p3
    assert "Camera movement for b02-c1" in icerik
    assert "klipler/b01-c1.mp4" in icerik


def test_eksik_ve_bos_klip_raporlanir(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    plan = _plan()
    depo.klip_yolu("b01-c1").write_bytes(b"sahte-video-icerigi")
    depo.klip_yolu("b02-c1").write_bytes(b"")  # 0 bayt
    assert eksik_klipler(depo, plan) == ["b01-c2", "b02-c1"]


def test_buyuk_harf_uzanti_duzeltilir(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    plan = _plan()
    klipler = depo.klip_yolu("b01-c1").parent
    (klipler / "B01-C1.MP4").write_bytes(b"video-1")
    (klipler / "b01-c2.mp4").write_bytes(b"video-2")
    (klipler / "b02-c1.mp4").write_bytes(b"video-3")

    assert eksik_klipler(depo, plan) == []
    adlar = {p.name for p in klipler.iterdir()}
    assert "b01-c1.mp4" in adlar
    assert "B01-C1.MP4" not in adlar


def test_denetim_eksikte_hata_verir(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    plan = _plan()
    with pytest.raises(KlipEksik) as exc:
        klipleri_denetle(depo, plan)
    assert exc.value.eksikler == ["b01-c1", "b01-c2", "b02-c1"]
    assert "b01-c1" in str(exc.value)
