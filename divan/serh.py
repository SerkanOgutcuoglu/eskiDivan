"""Beyit şerhi üretimi ve onaylı örnek havuzu."""

from importlib import resources
from pathlib import Path
from typing import Literal

from divan.llm import LLM, UretimHatasi
from divan.models import Beyit, Gazel, GazelSerhi, Serh
from divan.store import GazelDeposu, tum_gazeller

PROMPT_SURUMU: str = "serh-v1"


def _sablon_oku(ad: str) -> str:
    return (resources.files("divan") / "prompts" / ad).read_text(encoding="utf-8")


def _ornekler_metni(ornekler: list[tuple[Beyit, Serh]]) -> str:
    if not ornekler:
        return ""
    parcalar = ["Onaylı örnek şerhler (üslup ve doğruluk için referans al):"]
    for beyit, serh in ornekler:
        parcalar.append(
            f"- Beyit: {beyit.misra1} / {beyit.misra2}\n"
            f"  Kastedilen anlam: {serh.kastedilen_anlam}\n"
            f"  Açıklama: {serh.aciklama}"
        )
    return "\n".join(parcalar)


def _duzeltmeler_metni(
    duzeltmeler: dict[str, str], mevcut: GazelSerhi | None
) -> str:
    if not duzeltmeler:
        return ""
    mevcut_harita = {s.beyit_id: s for s in mevcut.serhler} if mevcut else {}
    parcalar = ["Uzman düzeltmeleri (bu uyarıları mutlaka uygula):"]
    for bid, not_metni in duzeltmeler.items():
        onceki = mevcut_harita.get(bid)
        onceki_ozet = (
            f"\n  Önceki açıklama: {onceki.aciklama}\n  Önceki kastedilen anlam: {onceki.kastedilen_anlam}"
            if onceki
            else ""
        )
        parcalar.append(f"- {bid}: {not_metni}{onceki_ozet}")
    return "\n".join(parcalar)


def _beyitler_metni(gazel: Gazel, beyitler: list[Beyit]) -> str:
    satirlar = [
        f"Gazel: {gazel.baslik} | Şair: {gazel.sair} | Dönem: {gazel.donem} | id: {gazel.id}"
    ]
    for b in beyitler:
        satirlar.append(f"[{b.id}]\n  1: {b.misra1}\n  2: {b.misra2}")
    return "\n".join(satirlar)


def _kapsam_sorunlari(beklenen: list[str], serhler: list[Serh]) -> list[str]:
    gelen_id = [s.beyit_id for s in serhler]
    sorunlar: list[str] = []
    eksik = [b for b in beklenen if b not in gelen_id]
    fazla = [b for b in gelen_id if b not in beklenen]
    yinelenen = sorted({b for b in gelen_id if gelen_id.count(b) > 1})
    if eksik:
        sorunlar.append(f"eksik beyitler: {', '.join(eksik)}")
    if fazla:
        sorunlar.append(f"fazla beyitler: {', '.join(fazla)}")
    if yinelenen:
        sorunlar.append(f"yinelenen beyitler: {', '.join(yinelenen)}")
    return sorunlar


