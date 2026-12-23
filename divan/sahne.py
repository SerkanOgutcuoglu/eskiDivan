"""Altyazı süre hesabı, sahne planı üretimi ve doğrulaması."""

from importlib import resources

from divan import config
from divan.llm import LLM, UretimHatasi
from divan.models import AltyaziBlogu, Gazel, GazelSerhi, SahnePlani
from divan.review import OnayEksik
from divan.store import GazelDeposu

PROMPT_SURUMU: str = "sahne-v1"


def _sablon_oku(ad: str) -> str:
    return (resources.files("divan") / "prompts" / ad).read_text(encoding="utf-8")


def okuma_suresi(metin: str) -> float:
    return max(config.MIN_OKUMA_SN, round(len(metin) / config.OKUMA_HIZI, 1))


def altyazilari_hesapla(gazel: Gazel, serhi: GazelSerhi) -> list[AltyaziBlogu]:
    serh_harita = {s.beyit_id: s for s in serhi.serhler}
    bloklar: list[AltyaziBlogu] = []
    for b in gazel.beyitler:
        beyit_metin = f"{b.misra1}\n{b.misra2}"
        bloklar.append(
            AltyaziBlogu(
                beyit_id=b.id,
                tur="beyit",
                metin=beyit_metin,
                sure_sn=okuma_suresi(beyit_metin),
            )
        )
        aciklama = serh_harita[b.id].aciklama
        bloklar.append(
            AltyaziBlogu(
                beyit_id=b.id,
                tur="aciklama",
                metin=aciklama,
                sure_sn=okuma_suresi(aciklama),
            )
        )
    return bloklar


def beyit_min_suresi(altyazilar: list[AltyaziBlogu], beyit_id: str) -> float:
    return round(sum(a.sure_sn for a in altyazilar if a.beyit_id == beyit_id), 2)


def plani_dogrula(plan: SahnePlani, gazel: Gazel) -> list[str]:
    sorunlar: list[str] = []
    beyit_idleri = {b.id for b in gazel.beyitler}
    karakter_idleri = {k.id for k in plan.karakterler}
    gorulen_cekim: set[str] = set()

    for c in plan.cekimler:
        if c.id in gorulen_cekim:
            sorunlar.append(f"Yinelenen çekim kimliği: {c.id}")
        gorulen_cekim.add(c.id)
        if c.beyit_id not in beyit_idleri:
            sorunlar.append(f"{c.id}: bilinmeyen beyit_id ({c.beyit_id})")
        if not c.id.startswith(f"{c.beyit_id}-"):
            sorunlar.append(f"{c.id}: çekim kimliği {c.beyit_id}- ile başlamalı")
        for kid in c.karakterler:
            if kid not in karakter_idleri:
                sorunlar.append(f"{c.id}: bilinmeyen karakter kimliği ({kid})")
        if c.gosterim == "birebir" and not c.politika_gerekcesi.strip():
            sorunlar.append(
                f"{c.id}: birebir gösterim için politika_gerekcesi boş olamaz"
            )

    beyit_sirasi = {b.id: i for i, b in enumerate(gazel.beyitler)}
    son_sira = -1
    for c in plan.cekimler:
        sira = beyit_sirasi.get(c.beyit_id)
        if sira is not None:
            if sira < son_sira:
                sorunlar.append(
                    f"{c.id}: çekimler gazelin beyit sırasına uygun ve ardışık değil"
                )
                break
            son_sira = sira

    for b in gazel.beyitler:
        cekimler = [c for c in plan.cekimler if c.beyit_id == b.id]
        if not (2 <= len(cekimler) <= 4):
            sorunlar.append(
                f"{b.id}: beyit başına 2–4 çekim olmalı (bulunan: {len(cekimler)})"
            )
        if plan.altyazilar:
            min_sure = beyit_min_suresi(plan.altyazilar, b.id)
            toplam = sum(c.sure_sn for c in cekimler)
            if toplam < min_sure - 4.0:
                sorunlar.append(
                    f"{b.id}: çekim eksik (çekimler {toplam:.1f} sn, asgari {min_sure:.1f} sn)"
                )
    return sorunlar


def _serhler_metni(
    gazel: Gazel, serhi: GazelSerhi, altyazilar: list[AltyaziBlogu]
) -> str:
    serh_harita = {s.beyit_id: s for s in serhi.serhler}
    parcalar = [
        f"Gazel: {gazel.baslik} | Şair: {gazel.sair} | Dönem: {gazel.donem} | Tema: {serhi.tema}"
    ]
    for b in gazel.beyitler:
        s = serh_harita[b.id]
        min_s = beyit_min_suresi(altyazilar, b.id)
        mecaz = "; ".join(f"{m.ifade} → {m.kastedilen}" for m in s.mecazlar)
        parcalar.append(
            f"[{b.id}] (asgari okuma süresi: {min_s} sn)\n"
            f"  Beyit: {b.misra1} / {b.misra2}\n"
            f"  Katman: {s.katman}\n"
            f"  Mecazlar: {mecaz}\n"
            f"  Kastedilen anlam: {s.kastedilen_anlam}\n"
            f"  Altyazı açıklaması: {s.aciklama}"
        )
    return "\n".join(parcalar)


