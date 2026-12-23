import pytest
from pydantic import ValidationError

from divan.models import (
    AltyaziBlogu,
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


def _ornek_beyit(bid: str = "b01") -> Beyit:
    return Beyit(
        id=bid,
        misra1="Saçma ey göz eşkden gönlümdeki odlara su",
        misra2="Kim bu denlü dutuşan odlara kılmaz çâre su",
    )


def _ornek_cekim(**degisiklik) -> Cekim:
    veri = dict(
        id="b01-c1",
        beyit_id="b01",
        sure_sn=4.0,
        gorunen="Karanlık odada mum ışığı",
        kamera="Yavaş yaklaşma",
        mecaz_gosterimi="Aşk ateşi kor olarak gösterilir",
        gosterim="sembolik",
        politika_gerekcesi="Mecaz sembolik olarak aktarıldı",
        karakterler=[],
        kare_prompt="Dimly lit Ottoman chamber with candlelight",
        video_prompt="Slow dolly in toward flickering candlelight",
    )
    veri.update(degisiklik)
    return Cekim(**veri)


def test_gazel_turkce_karakterleri_korur():
    g = Gazel(
        id="fuzuli-1",
        sair="Fuzûlî",
        baslik="Su Kasidesi",
        donem="16. yy",
        kaynak="Akyüz vd.",
        beyitler=[_ornek_beyit("b01")],
    )
    yuklenen = Gazel.model_validate_json(g.model_dump_json())
    assert yuklenen.sair == "Fuzûlî"
    assert yuklenen.beyitler[0].misra2.endswith("çâre su")


def test_gazel_id_ascii_slug_olmali():
    with pytest.raises(ValidationError):
        Gazel(
            id="Fuzûlî 1",
            sair="Fuzûlî",
            baslik="Su Kasidesi",
            donem="16. yy",
            kaynak="X",
            beyitler=[_ornek_beyit("b01")],
        )


def test_gazel_en_az_bir_beyit_icermeli():
    with pytest.raises(ValidationError):
        Gazel(
            id="bos-1",
            sair="Bâkî",
            baslik="Gazel",
            donem="16. yy",
            kaynak="X",
            beyitler=[],
        )


def test_beyit_idleri_benzersiz_olmali():
    with pytest.raises(ValidationError):
        Gazel(
            id="fuzuli-1",
            sair="Fuzûlî",
            baslik="Su Kasidesi",
            donem="16. yy",
            kaynak="X",
            beyitler=[_ornek_beyit("b01"), _ornek_beyit("b01")],
        )


def test_beyit_id_deseni():
    with pytest.raises(ValidationError):
        _ornek_beyit("beyit1")


def test_cekim_suresi_2_ile_8_arasi():
    with pytest.raises(ValidationError):
        _ornek_cekim(sure_sn=1.5)
    with pytest.raises(ValidationError):
        _ornek_cekim(sure_sn=8.5)
    assert _ornek_cekim(sure_sn=8.0).sure_sn == 8.0
    assert _ornek_cekim(sure_sn=2.0).sure_sn == 2.0


def test_aciklama_220_karakteri_asamaz():
    ortak = dict(
        beyit_id="b01",
        kelimeler=[KelimeAnlam(kelime="eşk", anlam="gözyaşı")],
        mecazlar=[Mecaz(ifade="od", tur="istiare", kastedilen="aşk ateşi")],
        duz_anlam="Gözüm gönlümdeki ateşlere gözyaşı saçma.",
        kastedilen_anlam="Aşk ateşi gözyaşıyla sönmez.",
        katman="asik",
    )
    with pytest.raises(ValidationError):
        Serh(**ortak, aciklama="a" * 221)
    assert len(Serh(**ortak, aciklama="a" * 220).aciklama) == 220


def test_ince_kayit_varsayilan_bakilmadi():
    kayit = InceKayit(oge_id="b01", onay=None)
    assert kayit.onay is None
    assert kayit.duzeltme == ""
    tur = InceTuru(tur=1, kayitlar=[kayit])
    assert tur.tur == 1


def test_sahne_plani_ve_gazel_serhi_varsayilanlari():
    serhi = GazelSerhi(gazel_id="fuzuli-1", tema="Aşk", serhler=[])
    assert serhi.mod == "zero-shot"
    plan = SahnePlani(
        gazel_id="fuzuli-1",
        stil=StilKarti(
            donem="16. yy Osmanlı",
            mekan="Avlu",
            kostum="Kaftan",
            isik="Mum",
            renk_paleti="Kehribar",
            kamera_dili="Yavaş",
            yasaklar=["Kutsal figür yok"],
        ),
        karakterler=[KarakterKarti(id="asik", ad="Âşık", tarif="Genç şair")],
        cekimler=[_ornek_cekim()],
        altyazilar=[AltyaziBlogu(beyit_id="b01", tur="beyit", metin="m1\nm2", sure_sn=4.0)],
    )
    assert plan.model == ""
