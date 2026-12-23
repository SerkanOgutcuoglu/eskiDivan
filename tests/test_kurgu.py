import json
import subprocess
from pathlib import Path

import pytest

from divan.altyazi import zaman_cizelgesi
from divan.flow import KlipEksik
from divan.kurgu import (
    altyazi_gom_komutu,
    birlestir_komutu,
    ffmpeg_var,
    gazel_videosu,
    normalize_komutu,
)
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


def _plan() -> SahnePlani:
    return SahnePlani(
        gazel_id="deneme",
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
            _cekim("b01-c1", "b01", 2.0),
            _cekim("b01-c2", "b01", 2.0),
            _cekim("b02-c1", "b02", 2.0),
            _cekim("b02-c2", "b02", 2.0),
        ],
        altyazilar=[
            AltyaziBlogu(
                beyit_id="b01",
                tur="beyit",
                metin="Saçma ey göz eşkden\nKılmaz çâre su",
                sure_sn=2.0,
            ),
            AltyaziBlogu(
                beyit_id="b01",
                tur="aciklama",
                metin="Gönüldeki aşk ateşi gözyaşıyla sönmez.",
                sure_sn=3.0,
            ),
            AltyaziBlogu(
                beyit_id="b02",
                tur="beyit",
                metin="Âb-gûndur günbed-i devvâr\nYâ muhît olmış su",
                sure_sn=2.0,
            ),
            AltyaziBlogu(
                beyit_id="b02",
                tur="aciklama",
                metin="Gökyüzünü gözyaşım sardı.",
                sure_sn=2.0,
            ),
        ],
    )


def test_normalize_komutu_cozunurluk_fps(tmp_path: Path):
    cmd = normalize_komutu(tmp_path / "in.mp4", tmp_path / "out.mp4", 6.5)
    komut_str = " ".join(cmd)
    assert "1920:1080" in komut_str
    assert "fps=24" in komut_str
    assert "tpad=stop_mode=clone" in komut_str
    assert "6.500" in komut_str
    assert "libx264" in komut_str
    assert "yuv420p" in komut_str


def test_birlestir_komutu_gecis_ve_concat(tmp_path: Path):
    parcalar = [tmp_path / f"p{i}.mp4" for i in range(4)]
    cmd = birlestir_komutu(
        parcalar, tmp_path / "tam.mp4", gecis_sonrasi=[1], sureler=[2.0, 3.0, 2.0, 2.0]
    )
    komut_str = " ".join(cmd)
    assert "fade=t=out:st=2.750:d=0.25" in komut_str
    assert "fade=t=in:st=0:d=0.25" in komut_str
    assert "concat=" in komut_str
    assert "d=0.5" in komut_str


def test_altyazi_komutu_utf8_ve_font(tmp_path: Path):
    cmd = altyazi_gom_komutu(
        tmp_path / "in.mp4", tmp_path / "deneme.srt", tmp_path / "out.mp4"
    )
    komut_str = " ".join(cmd)
    assert "charenc=UTF-8" in komut_str
    assert "FontName=Noto Serif" in komut_str
    assert "FontSize=14" in komut_str
    assert "Outline=1" in komut_str
    assert "MarginV=20" in komut_str


@pytest.mark.skipif(not ffmpeg_var(), reason="ffmpeg yok")
def test_altyazi_tek_tirnakli_yolda_ve_tum_turkce_harflerle(tmp_path: Path):
    dizin = tmp_path / "Fuzuli'nin Gazeli"
    dizin.mkdir()
    klip = dizin / "ham.mp4"
    srt = dizin / "alt.srt"
    cikti = dizin / "son.mp4"
    _renkli_klip_uret(klip, "black", "1920x1080", 24, 2.0)
    srt.write_text(
        "1\n00:00:00,000 --> 00:00:02,000\n"
        "Âşıkların gönlündeki çâre: îşret, ûd, şevk, ğam, ışık, İlahî, çiğ, öz, ümit.\n",
        encoding="utf-8",
    )
    sonuc = subprocess.run(
        altyazi_gom_komutu(klip, srt, cikti),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert sonuc.returncode == 0, sonuc.stderr[-500:]
    assert cikti.exists() and cikti.stat().st_size > 0


def test_eksik_klipte_kurgu_baslamaz(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "deneme")
    depo.yaz("sahne_onayli.json", _plan())
    with pytest.raises(KlipEksik):
        gazel_videosu(depo)


def _renkli_klip_uret(yol: Path, renk: str, boyut: str, fps: int, sure: float) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={renk}:s={boyut}:r={fps}:d={sure}",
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
def test_uctan_uca_renkli_kliplerle(tmp_path: Path):
    depo = GazelDeposu(tmp_path, "deneme")
    plan = _plan()
    depo.yaz("sahne_onayli.json", plan)

    # Farklı çözünürlük, fps ve kısa sürelerle (son çekim dondurularak uzayacak)
    _renkli_klip_uret(depo.klip_yolu("b01-c1"), "red", "640x480", 30, 2.0)
    _renkli_klip_uret(depo.klip_yolu("b01-c2"), "blue", "1280x720", 25, 1.5)
    _renkli_klip_uret(depo.klip_yolu("b02-c1"), "green", "640x480", 30, 2.0)
    _renkli_klip_uret(depo.klip_yolu("b02-c2"), "yellow", "1280x720", 25, 2.0)

    cikti = gazel_videosu(depo, beyit_videolari=True)
    assert cikti.exists()
    assert (depo.cikti_dizini() / "deneme.srt").exists()
    assert (depo.cikti_dizini() / "deneme-b01.mp4").exists()
    assert (depo.cikti_dizini() / "deneme-b02.mp4").exists()

    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate:format=duration",
            "-of",
            "json",
            str(cikti),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    veri = json.loads(probe.stdout)
    stream = veri["streams"][0]
    assert stream["width"] == 1920
    assert stream["height"] == 1080
    assert stream["r_frame_rate"] == "24/1"

    beklenen_sure = zaman_cizelgesi(plan)[-1].bitis
    gercek_sure = float(veri["format"]["duration"])
    assert abs(gercek_sure - beklenen_sure) <= 0.3
