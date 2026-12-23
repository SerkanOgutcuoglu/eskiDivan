from pathlib import Path

import pytest

from divan.llm import UretimHatasi
from divan.models import (
    AltyaziBlogu,
    Beyit,
    Cekim,
    Gazel,
    GazelSerhi,
    KarakterKarti,
    KelimeAnlam,
    Mecaz,
    SahnePlani,
    Serh,
    StilKarti,
)
from divan.review import OnayEksik
from divan.sahne import (
    PROMPT_SURUMU,
    altyazilari_hesapla,
    beyit_min_suresi,
    okuma_suresi,
    plani_dogrula,
    sahne_adimi,
    sahne_plani_uret,
)
from divan.store import GazelDeposu
from tests.fakes import FakeLLM


def _gazel() -> Gazel:
    return Gazel(
        id="fuzuli-1",
        sair="Fuzûlî",
        baslik="Su Kasidesi",
        donem="16. yy",
        kaynak="Akyüz",
        beyitler=[
            Beyit(
                id="b01",
                misra1="Saçma ey göz eşkden gönlümdeki odlara su",
                misra2="Kim bu denlü dutuşan odlara kılmaz çâre su",
            ),
            Beyit(
                id="b02",
                misra1="Âb-gûndur günbed-i devvâr rengi bilmezem",
                misra2="Yâ muhît olmış gözümden günbed-i devvâra su",
            ),
        ],
    )


def _serhi() -> GazelSerhi:
    return GazelSerhi(
        gazel_id="fuzuli-1",
        tema="İlahi aşk ateşi",
        serhler=[
            Serh(
                beyit_id="b01",
                kelimeler=[KelimeAnlam(kelime="od", anlam="ateş")],
                mecazlar=[Mecaz(ifade="od", tur="istiare", kastedilen="aşk ateşi")],
                duz_anlam="Gönlümdeki ateşe gözyaşı saçma.",
                kastedilen_anlam="Aşk ateşi gözyaşıyla sönmez.",
                katman="tasavvufi",
                aciklama="Âşığın gönlündeki aşk ateşi gözyaşıyla sönmez.",
            ),
            Serh(
                beyit_id="b02",
                kelimeler=[KelimeAnlam(kelime="âb-gûn", anlam="su rengi")],
                mecazlar=[Mecaz(ifade="günbed-i devvâr", tur="istiare", kastedilen="gökyüzü")],
                duz_anlam="Gökyüzü mü su rengi, yoksa gözyaşım mı sardı.",
                kastedilen_anlam="Âşığın kederi bütün âlemi kaplar.",
                katman="tasavvufi",
                aciklama="Gökyüzünün rengi mi mavidir yoksa gözyaşım mı her yanı sarmıştır.",
            ),
        ],
    )


def _cekim(cid: str, bid: str, sure: float = 5.0, **ek) -> Cekim:
    veri = dict(
        id=cid,
        beyit_id=bid,
        sure_sn=sure,
        gorunen="Karanlık avluda mum ışığı",
        kamera="Yavaş yaklaşma",
        mecaz_gosterimi="Aşk ateşi sembolik kor olarak",
        gosterim="sembolik",
        politika_gerekcesi="Mecaz sembolik olarak gösterildi",
        karakterler=["asik"],
        kare_prompt="16th century Ottoman courtyard at dusk",
        video_prompt="Slow dolly in, flickering candle",
    )
    veri.update(ek)
    return Cekim(**veri)


def _gecerli_plan(cekimler: list[Cekim] | None = None, **ek) -> SahnePlani:
    veri = dict(
        gazel_id="fuzuli-1",
        stil=StilKarti(
            donem="16. yy Osmanlı",
            mekan="Taş avlu",
            kostum="Mütevazı kaftan",
            isik="Mum ve alacakaranlık",
            renk_paleti="Kehribar ve lacivert",
            kamera_dili="Yavaş sinematik",
            yasaklar=["Kutsal figür yok"],
        ),
        karakterler=[KarakterKarti(id="asik", ad="Âşık", tarif="16. yy genç şair")],
        cekimler=cekimler
        if cekimler is not None
        else [
            _cekim("b01-c1", "b01", 6.0),
            _cekim("b01-c2", "b01", 6.0),
            _cekim("b02-c1", "b02", 6.0),
            _cekim("b02-c2", "b02", 6.0),
        ],
    )
    veri.update(ek)
    return SahnePlani(**veri)


