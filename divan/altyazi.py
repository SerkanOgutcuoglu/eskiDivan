"""Zaman çizelgesi ve SRT altyazı üretimi."""

from dataclasses import dataclass
from pathlib import Path

from divan import config
from divan.models import SahnePlani
from divan.store import GazelDeposu


@dataclass
class Segment:
    beyit_id: str
    baslangic: float
    bitis: float
    cekimler: list[tuple[str, float]]


def _srt_zaman(saniye: float) -> str:
    toplam_ms = max(0, round(saniye * 1000))
    saat, kalan = divmod(toplam_ms, 3_600_000)
    dakika, kalan = divmod(kalan, 60_000)
    sn, ms = divmod(kalan, 1000)
    return f"{saat:02d}:{dakika:02d}:{sn:02d},{ms:03d}"


def zaman_cizelgesi(plan: SahnePlani) -> list[Segment]:
    gruplar: dict[str, list[tuple[str, float]]] = {}
    sira: list[str] = []
    for c in plan.cekimler:
        if c.beyit_id not in gruplar:
            gruplar[c.beyit_id] = []
            sira.append(c.beyit_id)
        gruplar[c.beyit_id].append((c.id, float(c.sure_sn)))

    segmentler: list[Segment] = []
    imlec = 0.0
    for i, bid in enumerate(sira):
        if i > 0:
            imlec = round(imlec + config.BEYIT_GECIS_SN, 3)
        cekimler = list(gruplar[bid])
        cekim_toplam = round(sum(s for _, s in cekimler), 3)
        altyazi_toplam = round(
            sum(a.sure_sn for a in plan.altyazilar if a.beyit_id == bid), 3
        )
        hedef = max(cekim_toplam, altyazi_toplam)
        if hedef > cekim_toplam and cekimler:
            son_id, son_sure = cekimler[-1]
            cekimler[-1] = (son_id, round(son_sure + (hedef - cekim_toplam), 3))
        baslangic = imlec
        bitis = round(baslangic + hedef, 3)
        segmentler.append(
            Segment(
                beyit_id=bid,
                baslangic=baslangic,
                bitis=bitis,
                cekimler=cekimler,
            )
        )
        imlec = bitis
    return segmentler


def srt_uret(
    plan: SahnePlani, cizelge: list[Segment] | None = None
) -> str:
    segmentler = cizelge if cizelge is not None else zaman_cizelgesi(plan)
    kayitlar: list[str] = []
    sira_no = 1
    for seg in segmentler:
        t = seg.baslangic
        for blok in plan.altyazilar:
            if blok.beyit_id != seg.beyit_id:
                continue
            bas = t
            son = round(t + blok.sure_sn, 3)
            kayitlar.append(
                f"{sira_no}\n{_srt_zaman(bas)} --> {_srt_zaman(son)}\n{blok.metin}\n"
            )
            t = son
            sira_no += 1
    return "\n".join(kayitlar)


def beyit_srt_uret(plan: SahnePlani, beyit_id: str) -> str:
    kayitlar: list[str] = []
    t = 0.0
    sira_no = 1
    for blok in plan.altyazilar:
        if blok.beyit_id != beyit_id:
            continue
        bas = t
        son = round(t + blok.sure_sn, 3)
        kayitlar.append(
            f"{sira_no}\n{_srt_zaman(bas)} --> {_srt_zaman(son)}\n{blok.metin}\n"
        )
        t = son
        sira_no += 1
    return "\n".join(kayitlar)


def srt_yaz(depo: GazelDeposu, plan: SahnePlani) -> Path:
    yol = depo.cikti_dizini() / f"{plan.gazel_id}.srt"
    yol.write_text(srt_uret(plan), encoding="utf-8")
    return yol
