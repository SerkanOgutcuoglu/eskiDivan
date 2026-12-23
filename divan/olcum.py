"""Düzeltme oranları, taban doğruluk tablosu ve değerlendirme materyali."""

import csv
import html
import json
from pathlib import Path

from divan.models import GazelSerhi, InceTuru, Serh
from divan.store import GazelDeposu, tum_gazeller

OZET_ALANLARI: list[str] = [
    "gazel_id",
    "beyit_sayisi",
    "serh_tur_sayisi",
    "ilk_turda_onaylanan_beyit",
    "duzeltilen_beyit",
    "duzeltme_orani",
    "sahne_tur_sayisi",
    "duzeltilen_cekim",
    "kare_uretim_sayisi",
    "kare_yeniden_uretim",
]


def _loglari_oku(depo: GazelDeposu) -> list[dict]:
    yol = depo.dizin / "log.jsonl"
    if not yol.exists():
        return []
    kayitlar: list[dict] = []
    for satir in yol.read_text(encoding="utf-8").splitlines():
        if satir.strip():
            kayitlar.append(json.loads(satir))
    return kayitlar


def inceleme_ozeti(depo: GazelDeposu) -> dict:
    gazel = depo.gazel()
    beyit_idleri = {b.id for b in gazel.beyitler}
    beyit_sayisi = len(gazel.beyitler)

    serh_turlari = depo.oku_liste("inceleme_serh.json", InceTuru) or []
    ilk_turda_onay = 0
    if serh_turlari:
        ilk_turda_onay = sum(
            1
            for k in serh_turlari[0].kayitlar
            if k.oge_id in beyit_idleri
            and k.onay is True
            and not k.duzeltme.strip()
        )

    duzeltilen_beyitler = {
        k.oge_id
        for tur in serh_turlari
        for k in tur.kayitlar
        if k.oge_id in beyit_idleri and (k.duzeltme.strip() or k.onay is False)
    }

    sahne_turlari = depo.oku_liste("inceleme_sahne.json", InceTuru) or []
    duzeltilen_cekimler = {
        k.oge_id
        for tur in sahne_turlari
        for k in tur.kayitlar
        if k.oge_id != "stil" and (k.duzeltme.strip() or k.onay is False)
    }

    loglar = _loglari_oku(depo)
    kare_loglari = [l for l in loglar if l.get("adim") == "kare"]
    kare_yeniden = sum(1 for l in kare_loglari if l.get("yeniden") is True)

    duzeltme_orani = (
        round(len(duzeltilen_beyitler) / beyit_sayisi, 4) if beyit_sayisi else 0.0
    )

    return {
        "gazel_id": depo.gazel_id,
        "beyit_sayisi": beyit_sayisi,
        "serh_tur_sayisi": len(serh_turlari),
        "ilk_turda_onaylanan_beyit": ilk_turda_onay,
        "duzeltilen_beyit": len(duzeltilen_beyitler),
        "duzeltme_orani": duzeltme_orani,
        "sahne_tur_sayisi": len(sahne_turlari),
        "duzeltilen_cekim": len(duzeltilen_cekimler),
        "kare_uretim_sayisi": len(kare_loglari),
        "kare_yeniden_uretim": kare_yeniden,
    }


def genel_ozet(kok: Path) -> list[dict]:
    return [inceleme_ozeti(GazelDeposu(kok, gid)) for gid in tum_gazeller(kok)]


