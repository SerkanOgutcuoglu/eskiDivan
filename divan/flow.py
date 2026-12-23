"""Flow (Veo) için çekim listesi oluşturma ve indirilen klipleri denetleme."""

from pathlib import Path

from divan.models import SahnePlani
from divan.store import GazelDeposu


class KlipEksik(Exception):
    """Kurgu öncesi eksik veya boş video klipleri tespit edildiğinde fırlatılır."""

    def __init__(self, eksikler: list[str]) -> None:
        self.eksikler = list(eksikler)
        super().__init__(f"Eksik veya boş video klipleri: {', '.join(self.eksikler)}")


def _md_hucre(metin: str) -> str:
    return metin.replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip()


def flow_listesi(depo: GazelDeposu, plan: SahnePlani) -> Path:
    depo.dizin.mkdir(parents=True, exist_ok=True)
    satirlar = [
        f"# Flow Video Üretim Listesi — {plan.gazel_id}",
        "",
        "Her satır için ilgili kareyi Flow'da **kareden videoya (Image to Video)** "
        "moduna yükle, `video_prompt` metnini yapıştır (16:9), indirilen klibi "
        "belirtilen adla `klipler/` klasörüne kaydet.",
        "",
        "| cekim_id | kare_dosyasi | sure_sn | video_prompt | kaydedilecek_ad |",
        "| --- | --- | --- | --- | --- |",
    ]
    for c in plan.cekimler:
        satirlar.append(
            f"| {c.id} | `kareler/{c.id}.png` | {c.sure_sn} | "
            f"{_md_hucre(c.video_prompt)} | `klipler/{c.id}.mp4` |"
        )
    yol = depo.dizin / "flow_listesi.md"
    yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    return yol


def eksik_klipler(depo: GazelDeposu, plan: SahnePlani) -> list[str]:
    klipler_dizini = depo.dizin / "klipler"
    tam_harita: dict[str, Path] = {}
    kucuk_harita: dict[str, Path] = {}
    if klipler_dizini.is_dir():
        for p in klipler_dizini.iterdir():
            if p.is_file():
                tam_harita[p.name] = p
                kucuk_harita.setdefault(p.name.lower(), p)

    eksikler: list[str] = []
    for c in plan.cekimler:
        hedef_ad = f"{c.id}.mp4"
        hedef_yol = klipler_dizini / hedef_ad
        if hedef_ad in tam_harita:
            secilen = tam_harita[hedef_ad]
        else:
            secilen = kucuk_harita.get(hedef_ad.lower())
            if secilen is None:
                eksikler.append(c.id)
                continue
            if secilen.name != hedef_ad:
                secilen.rename(hedef_yol)
                secilen = hedef_yol
        if not secilen.exists() or secilen.stat().st_size == 0:
            eksikler.append(c.id)
    return eksikler


def klipleri_denetle(depo: GazelDeposu, plan: SahnePlani) -> None:
    eksikler = eksik_klipler(depo, plan)
    if eksikler:
        raise KlipEksik(eksikler)
