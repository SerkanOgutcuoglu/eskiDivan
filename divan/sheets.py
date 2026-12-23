"""Google Sheets yapıştırıcısı (yalnızca Colab ortamında kullanılır)."""

from typing import Any

_KORUNAN_SUTUN_BASLIKLARI = {"onay", "duzeltme", "puan_1_5", "not"}


def _istemci() -> Any:
    import google.auth
    import gspread
    from google.colab import auth

    auth.authenticate_user()
    kimlik, _ = google.auth.default()
    return gspread.authorize(kimlik)


def _hoca_girisi_var(mevcut: list[list[str]]) -> bool:
    if len(mevcut) < 2:
        return False
    baslik = [h.strip().lower() for h in mevcut[0]]
    indeksler = [
        i for i, ad in enumerate(baslik) if ad in _KORUNAN_SUTUN_BASLIKLARI
    ]
    if not indeksler:
        indeksler = [3, 4]
    for satir in mevcut[1:]:
        for idx in indeksler:
            if idx < len(satir) and satir[idx].strip():
                return True
    return False


def tabloya_yaz(
    sheet_url: str,
    sekme: str,
    satirlar: list[list[str]],
    ustune_yaz: bool = False,
) -> None:
    import gspread

    gc = _istemci()
    kitap = gc.open_by_url(sheet_url)
    try:
        ws = kitap.worksheet(sekme)
    except gspread.WorksheetNotFound:
        satir_sayisi = max(len(satirlar) + 5, 20)
        sutun_sayisi = max((len(s) for s in satirlar), default=5)
        ws = kitap.add_worksheet(title=sekme, rows=satir_sayisi, cols=sutun_sayisi)
    else:
        if not ustune_yaz and _hoca_girisi_var(ws.get_all_values()):
            raise RuntimeError(
                f"'{sekme}' sekmesinde hoca girişi var; üstüne yazmak için "
                "ustune_yaz=True verin veya mevcut satırları birleştirin."
            )
        ws.clear()

    if satirlar:
        ws.update(range_name="A1", values=satirlar)


def tablodan_oku(sheet_url: str, sekme: str) -> list[list[str]]:
    gc = _istemci()
    kitap = gc.open_by_url(sheet_url)
    ws = kitap.worksheet(sekme)
    return ws.get_all_values()
