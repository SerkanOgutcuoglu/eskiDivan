"""Google Sheets yapıştırıcısı (yalnızca Colab ortamında kullanılır)."""

from typing import Any


def _istemci() -> Any:
    import google.auth
    import gspread
    from google.colab import auth

    auth.authenticate_user()
    kimlik, _ = google.auth.default()
    return gspread.authorize(kimlik)


def tabloya_yaz(sheet_url: str, sekme: str, satirlar: list[list[str]]) -> None:
    gc = _istemci()
    kitap = gc.open_by_url(sheet_url)
    try:
        ws = kitap.worksheet(sekme)
        ws.clear()
    except Exception:  # noqa: BLE001
        satir_sayisi = max(len(satirlar) + 5, 20)
        sutun_sayisi = max((len(s) for s in satirlar), default=5)
        ws = kitap.add_worksheet(title=sekme, rows=satir_sayisi, cols=sutun_sayisi)
    if satirlar:
        ws.update(range_name="A1", values=satirlar)


def tablodan_oku(sheet_url: str, sekme: str) -> list[list[str]]:
    gc = _istemci()
    kitap = gc.open_by_url(sheet_url)
    ws = kitap.worksheet(sekme)
    return ws.get_all_values()