def serh_uret(
    gazel: Gazel,
    llm: LLM,
    ornekler: list[tuple[Beyit, Serh]] | None = None,
    duzeltmeler: dict[str, str] | None = None,
    mevcut: GazelSerhi | None = None,
) -> GazelSerhi:
    ornek_listesi = list(ornekler or [])
    duzeltme_haritasi = dict(duzeltmeler or {})
    mod: Literal["zero-shot", "few-shot"] = (
        "few-shot" if ornek_listesi else "zero-shot"
    )

    kismi = bool(duzeltme_haritasi and mevcut is not None)
    if kismi:
        hedef_beyitler = [b for b in gazel.beyitler if b.id in duzeltme_haritasi]
        tema_talimati = (
            f"Gazelin mevcut teması: {mevcut.tema}. Bu temayı koru ve yalnızca "
            "aşağıdaki düzeltilen beyitleri yeniden şerh et."
        )
    else:
        hedef_beyitler = list(gazel.beyitler)
        tema_talimati = (
            "Gazelin bütününü kapsayan kısa bir `tema` da yaz (beyitler bağımsız "
            "olsa da üslup bütünlüğü için)."
        )

    hedef_id = [b.id for b in hedef_beyitler]
    sablon = _sablon_oku("serh.md")
    temel_prompt = sablon.format(
        tema_talimati=tema_talimati,
        ornekler=_ornekler_metni(ornek_listesi),
        duzeltmeler=_duzeltmeler_metni(duzeltme_haritasi, mevcut),
        beyitler=_beyitler_metni(gazel, hedef_beyitler),
    )

    prompt = temel_prompt
    uretilen: GazelSerhi | None = None
    son_sorunlar: list[str] = []
    for deneme in range(2):
        aday = llm.json_uret(prompt, GazelSerhi, oge_id=gazel.id)
        sorunlar = _kapsam_sorunlari(hedef_id, aday.serhler)
        if not sorunlar:
            uretilen = aday
            break
        son_sorunlar = sorunlar
        if deneme == 0:
            prompt = (
                temel_prompt
                + "\n\nÖNCEKİ YANITTA SORUN VAR ("
                + "; ".join(sorunlar)
                + f"). Yalnızca şu beyit_id listesini tam olarak üret: {', '.join(hedef_id)}."
            )

    if uretilen is None:
        raise UretimHatasi(
            f"[{gazel.id}] Şerh kapsam hatası: {'; '.join(son_sorunlar)}"
        )

    yeni_harita = {s.beyit_id: s for s in uretilen.serhler}
    if kismi and mevcut is not None:
        eski_harita = {s.beyit_id: s for s in mevcut.serhler}
        birlesik = [
            yeni_harita[b.id] if b.id in yeni_harita else eski_harita[b.id]
            for b in gazel.beyitler
        ]
        tema = mevcut.tema or uretilen.tema
    else:
        birlesik = [yeni_harita[b.id] for b in gazel.beyitler]
        tema = uretilen.tema

    return GazelSerhi(
        gazel_id=gazel.id,
        tema=tema,
        serhler=birlesik,
        model=llm.metin_modeli,
        prompt_surumu=PROMPT_SURUMU,
        mod=mod,
    )


def ornek_havuzu(
    kok: Path, haric: str, en_fazla: int = 6
) -> list[tuple[Beyit, Serh]]:
    sonuc: list[tuple[Beyit, Serh]] = []
    for gid in tum_gazeller(kok):
        if gid == haric:
            continue
        depo = GazelDeposu(kok, gid)
        onayli = depo.oku("serh_onayli.json", GazelSerhi)
        if onayli is None:
            continue
        gazel = depo.gazel()
        beyit_harita = {b.id: b for b in gazel.beyitler}
        for s in onayli.serhler:
            beyit = beyit_harita.get(s.beyit_id)
            if beyit is not None:
                sonuc.append((beyit, s))
                if len(sonuc) >= en_fazla:
                    return sonuc
    return sonuc


def serh_adimi(
    depo: GazelDeposu, llm: LLM, yeniden: bool = False
) -> GazelSerhi:
    onayli = depo.oku("serh_onayli.json", GazelSerhi)
    if onayli is not None:
        return onayli
    mevcut = depo.oku("serh.json", GazelSerhi)
    if mevcut is not None and not yeniden:
        return mevcut

    gazel = depo.gazel()
    zeroshot = depo.oku("serh_zeroshot.json", GazelSerhi)
    if zeroshot is None:
        zeroshot = serh_uret(gazel, llm)
        depo.yaz("serh_zeroshot.json", zeroshot)
        depo.logla(
            "serh",
            model=zeroshot.model,
            prompt_surumu=zeroshot.prompt_surumu,
            mod=zeroshot.mod,
            hedef="zeroshot",
        )

    ornekler = ornek_havuzu(depo.kok, haric=depo.gazel_id)
    if ornekler:
        sonuc = serh_uret(gazel, llm, ornekler=ornekler)
        depo.logla(
            "serh",
            model=sonuc.model,
            prompt_surumu=sonuc.prompt_surumu,
            mod=sonuc.mod,
            ornek_sayisi=len(ornekler),
        )
    else:
        sonuc = zeroshot

    depo.yaz("serh.json", sonuc)
    return sonuc
