import json
from pathlib import Path

import pytest

from divan.kare import karakter_referanslari, kare_promptu, kareleri_uret, stil_metni
from divan.llm import UretimHatasi
from divan.models import Cekim, KarakterKarti, SahnePlani, StilKarti
from divan.review import OnayEksik
from divan.store import GazelDeposu
from tests.fakes import PNG_1x1, FakeLLM


def _stil() -> StilKarti:
    return StilKarti(
        donem="16. yy Osmanlı",
        mekan="Taş avlu",
        kostum="Mütevazı kaftan",
        isik="Mum ışığı",
        renk_paleti="Kehribar",
        kamera_dili="Yavaş sinematik",
        yasaklar=["Kutsal figür tasviri yok", "Modern nesne yok"],
    )


def _cekim(cid: str, karakterler: list[str] | None = None) -> Cekim:
    return Cekim(
        id=cid,
        beyit_id="b01",
        sure_sn=5.0,
        gorunen="Avluda mum ışığı",
        kamera="Sabit",
        mecaz_gosterimi="Ateş sembolü",
        gosterim="sembolik",
        politika_gerekcesi="Sembolik",
        karakterler=list(karakterler or []),
        kare_prompt=f"Scene for {cid}",
        video_prompt="Slow dolly in",
    )


def _plan(cekimler: list[Cekim], karakterler: list[KarakterKarti] | None = None) -> SahnePlani:
    return SahnePlani(
        gazel_id="g1",
        stil=_stil(),
        karakterler=list(karakterler or []),
        cekimler=cekimler,
    )


def test_onaysiz_planla_kare_uretilmez(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    depo.yaz("sahne.json", _plan([_cekim("b01-c1"), _cekim("b01-c2")]))
    with pytest.raises(OnayEksik):
        kareleri_uret(depo, FakeLLM())


def test_var_olan_kare_atlanir(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    depo.yaz("sahne_onayli.json", _plan([_cekim("b01-c1"), _cekim("b01-c2")]))
    llm1 = FakeLLM()
    yollar = kareleri_uret(depo, llm1)
    assert len(yollar) == 2
    assert len(llm1.gorsel_cagrilar) == 2

    llm2 = FakeLLM()
    kareleri_uret(depo, llm2)
    assert len(llm2.gorsel_cagrilar) == 0


def test_yeniden_listesi_ustune_yazar(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    depo.yaz("sahne_onayli.json", _plan([_cekim("b01-c1"), _cekim("b01-c2")]))
    kareleri_uret(depo, FakeLLM(gorsel=b"eski"))

    llm2 = FakeLLM(gorsel=b"yeni")
    kareleri_uret(depo, llm2, yeniden=["b01-c2"])
    assert depo.kare_yolu("b01-c1").read_bytes() == b"eski"
    assert depo.kare_yolu("b01-c2").read_bytes() == b"yeni"
    assert len(llm2.gorsel_cagrilar) == 1

    loglar = [
        json.loads(s)
        for s in (depo.dizin / "log.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert loglar[-1]["adim"] == "kare"
    assert loglar[-1]["cekim_id"] == "b01-c2"
    assert loglar[-1]["yeniden"] is True


def test_karakter_referansi_kareye_eklenir(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    kar = KarakterKarti(id="asik", ad="Âşık", tarif="Koyu kaftanlı genç şair")
    plan = _plan([_cekim("b01-c1", karakterler=["asik"])], karakterler=[kar])
    depo.yaz("sahne_onayli.json", plan)

    llm_ref = FakeLLM()
    refler = karakter_referanslari(depo, plan, llm_ref)
    assert "asik" in refler and refler["asik"].exists()

    llm_kare = FakeLLM()
    kareleri_uret(depo, llm_kare)
    assert len(llm_kare.gorsel_cagrilar) == 1
    prompt, gelen_refler = llm_kare.gorsel_cagrilar[0]
    assert refler["asik"] in gelen_refler
    assert "Koyu kaftanlı genç şair" in prompt


def test_bir_kare_hatasi_digerlerini_durdurmaz(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    plan = _plan([_cekim("b01-c1"), _cekim("b01-c2"), _cekim("b01-c3")])
    depo.yaz("sahne_onayli.json", plan)

    llm = FakeLLM(
        gorsel_yanitlar=[PNG_1x1, UretimHatasi("[b01-c2] güvenlik filtresi"), PNG_1x1]
    )
    with pytest.raises(UretimHatasi) as exc:
        kareleri_uret(depo, llm)
    assert "b01-c2" in str(exc.value)
    assert depo.kare_yolu("b01-c1").exists()
    assert not depo.kare_yolu("b01-c2").exists()
    assert depo.kare_yolu("b01-c3").exists()


def test_stil_yasaklari_prompta_girer():
    plan = _plan([_cekim("b01-c1")])
    metin = stil_metni(plan.stil)
    assert "photorealistic" in metin.lower()
    assert "16:9" in metin
    assert "avoid:" in metin.lower()
    assert "Kutsal figür tasviri yok" in metin
    assert "Scene for b01-c1" in kare_promptu(plan.cekimler[0], plan)


def test_bir_karakter_hatasi_ilgisiz_kareleri_engellemez(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "g1")
    k1 = KarakterKarti(id="saki", ad="Sâkî", tarif="Meclis sunucusu")
    k2 = KarakterKarti(id="asik", ad="Âşık", tarif="Genç şair")
    plan = _plan(
        cekimler=[
            _cekim("b01-c1", karakterler=["saki"]),
            _cekim("b01-c2", karakterler=["asik"]),
            _cekim("b01-c3", karakterler=[]),
        ],
        karakterler=[k1, k2],
    )
    depo.yaz("sahne_onayli.json", plan)

    # 1. karakter (saki) hata, 2. karakter (asik) başarılı, sonraki kareler başarılı
    llm = FakeLLM(
        gorsel_yanitlar=[
            UretimHatasi("[saki] güvenlik filtresi"),
            PNG_1x1,
            PNG_1x1,
            PNG_1x1,
        ]
    )
    with pytest.raises(UretimHatasi) as exc:
        kareleri_uret(depo, llm)
    assert "saki" in str(exc.value)
    assert "b01-c1" in str(exc.value)
    assert not depo.kare_yolu("b01-c1").exists()
    assert depo.kare_yolu("b01-c2").exists()
    assert depo.kare_yolu("b01-c3").exists()

