"""Hoca inceleme tablosu satırları ve onay kapısı."""

from divan.models import Gazel, GazelSerhi, InceKayit, InceTuru, SahnePlani
from divan.store import GazelDeposu, ZatenVar

BASLIK: list[str] = ["oge_id", "metin", "oneri", "onay", "duzeltme"]

_ONAY_EVET = {"evet", "e", "✓", "x", "onay"}
_ONAY_HAYIR = {"hayır", "hayir", "h", "red"}


class OnayEksik(Exception):
    """Onaylanmamış veya düzeltme bekleyen öğeler olduğunda fırlatılır."""

    def __init__(self, ogeler: list[str], mesaj: str | None = None) -> None:
        self.ogeler = list(ogeler)
        metin = mesaj or f"Onay eksik veya düzeltme var: {', '.join(self.ogeler)}"
        super().__init__(metin)


def _tr_kucuk(metin: str) -> str:
    return metin.strip().replace("İ", "i").replace("I", "ı").lower()


def _onay_coz(deger: str) -> bool | None:
    norm = _tr_kucuk(deger)
    if not norm:
        return None
    if norm in _ONAY_EVET:
        return True
    if norm in _ONAY_HAYIR:
        return False
    return None


def serh_satirlari(gazel: Gazel, serhi: GazelSerhi) -> list[list[str]]:
    serh_harita = {s.beyit_id: s for s in serhi.serhler}
    satirlar: list[list[str]] = [list(BASLIK)]
    for b in gazel.beyitler:
        s = serh_harita[b.id]
        kelimeler = "; ".join(f"{k.kelime}: {k.anlam}" for k in s.kelimeler)
        mecazlar = "; ".join(
            f"{m.ifade} ({m.tur} → {m.kastedilen})" for m in s.mecazlar
        )
        oneri = "\n".join(
            [
                f"Kelimeler: {kelimeler}",
                f"Mecazlar: {mecazlar}",
                f"Düz anlam: {s.duz_anlam}",
                f"Kastedilen anlam ({s.katman}): {s.kastedilen_anlam}",
                f"Altyazı açıklaması: {s.aciklama}",
            ]
        )
        satirlar.append([b.id, f"{b.misra1}\n{b.misra2}", oneri, "", ""])
    return satirlar


def sahne_satirlari(plan: SahnePlani) -> list[list[str]]:
    satirlar: list[list[str]] = [list(BASLIK)]
    stil = plan.stil
    karakterler = "\n".join(
        f"- {k.id} ({k.ad}): {k.tarif}" for k in plan.karakterler
    ) or "(yok)"
    stil_metin = f"Dönem: {stil.donem} | Mekân: {stil.mekan}"
    stil_oneri = "\n".join(
        [
            f"Kostüm: {stil.kostum}",
            f"Işık: {stil.isik}",
            f"Renk paleti: {stil.renk_paleti}",
            f"Kamera dili: {stil.kamera_dili}",
            f"Yasaklar: {', '.join(stil.yasaklar)}",
            f"Karakterler:\n{karakterler}",
        ]
    )
    satirlar.append(["stil", stil_metin, stil_oneri, "", ""])

    for c in plan.cekimler:
        metin = f"[{c.beyit_id}] ({c.sure_sn} sn) {c.gorunen}"
        oneri = "\n".join(
            [
                f"Kamera: {c.kamera}",
                f"Mecaz gösterimi ({c.gosterim}): {c.mecaz_gosterimi}",
                f"Politika gerekçesi: {c.politika_gerekcesi}",
                f"Karakterler: {', '.join(c.karakterler) or '-'}",
            ]
        )
        satirlar.append([c.id, metin, oneri, "", ""])
    return satirlar


def satirlari_oku(satirlar: list[list[str]]) -> list[InceKayit]:
    kayitlar: list[InceKayit] = []
    for i, satir in enumerate(satirlar):
        if not satir:
            continue
        oge_id = satir[0].strip()
        if not oge_id:
            continue
        if i == 0 and oge_id == BASLIK[0]:
            continue
        onay_str = satir[3] if len(satir) > 3 else ""
        duzeltme_str = satir[4].strip() if len(satir) > 4 else ""
        kayitlar.append(
            InceKayit(
                oge_id=oge_id,
                onay=_onay_coz(onay_str),
                duzeltme=duzeltme_str,
            )
        )
    return kayitlar


