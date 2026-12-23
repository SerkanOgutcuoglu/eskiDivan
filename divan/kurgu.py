"""FFmpeg ile video normalizasyonu, birleştirme ve altyazı gömme."""

import shutil
import subprocess
import tempfile
from pathlib import Path

from divan import config
from divan.altyazi import beyit_srt_uret, srt_yaz, zaman_cizelgesi
from divan.flow import klipleri_denetle
from divan.models import SahnePlani
from divan.review import OnayEksik
from divan.store import GazelDeposu


def ffmpeg_var() -> bool:
    return shutil.which("ffmpeg") is not None


def _ffmpeg_filtre_yolu(yol: Path) -> str:
    # İki katmanlı ffmpeg filtre kaçışı (1: filtergraph, 2: subtitles seçeneği)
    metin = str(yol.resolve()).replace("\\", "/")
    for ozel, kacis in (
        (":", r"\\:"),
        ("'", r"\\\'"),
        (",", r"\,"),
        (";", r"\;"),
        ("[", r"\["),
        ("]", r"\]"),
    ):
        metin = metin.replace(ozel, kacis)
    return metin


def normalize_komutu(girdi: Path, cikti: Path, sure: float) -> list[str]:
    w = config.VIDEO_GENISLIK
    h = config.VIDEO_YUKSEKLIK
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
        f"fps={config.FPS},"
        f"tpad=stop_mode=clone:stop_duration={sure:.3f}"
    )
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(girdi),
        "-vf",
        vf,
        "-t",
        f"{sure:.3f}",
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        str(cikti),
    ]


def birlestir_komutu(
    parcalar: list[Path],
    cikti: Path,
    gecis_sonrasi: list[int],
    sureler: list[float] | None = None,
) -> list[str]:
    cmd: list[str] = ["ffmpeg", "-y"]
    for p in parcalar:
        cmd.extend(["-i", str(p)])

    gecis_set = set(gecis_sonrasi)
    filtreler: list[str] = []
    sirali_etiketler: list[str] = []
    fade_sn = min(0.25, config.BEYIT_GECIS_SN / 2)

    for i in range(len(parcalar)):
        zincir = f"[{i}:v]setpts=PTS-STARTPTS"
        if i > 0 and (i - 1) in gecis_set:
            zincir += f",fade=t=in:st=0:d={fade_sn:.2f}"
        if (
            i in gecis_set
            and i < len(parcalar) - 1
            and sureler is not None
            and i < len(sureler)
        ):
            out_bas = max(0.0, sureler[i] - fade_sn)
            zincir += f",fade=t=out:st={out_bas:.3f}:d={fade_sn:.2f}"
        zincir += f"[v{i}]"
        filtreler.append(zincir)
        sirali_etiketler.append(f"[v{i}]")

        if i in gecis_set and i < len(parcalar) - 1:
            filtreler.append(
                f"color=c=black:s={config.VIDEO_GENISLIK}x{config.VIDEO_YUKSEKLIK}"
                f":r={config.FPS}:d={config.BEYIT_GECIS_SN},setsar=1,format=yuv420p[blk{i}]"
            )
            sirali_etiketler.append(f"[blk{i}]")

    filtreler.append(
        f"{''.join(sirali_etiketler)}concat=n={len(sirali_etiketler)}:v=1:a=0[vout]"
    )
    cmd.extend(
        [
            "-filter_complex",
            ";".join(filtreler),
            "-map",
            "[vout]",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(config.FPS),
            str(cikti),
        ]
    )
    return cmd


def altyazi_gom_komutu(girdi: Path, srt: Path, cikti: Path) -> list[str]:
    srt_kacis = _ffmpeg_filtre_yolu(srt)
    # libass SRT varsayılan sanal tuvali 384x288'dir; 1080p'de ~3.75x ölçeklenir
    # (FontSize=14 → ~52 px, Outline=1 → ~3.75 px, MarginV=20 → ~75 px).
    vf = (
        f"subtitles=filename={srt_kacis}:charenc=UTF-8:"
        "force_style='FontName=Noto Serif,FontSize=14,Outline=1,MarginV=20'"
    )
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(girdi),
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        str(cikti),
    ]


def _calistir(cmd: list[str]) -> None:
    sonuc = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if sonuc.returncode != 0:
        son_satirlar = "\n".join(sonuc.stderr.splitlines()[-20:])
        raise RuntimeError(f"ffmpeg hatası (kod {sonuc.returncode}):\n{son_satirlar}")


def gazel_videosu(depo: GazelDeposu, beyit_videolari: bool = True) -> Path:
    plan = depo.oku("sahne_onayli.json", SahnePlani)
    if plan is None:
        raise OnayEksik(
            ["sahne_onayli.json"],
            "Onaylı sahne planı olmadan kurgu yapılamaz.",
        )
    klipleri_denetle(depo, plan)

    cizelge = zaman_cizelgesi(plan)
    srt_yolu = srt_yaz(depo, plan)
    cikti_dizini = depo.cikti_dizini()
    son_video = cikti_dizini / f"{plan.gazel_id}.mp4"

    with tempfile.TemporaryDirectory() as gecici_str:
        gecici = Path(gecici_str)
        tum_parcalar: list[Path] = []
        tum_sureler: list[float] = []
        gecis_sonrasi: list[int] = []
        beyit_parcalari: dict[str, list[Path]] = {}

        for seg_idx, seg in enumerate(cizelge):
            seg_listesi: list[Path] = []
            for cekim_id, sure in seg.cekimler:
                girdi = depo.klip_yolu(cekim_id)
                norm = gecici / f"norm_{cekim_id}.mp4"
                _calistir(normalize_komutu(girdi, norm, sure))
                tum_parcalar.append(norm)
                tum_sureler.append(sure)
                seg_listesi.append(norm)
            beyit_parcalari[seg.beyit_id] = seg_listesi
            if seg_idx < len(cizelge) - 1:
                gecis_sonrasi.append(len(tum_parcalar) - 1)

        birlesik = gecici / "birlesik.mp4"
        _calistir(
            birlestir_komutu(
                tum_parcalar, birlesik, gecis_sonrasi, sureler=tum_sureler
            )
        )
        gecici_srt = gecici / "gazel.srt"
        shutil.copy2(srt_yolu, gecici_srt)
        _calistir(altyazi_gom_komutu(birlesik, gecici_srt, son_video))

        if beyit_videolari:
            for seg in cizelge:
                b_birlesik = gecici / f"birlesik_{seg.beyit_id}.mp4"
                b_srt = gecici / f"{seg.beyit_id}.srt"
                b_srt.write_text(
                    beyit_srt_uret(plan, seg.beyit_id), encoding="utf-8"
                )
                b_cikti = cikti_dizini / f"{plan.gazel_id}-{seg.beyit_id}.mp4"
                _calistir(
                    birlestir_komutu(beyit_parcalari[seg.beyit_id], b_birlesik, [])
                )
                _calistir(altyazi_gom_komutu(b_birlesik, b_srt, b_cikti))

    depo.logla(
        "kurgu",
        cikti=str(son_video),
        sure_sn=cizelge[-1].bitis if cizelge else 0.0,
        beyit_videolari=beyit_videolari,
    )
    return son_video
