"""Karakter referans görselleri ve anahtar kare üretimi."""

from pathlib import Path

from divan.llm import LLM, UretimHatasi
from divan.models import Cekim, SahnePlani, StilKarti
from divan.review import OnayEksik
from divan.store import GazelDeposu


def stil_metni(stil: StilKarti) -> str:
    temel = (
        f"Photorealistic, cinematic, 16:9 film still. "
        f"Period: {stil.donem}. Setting: {stil.mekan}. Costume: {stil.kostum}. "
        f"Lighting: {stil.isik}. Color palette: {stil.renk_paleti}. "
        f"Camera style: {stil.kamera_dili}."
    )
    if stil.yasaklar:
        temel += f" Avoid: {', '.join(stil.yasaklar)}."
    return temel


def _karakter_referanslari_topla(
    depo: GazelDeposu,
    plan: SahnePlani,
    llm: LLM,
    yeniden: list[str] | None = None,
) -> tuple[dict[str, Path], list[str]]:
    yeniden_set = set(yeniden or [])
    sonuc: dict[str, Path] = {}
    hatalar: list[str] = []
    stil_oneki = stil_metni(plan.stil)

    for k in plan.karakterler:
        yol = depo.karakter_yolu(k.id)
        var_olan = yol.exists() and yol.stat().st_size > 0
        if var_olan and k.id not in yeniden_set:
            sonuc[k.id] = yol
            continue
        prompt = (
            f"{stil_oneki} Full-body character reference sheet on a neutral studio "
            f"background, consistent face and attire: {k.ad} — {k.tarif}"
        )
        try:
            bayt = llm.gorsel_uret(prompt, [], oge_id=k.id)
            yol.write_bytes(bayt)
            sonuc[k.id] = yol
            depo.logla(
                "karakter",
                karakter_id=k.id,
                model=llm.gorsel_modeli,
                prompt=prompt,
                yeniden=bool(var_olan),
            )
        except UretimHatasi as exc:
            hatalar.append(f"{k.id} ({exc})")

    return sonuc, hatalar


def karakter_referanslari(
    depo: GazelDeposu,
    plan: SahnePlani,
    llm: LLM,
    yeniden: list[str] | None = None,
) -> dict[str, Path]:
    sonuc, hatalar = _karakter_referanslari_topla(depo, plan, llm, yeniden=yeniden)
    if hatalar:
        raise UretimHatasi(
            f"Bazı karakter referansları üretilemedi: {'; '.join(hatalar)}"
        )
    return sonuc


def kare_promptu(cekim: Cekim, plan: SahnePlani) -> str:
    parcalar = [stil_metni(plan.stil)]
    karakter_harita = {k.id: k for k in plan.karakterler}
    tarifler = [
        f"{karakter_harita[kid].ad}: {karakter_harita[kid].tarif}"
        for kid in cekim.karakterler
        if kid in karakter_harita
    ]
    if tarifler:
        parcalar.append("Characters in frame: " + "; ".join(tarifler) + ".")
    parcalar.append(cekim.kare_prompt)
    return " ".join(parcalar)


def kareleri_uret(
    depo: GazelDeposu,
    llm: LLM,
    yeniden: list[str] | None = None,
) -> list[Path]:
    plan = depo.oku("sahne_onayli.json", SahnePlani)
    if plan is None:
        raise OnayEksik(
            ["sahne_onayli.json"],
            "Onaylı sahne planı olmadan kare üretilemez.",
        )

    referans_harita, karakter_hatalari = _karakter_referanslari_topla(depo, plan, llm)
    yeniden_set = set(yeniden or [])
    sonuclar: list[Path] = []
    hatalar: list[str] = list(karakter_hatalari)

    for c in plan.cekimler:
        yol = depo.kare_yolu(c.id)
        var_olan = yol.exists() and yol.stat().st_size > 0
        if var_olan and c.id not in yeniden_set:
            sonuclar.append(yol)
            continue

        eksik_karakter = [
            kid
            for kid in c.karakterler
            if kid not in referans_harita or not referans_harita[kid].exists()
        ]
        if eksik_karakter:
            hatalar.append(
                f"{c.id} (eksik karakter referansı: {', '.join(eksik_karakter)})"
            )
            continue

        refs = [referans_harita[kid] for kid in c.karakterler]
        prompt = kare_promptu(c, plan)
        try:
            bayt = llm.gorsel_uret(prompt, refs, oge_id=c.id)
            yol.write_bytes(bayt)
            sonuclar.append(yol)
            depo.logla(
                "kare",
                cekim_id=c.id,
                model=llm.gorsel_modeli,
                prompt=prompt,
                yeniden=bool(var_olan),
            )
        except UretimHatasi as exc:
            hatalar.append(f"{c.id} ({exc})")

    if hatalar:
        raise UretimHatasi(
            f"Bazı kareler üretilemedi: {'; '.join(hatalar)}"
        )
    return sonuclar
