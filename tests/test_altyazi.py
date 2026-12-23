from pathlib import Path

from divan.altyazi import srt_uret, srt_yaz, zaman_cizelgesi
from divan.models import AltyaziBlogu, Cekim, SahnePlani, StilKarti
from divan.store import GazelDeposu


def _cekim(cid: str, bid: str, sure: float) -> Cekim:
    return Cekim(
        id=cid,
        beyit_id=bid,
        sure_sn=sure,
        gorunen="Sahne",
        kamera="Sabit",
        mecaz_gosterimi="Sembolik",
        gosterim="sembolik",
        politika_gerekcesi="Sembolik",
        karakterler=[],
        kare_prompt="Prompt",
        video_prompt="Motion",
    )


def _plan(cekimler: list[Cekim], altyazilar: list[AltyaziBlogu]) -> SahnePlani:
    return SahnePlani(
        gazel_id="fuzuli-1",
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
        cekimler=cekimler,
        altyazilar=altyazilar,
    )


def test_cizelge_altyazi_uzunsa_son_cekim_uzar():
    plan = _plan(
        cekimler=[_cekim("b01-c1", "b01", 3.0), _cekim("b01-c2", "b01", 3.0)],
        altyazilar=[
            AltyaziBlogu(beyit_id="b01", tur="beyit", metin="m1\nm2", sure_sn=4.0),
            AltyaziBlogu(beyit_id="b01", tur="aciklama", metin="açıklama", sure_sn=5.0),
        ],
    )
    cizelge = zaman_cizelgesi(plan)
    assert len(cizelge) == 1
    assert cizelge[0].baslangic == 0.0
    assert cizelge[0].bitis == 9.0
    assert cizelge[0].cekimler == [("b01-c1", 3.0), ("b01-c2", 6.0)]


def test_cizelge_beyitler_arasi_gecis():
    plan = _plan(
        cekimler=[
            _cekim("b01-c1", "b01", 4.0),
            _cekim("b01-c2", "b01", 4.0),
            _cekim("b02-c1", "b02", 3.0),
            _cekim("b02-c2", "b02", 3.0),
        ],
        altyazilar=[
            AltyaziBlogu(beyit_id="b01", tur="beyit", metin="a\nb", sure_sn=3.0),
            AltyaziBlogu(beyit_id="b01", tur="aciklama", metin="c", sure_sn=3.0),
            AltyaziBlogu(beyit_id="b02", tur="beyit", metin="d\ne", sure_sn=3.0),
            AltyaziBlogu(beyit_id="b02", tur="aciklama", metin="f", sure_sn=3.0),
        ],
    )
    cizelge = zaman_cizelgesi(plan)
    assert len(cizelge) == 2
    assert cizelge[0].bitis == 8.0
    assert cizelge[1].baslangic == 8.5
    assert cizelge[1].bitis == 14.5


def test_srt_zaman_bicimi_ve_sira():
    plan = _plan(
        cekimler=[_cekim("b01-c1", "b01", 4.0), _cekim("b01-c2", "b01", 4.0)],
        altyazilar=[
            AltyaziBlogu(beyit_id="b01", tur="beyit", metin="Mısra 1\nMısra 2", sure_sn=4.0),
            AltyaziBlogu(beyit_id="b01", tur="aciklama", metin="Açıklama", sure_sn=3.5),
        ],
    )
    srt = srt_uret(plan)
    assert "1\n00:00:00,000 --> 00:00:04,000\nMısra 1\nMısra 2\n" in srt
    assert "2\n00:00:04,000 --> 00:00:07,500\nAçıklama\n" in srt


def test_srt_turkce_karakter_korunur(tmp_path: Path):
    plan = _plan(
        cekimler=[_cekim("b01-c1", "b01", 4.0), _cekim("b01-c2", "b01", 4.0)],
        altyazilar=[
            AltyaziBlogu(
                beyit_id="b01",
                tur="beyit",
                metin="Saçma ey göz eşkden gönlümdeki odlara su\nKim bu denlü dutuşan odlara kılmaz çâre su",
                sure_sn=4.0,
            ),
            AltyaziBlogu(
                beyit_id="b01",
                tur="aciklama",
                metin="İlahî aşk ateşi gözyaşıyla sönmez, çâre olmaz.",
                sure_sn=3.5,
            ),
        ],
    )
    depo = GazelDeposu(tmp_path, "fuzuli-1")
    yol = srt_yaz(depo, plan)
    ham_bayt = yol.read_bytes()
    assert not ham_bayt.startswith(b"\xef\xbb\xbf")
    metin = ham_bayt.decode("utf-8")
    assert "çâre" in metin
    assert "İlahî" in metin
