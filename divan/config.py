"""Sabitler ve model ayarları."""

import os

METIN_MODELI: str = os.environ.get("DIVAN_METIN_MODELI", "gemini-2.5-pro")
GORSEL_MODELI: str = os.environ.get("DIVAN_GORSEL_MODELI", "gemini-2.5-flash-image")

OKUMA_HIZI: int = 14
MIN_OKUMA_SN: float = 3.0
CEKIM_MIN_SN: float = 2.0
CEKIM_MAX_SN: float = 8.0

VIDEO_GENISLIK: int = 1920
VIDEO_YUKSEKLIK: int = 1080
FPS: int = 24
BEYIT_GECIS_SN: float = 0.5