def test_okuma_suresi_alt_sinir():
    assert okuma_suresi("kısa") == 3.0


def test_okuma_suresi_uzun_metin():
    assert okuma_suresi("a" * 70) == 5.0


def test_altyazi_once_beyit_sonra_aciklama():
    g = _gazel()
    s = _serhi()
    bloklar = altyazilari_hesapla(g, s)
    assert [b.tur for b in bloklar] == ["beyit", "aciklama", "beyit", "aciklama"]
    assert bloklar[0].metin == f"{g.beyitler[0].misra1}\n{g.beyitler[0].misra2}"
    assert bloklar[1].metin == s.serhler[0].aciklama
    assert beyit_min_suresi(bloklar, "b01") == round(
        bloklar[0].sure_sn + bloklar[1].sure_sn, 2
    )


def test_tek_cekimli_beyit_sorunlu():
    g = _gazel()
    plan = _gecerli_plan(
        cekimler=[
            _cekim("b01-c1", "b01", 8.0),
            _cekim("b02-c1", "b02", 6.0),
            _cekim("b02-c2", "b02", 6.0),
        ]
    )
    sorunlar = plani_dogrula(plan, g)
    assert any("b01" in s for s in sorunlar)


def test_birebir_gosterim_gerekcesiz_sorunlu():
    g = _gazel()
    plan = _gecerli_plan(
        cekimler=[
            _cekim("b01-c1", "b01", 6.0, gosterim="birebir", politika_gerekcesi="   "),
            _cekim("b01-c2", "b01", 6.0),
            _cekim("b02-c1", "b02", 6.0),
            _cekim("b02-c2", "b02", 6.0),
        ]
    )
    sorunlar = plani_dogrula(plan, g)
    assert any("b01-c1" in s for s in sorunlar)


def test_bilinmeyen_karakter_sorunlu():
    g = _gazel()
    plan = _gecerli_plan(
        cekimler=[
            _cekim("b01-c1", "b01", 6.0, karakterler=["hayalet"]),
            _cekim("b01-c2", "b01", 6.0),
            _cekim("b02-c1", "b02", 6.0),
            _cekim("b02-c2", "b02", 6.0),
        ]
    )
    sorunlar = plani_dogrula(plan, g)
    assert any("hayalet" in s for s in sorunlar)


def test_llm_altyazisi_yok_sayilir_koddan_gelir():
    g = _gazel()
    s = _serhi()
    sahte_plan = _gecerli_plan(
        altyazilar=[
            AltyaziBlogu(beyit_id="b01", tur="beyit", metin="LLM uydurması", sure_sn=99.0)
        ]
    )
    llm = FakeLLM(yanitlar=[sahte_plan.model_dump_json()])
    sonuc = sahne_plani_uret(g, s, llm)
    assert sonuc.altyazilar == altyazilari_hesapla(g, s)
    assert sonuc.prompt_surumu == PROMPT_SURUMU
    assert sonuc.model == "fake-metin"


def test_dogrulama_basarisizsa_bir_kez_tekrar_sonra_hata():
    g = _gazel()
    s = _serhi()
    bozuk = _gecerli_plan(cekimler=[_cekim("b01-c1", "b01", 5.0)]).model_dump_json()
    llm = FakeLLM(yanitlar=[bozuk, bozuk])
    with pytest.raises(UretimHatasi):
        sahne_plani_uret(g, s, llm)
    assert len(llm.cagrilar) == 2