def _duzeltme_metni(duzeltmeler: dict[str, str], mevcut: SahnePlani | None) -> str:
    if not duzeltmeler or mevcut is None:
        return ""
    satirlar = [
        "Kısmi düzeltme modu: Yalnızca aşağıda belirtilen öğeleri uzman notuna göre yenile. "
        "Düzeltilen her çekimin `id` ve `beyit_id` alanlarını BİREBİR aynı bırak.",
        f"Mevcut stil: {mevcut.stil.model_dump_json()}",
        f"Mevcut karakterler: {[k.model_dump() for k in mevcut.karakterler]}",
        "Uzman düzeltmeleri:",
    ]
    cekim_harita = {c.id: c for c in mevcut.cekimler}
    for oid, not_metni in duzeltmeler.items():
        if oid == "stil":
            satirlar.append(f"- stil: {not_metni}")
        else:
            eski = cekim_harita.get(oid)
            ozet = f"\n  Önceki çekim JSON: {eski.model_dump_json()}" if eski else ""
            satirlar.append(f"- {oid}: {not_metni}{ozet}")
    return "\n".join(satirlar)


def _birlestir(
    mevcut: SahnePlani, aday: SahnePlani, duzeltmeler: dict[str, str]
) -> tuple[SahnePlani, list[str]]:
    stil = aday.stil if "stil" in duzeltmeler else mevcut.stil
    karakterler = (
        aday.karakterler
        if ("stil" in duzeltmeler and aday.karakterler)
        else mevcut.karakterler
    )
    aday_cekimler = {c.id: c for c in aday.cekimler}
    cekim_duzeltmeleri = [k for k in duzeltmeler if k != "stil"]
    eksik_hedefler = [cid for cid in cekim_duzeltmeleri if cid not in aday_cekimler]
    cekim_set = set(cekim_duzeltmeleri)
    yeni_cekimler = [
        aday_cekimler[c.id]
        if (c.id in cekim_set and c.id in aday_cekimler)
        else c
        for c in mevcut.cekimler
    ]
    plan = SahnePlani(
        gazel_id=mevcut.gazel_id,
        stil=stil,
        karakterler=karakterler,
        cekimler=yeni_cekimler,
    )
    sorunlar = (
        [f"eksik düzeltilen çekimler (kimlikler birebir korunmalı): {', '.join(eksik_hedefler)}"]
        if eksik_hedefler
        else []
    )
    return plan, sorunlar


def _cekimleri_sirala(plan: SahnePlani, gazel: Gazel) -> list:
    beyit_sirasi = {b.id: i for i, b in enumerate(gazel.beyitler)}
    return sorted(
        plan.cekimler,
        key=lambda c: (beyit_sirasi.get(c.beyit_id, len(beyit_sirasi)), c.id),
    )


def sahne_plani_uret(
    gazel: Gazel,
    serhi_onayli: GazelSerhi,
    llm: LLM,
    duzeltmeler: dict[str, str] | None = None,
    mevcut: SahnePlani | None = None,
) -> SahnePlani:
    altyazilar = altyazilari_hesapla(gazel, serhi_onayli)
    duzeltme_haritasi = dict(duzeltmeler or {})
    kismi = bool(duzeltme_haritasi and mevcut is not None)

    sablon = _sablon_oku("sahne.md")
    temel_prompt = sablon.format(
        duzeltme_talimati=_duzeltme_metni(duzeltme_haritasi, mevcut),
        serhler=_serhler_metni(gazel, serhi_onayli, altyazilar),
    )

    prompt = temel_prompt
    son_sorunlar: list[str] = []
    for deneme in range(2):
        aday = llm.json_uret(prompt, SahnePlani, oge_id=gazel.id)
        ek_sorunlar: list[str] = []
        if kismi and mevcut is not None:
            birlesik, ek_sorunlar = _birlestir(mevcut, aday, duzeltme_haritasi)
        else:
            birlesik = aday
        tam = SahnePlani(
            gazel_id=gazel.id,
            stil=birlesik.stil,
            karakterler=birlesik.karakterler,
            cekimler=_cekimleri_sirala(birlesik, gazel),
            altyazilar=altyazilar,
            model=llm.metin_modeli,
            prompt_surumu=PROMPT_SURUMU,
        )
        sorunlar = ek_sorunlar + plani_dogrula(tam, gazel)
        if not sorunlar:
            return tam
        son_sorunlar = sorunlar
        if deneme == 0:
            prompt = (
                temel_prompt
                + "\n\nÖNCEKİ PLANDA DOĞRULAMA SORUNLARI VAR:\n- "
                + "\n- ".join(sorunlar)
                + "\nBu sorunların tamamını düzelt."
            )

    raise UretimHatasi(
        f"[{gazel.id}] Sahne planı doğrulanamadı: {'; '.join(son_sorunlar)}"
    )


def sahne_adimi(
    depo: GazelDeposu, llm: LLM, yeniden: bool = False
) -> SahnePlani:
    onayli = depo.oku("sahne_onayli.json", SahnePlani)
    if onayli is not None:
        return onayli
    mevcut = depo.oku("sahne.json", SahnePlani)
    if mevcut is not None and not yeniden:
        return mevcut

    serhi_onayli = depo.oku("serh_onayli.json", GazelSerhi)
    if serhi_onayli is None:
        raise OnayEksik(
            ["serh_onayli.json"],
            "Onaylı şerh olmadan sahne planı üretilemez.",
        )
    gazel = depo.gazel()
    plan = sahne_plani_uret(gazel, serhi_onayli, llm)
    depo.yaz("sahne.json", plan)
    depo.logla(
        "sahne",
        model=plan.model,
        prompt_surumu=plan.prompt_surumu,
        cekim_sayisi=len(plan.cekimler),
    )
    return plan