def ozet_csv(kok: Path, cikti: Path) -> Path:
    cikti = Path(cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    satirlar = genel_ozet(kok)
    with cikti.open("w", encoding="utf-8", newline="") as f:
        yazici = csv.DictWriter(f, fieldnames=OZET_ALANLARI)
        yazici.writeheader()
        yazici.writerows(satirlar)
    return cikti


def _serh_ozet_metin(serh: Serh | None) -> str:
    if serh is None:
        return ""
    return (
        f"Düz anlam: {serh.duz_anlam}\n"
        f"Kastedilen anlam ({serh.katman}): {serh.kastedilen_anlam}\n"
        f"Açıklama: {serh.aciklama}"
    )


def taban_puanlama_tablosu(kok: Path) -> list[list[str]]:
    tablo: list[list[str]] = [
        [
            "gazel_id",
            "beyit_id",
            "beyit",
            "ham_serh",
            "onayli_serh",
            "puan_1_5",
            "not",
        ]
    ]
    for gid in tum_gazeller(kok):
        depo = GazelDeposu(kok, gid)
        ham = depo.oku("serh_zeroshot.json", GazelSerhi)
        onayli = depo.oku("serh_onayli.json", GazelSerhi)
        if ham is None and onayli is None:
            continue
        gazel = depo.gazel()
        ham_harita = {s.beyit_id: s for s in ham.serhler} if ham else {}
        onayli_harita = {s.beyit_id: s for s in onayli.serhler} if onayli else {}
        for b in gazel.beyitler:
            tablo.append(
                [
                    gid,
                    b.id,
                    f"{b.misra1}\n{b.misra2}",
                    _serh_ozet_metin(ham_harita.get(b.id)),
                    _serh_ozet_metin(onayli_harita.get(b.id)),
                    "",
                    "",
                ]
            )
    return tablo


def degerlendirme_materyali(depo: GazelDeposu, cikti: Path) -> list[Path]:
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    gazel = depo.gazel()
    serhi = depo.oku("serh_onayli.json", GazelSerhi) or depo.oku(
        "serh.json", GazelSerhi
    )

    sozluk: list[tuple[str, str]] = []
    gorulen_kelime: set[str] = set()
    if serhi is not None:
        for s in serhi.serhler:
            for k in s.kelimeler:
                anahtar = k.kelime.strip().lower()
                if anahtar and anahtar not in gorulen_kelime:
                    gorulen_kelime.add(anahtar)
                    sozluk.append((k.kelime, k.anlam))

    beyit_html = "\n".join(
        f'<div class="beyit"><span class="no">{html.escape(b.id)}</span>'
        f"<p>{html.escape(b.misra1)}<br>{html.escape(b.misra2)}</p></div>"
        for b in gazel.beyitler
    )
    sozluk_html = ""
    if sozluk:
        satirlar_html = "\n".join(
            f"<tr><td>{html.escape(k)}</td><td>{html.escape(a)}</td></tr>"
            for k, a in sozluk
        )
        sozluk_html = (
            "<h2>Kelime Sözlüğü</h2>\n"
            f"<table><thead><tr><th>Kelime</th><th>Anlam</th></tr></thead>"
            f"<tbody>{satirlar_html}</tbody></table>"
        )

    sayfa = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>{html.escape(gazel.baslik)} — {html.escape(gazel.sair)}</title>
<style>
  body {{ font-family: Georgia, "Noto Serif", serif; max-width: 720px; margin: 2rem auto; line-height: 1.7; color: #111; }}
  h1 {{ margin-bottom: 0.2rem; }}
  .ustbilgi {{ color: #555; margin-bottom: 1.5rem; }}
  .beyit {{ margin-bottom: 1rem; }}
  .no {{ font-size: 0.85rem; color: #666; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 0.5rem; }}
  th, td {{ border: 1px solid #ccc; padding: 0.4rem 0.6rem; text-align: left; }}
</style>
</head>
<body>
<h1>{html.escape(gazel.baslik)}</h1>
<div class="ustbilgi">{html.escape(gazel.sair)} · {html.escape(gazel.donem)}</div>
{beyit_html}
{sozluk_html}
</body>
</html>
"""
    metin_yolu = cikti / "metin_sayfasi.html"
    metin_yolu.write_text(sayfa, encoding="utf-8")

    puanlama_yolu = cikti / "puanlama.csv"
    with puanlama_yolu.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(
            ["katilimci_id", "grup", "soru_no", "cevap", "puan"]
        )

    anlam_yolu = cikti / "anlam_dogrulugu.csv"
    with anlam_yolu.open("w", encoding="utf-8", newline="") as f:
        yazici = csv.writer(f)
        yazici.writerow(["degerlendirici", "gazel_id", "beyit_id", "puan_1_5", "not"])
        for b in gazel.beyitler:
            yazici.writerow(["", gazel.id, b.id, "", ""])

    return [metin_yolu, puanlama_yolu, anlam_yolu]