def test_duzeltme_sadece_ilgili_cekimi_yeniler():
    g = _gazel()
    s = _serhi()
    mevcut = _gecerli_plan(altyazilar=altyazilari_hesapla(g, s))
    yeni_c2 = _cekim("b01-c2", "b01", 7.0, gorunen="Yeni gökyüzü sahnesi")
    yanit_plan = _gecerli_plan(cekimler=[yeni_c2])
    llm = FakeLLM(yanitlar=[yanit_plan.model_dump_json()])

    sonuc = sahne_plani_uret(
        g,
        s,
        llm,
        duzeltmeler={"b01-c2": "Daha karanlık olsun"},
        mevcut=mevcut,
    )
    assert sonuc.cekimler[0] == mevcut.cekimler[0]
    assert sonuc.cekimler[1].gorunen == "Yeni gökyüzü sahnesi"
    assert "Daha karanlık olsun" in llm.cagrilar[0][1]


def test_onaysiz_serhle_sahne_adimi_reddedilir(tmp_path: Path):
    d = tmp_path / "fuzuli-1"
    d.mkdir()
    (d / "gazel.yaml").write_text(
        """id: fuzuli-1
sair: Fuzûlî
baslik: Su
donem: 16. yy
kaynak: X
beyitler:
  - id: b01
    misra1: "Mısra 1"
    misra2: "Mısra 2"
""",
        encoding="utf-8",
    )
    depo = GazelDeposu(tmp_path, "fuzuli-1")
    with pytest.raises(OnayEksik):
        sahne_adimi(depo, FakeLLM())


def test_sahne_adimi_mevcut_ve_onayli_plani_korur(tmp_path: Path):
    d = tmp_path / "fuzuli-1"
    d.mkdir()
    (d / "gazel.yaml").write_text(
        """id: fuzuli-1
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
    depo = GazelDeposu(tmp_path, "fuzuli-1")
    depo.yaz("serh_onayli.json", _serhi())
    revize = _gecerli_plan(model="revize-model")
    depo.yaz("sahne.json", revize)

    llm = FakeLLM(yanitlar=[_gecerli_plan().model_dump_json()])
    sonuc = sahne_adimi(depo, llm)
    assert sonuc.model == "revize-model"
    assert len(llm.cagrilar) == 0

    onayli = _gecerli_plan(model="onayli-model")
    depo.yaz("sahne_onayli.json", onayli)
    assert sahne_adimi(depo, llm, yeniden=True).model == "onayli-model"


def test_kismi_duzeltme_eksik_cekim_id_sessizce_yutulmaz():
    g = _gazel()
    s = _serhi()
    mevcut = _gecerli_plan(altyazilar=altyazilari_hesapla(g, s))
    yanlis_id = _gecerli_plan(cekimler=[_cekim("b01-c9", "b01", 6.0)]).model_dump_json()
    llm = FakeLLM(yanitlar=[yanlis_id, yanlis_id])

    with pytest.raises(UretimHatasi) as exc:
        sahne_plani_uret(
            g, s, llm, duzeltmeler={"b01-c2": "Daha karanlık olsun"}, mevcut=mevcut
        )
    assert "b01-c2" in str(exc.value)
    assert len(llm.cagrilar) == 2


def test_sahne_cekimleri_gazel_beyit_sirasina_gore_siralanir():
    g = _gazel()
    s = _serhi()
    karisik = _gecerli_plan(
        cekimler=[
            _cekim("b02-c2", "b02", 6.0),
            _cekim("b01-c2", "b01", 6.0),
            _cekim("b02-c1", "b02", 6.0),
            _cekim("b01-c1", "b01", 6.0),
        ]
    )
    assert any("sıra" in x.lower() or "ardışık" in x.lower() for x in plani_dogrula(karisik, g))

    llm = FakeLLM(yanitlar=[karisik.model_dump_json()])
    sonuc = sahne_plani_uret(g, s, llm)
    assert [c.id for c in sonuc.cekimler] == ["b01-c1", "b01-c2", "b02-c1", "b02-c2"]