def duzeltmeler(kayitlar: list[InceKayit]) -> dict[str, str]:
    sonuc: dict[str, str] = {}
    for k in kayitlar:
        not_metni = k.duzeltme.strip()
        if not_metni:
            sonuc[k.oge_id] = not_metni
        elif k.onay is False:
            sonuc[k.oge_id] = "Reddedildi; anlam ve uygunluk açısından yeniden üretilmeli."
    return sonuc


def _turu_kaydet(
    depo: GazelDeposu, dosya: str, kayitlar: list[InceKayit]
) -> list[InceTuru]:
    gecmis = depo.oku_liste(dosya, InceTuru) or []
    gecmis.append(InceTuru(tur=len(gecmis) + 1, kayitlar=list(kayitlar)))
    depo.yaz(dosya, gecmis, ustune_yaz=True)
    return gecmis


def _eksikleri_bul(
    beklenen: list[str], kayitlar: list[InceKayit]
) -> list[str]:
    harita = {k.oge_id: k for k in kayitlar}
    eksikler: list[str] = []
    for oid in beklenen:
        k = harita.get(oid)
        if k is None or k.onay is not True or k.duzeltme.strip():
            eksikler.append(oid)
    return eksikler


def satirlari_birlestir(
    yeni_satirlar: list[list[str]], mevcut_satirlar: list[list[str]]
) -> list[list[str]]:
    """Önerisi değişmeyen satırlardaki önceki onayları korur, yenilenenleri boşaltır."""
    mevcut_harita: dict[str, list[str]] = {}
    for i, satir in enumerate(mevcut_satirlar):
        if not satir or (i == 0 and satir[0].strip() == BASLIK[0]):
            continue
        mevcut_harita[satir[0].strip()] = satir

    sonuc: list[list[str]] = []
    for i, satir in enumerate(yeni_satirlar):
        kopya = list(satir)
        if i == 0 and kopya and kopya[0].strip() == BASLIK[0]:
            sonuc.append(kopya)
            continue
        eski = mevcut_harita.get(kopya[0].strip()) if kopya else None
        if eski is not None and len(eski) > 2 and len(kopya) > 2 and eski[2] == kopya[2]:
            eski_onay = eski[3] if len(eski) > 3 else ""
            eski_duz = eski[4].strip() if len(eski) > 4 else ""
            if _onay_coz(eski_onay) is True and not eski_duz:
                while len(kopya) < 5:
                    kopya.append("")
                kopya[3] = eski_onay
                kopya[4] = ""
        sonuc.append(kopya)
    return sonuc


def onayla_serh(depo: GazelDeposu, kayitlar: list[InceKayit]) -> GazelSerhi:
    if (depo.dizin / "serh_onayli.json").exists():
        raise ZatenVar(f"Şerh zaten onaylı: {depo.dizin / 'serh_onayli.json'}")
    serhi = depo.oku("serh.json", GazelSerhi)
    if serhi is None:
        raise OnayEksik(["serh.json"], "Önce şerh üretilmeli (serh.json yok).")
    _turu_kaydet(depo, "inceleme_serh.json", kayitlar)
    beklenen = [b.id for b in depo.gazel().beyitler]
    eksikler = _eksikleri_bul(beklenen, kayitlar)
    if eksikler:
        raise OnayEksik(eksikler)
    depo.yaz("serh_onayli.json", serhi)
    return serhi


def onayla_sahne(depo: GazelDeposu, kayitlar: list[InceKayit]) -> SahnePlani:
    if (depo.dizin / "sahne_onayli.json").exists():
        raise ZatenVar(f"Sahne planı zaten onaylı: {depo.dizin / 'sahne_onayli.json'}")
    plan = depo.oku("sahne.json", SahnePlani)
    if plan is None:
        raise OnayEksik(["sahne.json"], "Önce sahne planı üretilmeli (sahne.json yok).")
    _turu_kaydet(depo, "inceleme_sahne.json", kayitlar)
    beklenen = ["stil"] + [c.id for c in plan.cekimler]
    eksikler = _eksikleri_bul(beklenen, kayitlar)
    if eksikler:
        raise OnayEksik(eksikler)
    depo.yaz("sahne_onayli.json", plan)
    return plan
