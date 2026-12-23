from pathlib import Path

import pytest

from divan.llm import UretimHatasi
from divan.models import Beyit, Gazel, GazelSerhi, KelimeAnlam, Mecaz, Serh
from divan.serh import PROMPT_SURUMU, ornek_havuzu, serh_adimi, serh_uret
from divan.store import GazelDeposu
from tests.fakes import FakeLLM


def _gazel(gid: str = "fuzuli-1") -> Gazel:
    return Gazel(
        id=gid,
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


def _serh_oge(bid: str, aciklama: str = "Kısa açıklama.") -> Serh:
    return Serh(
        beyit_id=bid,
        kelimeler=[KelimeAnlam(kelime="su", anlam="su")],
        mecazlar=[Mecaz(ifade="od", tur="istiare", kastedilen="aşk ateşi")],
        duz_anlam=f"{bid} düz anlam",
        kastedilen_anlam=f"{bid} kastedilen anlam",
        katman="tasavvufi",
        aciklama=aciklama,
    )


def _serh_json(gid: str, bidler: list[str], tema: str = "İlahi aşk") -> str:
    return GazelSerhi(
        gazel_id=gid,
        tema=tema,
        serhler=[_serh_oge(b) for b in bidler],
    ).model_dump_json()


def test_zero_shot_mod_ve_surum_yazilir():
    g = _gazel()
    llm = FakeLLM(yanitlar=[_serh_json(g.id, ["b01", "b02"])])
    sonuc = serh_uret(g, llm)
    assert sonuc.mod == "zero-shot"
    assert sonuc.prompt_surumu == PROMPT_SURUMU
    assert sonuc.model == "fake-metin"
    assert [s.beyit_id for s in sonuc.serhler] == ["b01", "b02"]


def test_ornek_varsa_few_shot_ve_prompta_girer():
    g = _gazel()
    ornek_beyit = Beyit(
        id="b01",
        misra1="Fermân-ı aşka cân iledür inkiyâdumuz",
        misra2="Hükm-i kazâya zerre kadar yok inâdumuz",
    )
    ornek_serh = _serh_oge("b01", "Aşkın buyruğuna canla boyun eğeriz.")
    llm = FakeLLM(yanitlar=[_serh_json(g.id, ["b01", "b02"])])

    sonuc = serh_uret(g, llm, ornekler=[(ornek_beyit, ornek_serh)])
    assert sonuc.mod == "few-shot"
    assert "Fermân-ı aşka cân iledür inkiyâdumuz" in llm.cagrilar[0][1]


def test_eksik_beyit_bir_kez_tekrar_sonra_hata():
    g = _gazel()
    llm = FakeLLM(
        yanitlar=[
            _serh_json(g.id, ["b01"]),
            _serh_json(g.id, ["b01"]),
        ]
    )
    with pytest.raises(UretimHatasi) as exc:
        serh_uret(g, llm)
    assert "b02" in str(exc.value)
    assert len(llm.cagrilar) == 2


def test_duzeltme_sadece_ilgili_beyti_yeniler():
    g = _gazel()
    mevcut = GazelSerhi(
        gazel_id=g.id,
        tema="İlahi aşk",
        serhler=[
            _serh_oge("b01", "İlk beyit onaylı."),
            _serh_oge("b02", "Eski açıklama."),
        ],
    )
    yeni_b02 = GazelSerhi(
        gazel_id=g.id,
        tema="İlahi aşk",
        serhler=[_serh_oge("b02", "Gökyüzü gözyaşından mavi görünür.")],
    ).model_dump_json()
    llm = FakeLLM(yanitlar=[yeni_b02])

    sonuc = serh_uret(
        g,
        llm,
        duzeltmeler={"b02": "günbed-i devvâr gökyüzü anlamında vurgulanmalı"},
        mevcut=mevcut,
    )
    assert sonuc.serhler[0] == mevcut.serhler[0]
    assert sonuc.serhler[1].aciklama == "Gökyüzü gözyaşından mavi görünür."
    prompt = llm.cagrilar[0][1]
    assert "günbed-i devvâr gökyüzü anlamında vurgulanmalı" in prompt
    assert "Saçma ey göz eşkden gönlümdeki odlara su" not in prompt


def test_serh_adimi_zeroshot_dosyasini_bir_kez_yazar(tmp_path: Path):
    g = _gazel("g1")
    dizin = tmp_path / "g1"
    dizin.mkdir()
    (dizin / "gazel.yaml").write_text(
        """id: g1
sair: Fuzûlî
baslik: Su
donem: 16. yy
kaynak: X
beyitler:
  - id: b01
    misra1: "Saçma ey göz eşkden gönlümdeki odlara su"
    misra2: "Kim bu denlü dutuşan odlara kılmaz çâre su"
  - id: b02
    misra1: "Âb-gûndur günbed-i devvâr rengi bilmezem"
    misra2: "Yâ muhît olmış gözümden günbed-i devvâra su"
""",
        encoding="utf-8",
    )
    depo = GazelDeposu(tmp_path, "g1")
    llm1 = FakeLLM(yanitlar=[_serh_json("g1", ["b01", "b02"], tema="İlk tema")])
    ilk = serh_adimi(depo, llm1)
    assert ilk.tema == "İlk tema"

    llm2 = FakeLLM(yanitlar=[_serh_json("g1", ["b01", "b02"], tema="İkinci tema")])
    ikinci = serh_adimi(depo, llm2)
    zeroshot = depo.oku("serh_zeroshot.json", GazelSerhi)
    assert zeroshot is not None and zeroshot.tema == "İlk tema"
    assert ikinci.tema == "İlk tema"
    assert len(llm2.cagrilar) == 0


def test_ornek_havuzu_kendi_gazelini_haric_tutar(tmp_path: Path):
    for gid, misra in [("g1", "Birinci gazel mısraı"), ("g2", "İkinci gazel mısraı")]:
        d = tmp_path / gid
        d.mkdir()
        (d / "gazel.yaml").write_text(
            f"""id: {gid}
sair: Şair
baslik: Başlık
donem: 16. yy
kaynak: X
beyitler:
  - id: b01
    misra1: "{misra}"
    misra2: "İkinci mısra"
""",
            encoding="utf-8",
        )
        depo = GazelDeposu(tmp_path, gid)
        depo.yaz(
            "serh_onayli.json",
            GazelSerhi(gazel_id=gid, tema="T", serhler=[_serh_oge("b01")]),
        )

    havuz = ornek_havuzu(tmp_path, haric="g1")
    assert len(havuz) == 1
    assert havuz[0][0].misra1 == "İkinci gazel mısraı"


def test_serh_adimi_mevcut_ve_onayli_serhi_korur(tmp_path: Path):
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
    depo.yaz("serh_zeroshot.json", GazelSerhi.model_validate_json(_serh_json("g1", ["b01", "b02"], tema="Ham")))
    duzeltilmis = GazelSerhi.model_validate_json(_serh_json("g1", ["b01", "b02"], tema="Revize"))
    depo.yaz("serh.json", duzeltilmis)

    llm = FakeLLM(yanitlar=[_serh_json("g1", ["b01", "b02"], tema="Yeni")])
    sonuc = serh_adimi(depo, llm)
    assert sonuc.tema == "Revize"
    assert len(llm.cagrilar) == 0

    # Onaylı şerh varsa yeniden=True bile olsa onaylıyı korur
    onayli = GazelSerhi.model_validate_json(_serh_json("g1", ["b01", "b02"], tema="Onaylı"))
    depo.yaz("serh_onayli.json", onayli)
    assert serh_adimi(depo, llm, yeniden=True).tema == "Onaylı"
    assert depo.oku("serh_onayli.json", GazelSerhi).tema == "Onaylı"

