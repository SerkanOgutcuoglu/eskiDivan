import json
import shutil
import subprocess
from pathlib import Path

import pytest

from divan.flow import flow_listesi
from divan.kare import kareleri_uret
from divan.kurgu import ffmpeg_var, gazel_videosu
from divan.models import (
    Cekim,
    GazelSerhi,
    KarakterKarti,
    KelimeAnlam,
    Mecaz,
    SahnePlani,
    Serh,
    StilKarti,
)
from divan.olcum import degerlendirme_materyali, inceleme_ozeti
from divan.review import (
    onayla_sahne,
    onayla_serh,
    sahne_satirlari,
    satirlari_oku,
    serh_satirlari,
)
from divan.sahne import sahne_adimi
from divan.serh import serh_adimi
from divan.store import GazelDeposu
from tests.fakes import FakeLLM

PROJE_KOKU = Path(__file__).resolve().parent.parent


def _renkli_klip(yol: Path, renk: str) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={renk}:s=640x360:r=25:d=3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(yol),
        ],
        check=True,
        capture_output=True,
    )


@pytest.mark.skipif(not ffmpeg_var(), reason="ffmpeg yok")
def test_ornek_gazel_sahte_llm_ile_videoya_kadar(tmp_path: Path):
    kaynak = PROJE_KOKU / "veri" / "gazeller" / "ornek-gazel"
    hedef_kok = tmp_path / "gazeller"
    shutil.copytree(kaynak, hedef_kok / "ornek-gazel")
    depo = GazelDeposu(hedef_kok, "ornek-gazel")

    sahte_serh = GazelSerhi(
        gazel_id="ornek-gazel",
        tema="İlahi aşk ateşi ve gözyaşı",
        serhler=[
            Serh(
                beyit_id="b01",
                kelimeler=[
                    KelimeAnlam(kelime="eşk", anlam="gözyaşı"),
                    KelimeAnlam(kelime="od", anlam="ateş"),
                ],
                mecazlar=[Mecaz(ifade="od", tur="istiare", kastedilen="aşk ateşi")],
                duz_anlam="Ey göz, gönlümdeki ateşlere gözyaşı saçma.",
                kastedilen_anlam="Aşk ateşi gözyaşıyla sönmez.",
                katman="tasavvufi",
                aciklama="Âşığın gönlündeki aşk ateşi gözyaşıyla sönmez.",
            ),
            Serh(
                beyit_id="b02",
                kelimeler=[
                    KelimeAnlam(kelime="âb-gûn", anlam="su rengi"),
                    KelimeAnlam(kelime="günbed-i devvâr", anlam="dönen kubbe, gökyüzü"),
                ],
                mecazlar=[
                    Mecaz(
                        ifade="günbed-i devvâr",
                        tur="istiare",
                        kastedilen="gökyüzü",
                    )
                ],
                duz_anlam="Gökyüzü mü su rengi yoksa gözyaşım mı kapladı bilmem.",
                kastedilen_anlam="Âşığın gözyaşı bütün âlemi kaplar.",
                katman="tasavvufi",
                aciklama="Gökyüzü mü su rengindedir yoksa gözyaşım mı her yanı sarmıştır.",
            ),
        ],
    )

    sahte_plan = SahnePlani(
        gazel_id="ornek-gazel",
        stil=StilKarti(
            donem="16. yy Osmanlı",
            mekan="Taş avlu",
            kostum="Koyu kaftan",
            isik="Mum ve alacakaranlık",
            renk_paleti="Kehribar ve lacivert",
            kamera_dili="Yavaş sinematik",
            yasaklar=["Kutsal figür yok"],
        ),
        karakterler=[KarakterKarti(id="asik", ad="Âşık", tarif="16. yy genç şair")],
        cekimler=[
            Cekim(
                id="b01-c1",
                beyit_id="b01",
                sure_sn=5.0,
                gorunen="Alacakaranlıkta avlu ve kor",
                kamera="Yavaş yaklaşma",
                mecaz_gosterimi="Aşk ateşi kor olarak",
                gosterim="sembolik",
                politika_gerekcesi="Sembolik gösterim",
                karakterler=["asik"],
                kare_prompt="Ottoman courtyard at dusk with glowing embers",
                video_prompt="Slow dolly in toward glowing embers",
            ),
            Cekim(
                id="b01-c2",
                beyit_id="b01",
                sure_sn=5.0,
                gorunen="Suya düşen damlalar",
                kamera="Yakın plan",
                mecaz_gosterimi="Gözyaşı su damlaları olarak",
                gosterim="sembolik",
                politika_gerekcesi="Sembolik gösterim",
                karakterler=[],
                kare_prompt="Raindrops rippling dark water beside candlelight",
                video_prompt="Gentle ripples spreading across water",
            ),
            Cekim(
                id="b02-c1",
                beyit_id="b02",
                sure_sn=5.0,
                gorunen="Lacivert gece göğü ve kubbe silüeti",
                kamera="Yukarı pan",
                mecaz_gosterimi="Gökyüzü dönen kubbe olarak",
                gosterim="sembolik",
                politika_gerekcesi="Sembolik gösterim",
                karakterler=[],
                kare_prompt="Deep indigo night sky over Ottoman stone dome silhouette",
                video_prompt="Slow tilt upward toward starry dome",
            ),
            Cekim(
                id="b02-c2",
                beyit_id="b02",
                sure_sn=5.0,
                gorunen="Suda yansıyan gökyüzü",
                kamera="Sabit geniş plan",
                mecaz_gosterimi="Su ile göğün birleşmesi",
                gosterim="sembolik",
                politika_gerekcesi="Sembolik gösterim",
                karakterler=["asik"],
                kare_prompt="Starry night sky reflected on still courtyard pool",
                video_prompt="Subtle shimmer on water reflection",
            ),
        ],
    )

    llm = FakeLLM(
        yanitlar=[sahte_serh.model_dump_json(), sahte_plan.model_dump_json()]
    )

    # 1. Şerh + onay
    serhi = serh_adimi(depo, llm)
    satirlar_serh = serh_satirlari(depo.gazel(), serhi)
    for satir in satirlar_serh[1:]:
        satir[3] = "evet"
    onayla_serh(depo, satirlari_oku(satirlar_serh))

    # 2. Sahne planı + onay
    plan = sahne_adimi(depo, llm)
    satirlar_sahne = sahne_satirlari(plan)
    for satir in satirlar_sahne[1:]:
        satir[3] = "evet"
    onayli_plan = onayla_sahne(depo, satirlari_oku(satirlar_sahne))

    # 3. Kareler + Flow listesi
    kareler = kareleri_uret(depo, llm)
    assert len(kareler) == 4
    assert flow_listesi(depo, onayli_plan).exists()

    # 4. Klipler + kurgu
    for cid, renk in [
        ("b01-c1", "red"),
        ("b01-c2", "blue"),
        ("b02-c1", "green"),
        ("b02-c2", "purple"),
    ]:
        _renkli_klip(depo.klip_yolu(cid), renk)

    video = gazel_videosu(depo, beyit_videolari=True)
    assert video == depo.cikti_dizini() / "ornek-gazel.mp4"
    assert video.exists()
    assert (depo.cikti_dizini() / "ornek-gazel.srt").exists()

    # 5. Ölçüm + log
    ozet = inceleme_ozeti(depo)
    assert ozet["duzeltme_orani"] == 0.0
    assert ozet["ilk_turda_onaylanan_beyit"] == 2

    log_adimlari = {
        json.loads(s)["adim"]
        for s in (depo.dizin / "log.jsonl").read_text(encoding="utf-8").splitlines()
        if s.strip()
    }
    assert {"serh", "sahne", "kare", "kurgu"}.issubset(log_adimlari)

    materyal = degerlendirme_materyali(depo, depo.cikti_dizini() / "degerlendirme")
    assert len(materyal) == 3


def test_notebooklar_gecerli_json_ve_yapili():
    beklenen = [
        "00_kurulum.ipynb",
        "01_serh.ipynb",
        "02_sahne.ipynb",
        "03_kare.ipynb",
        "04_kurgu.ipynb",
        "05_olcum.ipynb",
    ]
    for ad in beklenen:
        yol = PROJE_KOKU / "notebooks" / ad
        assert yol.is_file(), f"Eksik notebook: {ad}"
        nb = json.loads(yol.read_text(encoding="utf-8"))
        assert nb["nbformat"] == 4
        assert len(nb["cells"]) >= 2
        metin = "\n".join("".join(c["source"]) for c in nb["cells"])
        if ad != "00_kurulum.ipynb":
            assert "GAZEL_ID" in metin
        assert "AIza" not in metin
    assert (PROJE_KOKU / "README.md").is_file()


def test_pyproject_colab_python_313_destekler():
    import tomllib

    veri = tomllib.loads((PROJE_KOKU / "pyproject.toml").read_text(encoding="utf-8"))
    req = veri["project"]["requires-python"]
    assert "<3.13" not in req
    assert ">=3.12" in req
