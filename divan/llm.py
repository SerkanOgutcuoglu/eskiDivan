"""Gemini LLM katmanı ve protokolü."""

import base64
import mimetypes
import os
import time
from pathlib import Path
from typing import Protocol, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from divan import config

T = TypeVar("T", bound=BaseModel)


class UretimHatasi(Exception):
    """Model geçerli çıktı üretemediğinde fırlatılır."""


class LLM(Protocol):
    metin_modeli: str
    gorsel_modeli: str

    def json_uret(self, prompt: str, sema: type[T], oge_id: str = "") -> T: ...

    def gorsel_uret(
        self, prompt: str, referanslar: list[Path], oge_id: str = ""
    ) -> bytes: ...


class GeminiLLM:
    def __init__(
        self,
        api_key: str | None = None,
        metin_modeli: str = config.METIN_MODELI,
        gorsel_modeli: str = config.GORSEL_MODELI,
        deneme: int = 3,
    ) -> None:
        self.metin_modeli = metin_modeli
        self.gorsel_modeli = gorsel_modeli
        self.deneme = max(1, deneme)
        anahtar = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY")
        self._client = genai.Client(api_key=anahtar)

    def _tekrar_dene(self, oge_id: str, islem):
        son_hata: Exception | None = None
        for i in range(self.deneme):
            try:
                return islem()
            except Exception as exc:  # noqa: BLE001
                son_hata = exc
                if i < self.deneme - 1:
                    time.sleep(2**i)
        etiket = f"[{oge_id}] " if oge_id else ""
        raise UretimHatasi(
            f"{etiket}{self.deneme} denemede geçerli çıktı alınamadı: {son_hata}"
        ) from son_hata

    def json_uret(self, prompt: str, sema: type[T], oge_id: str = "") -> T:
        def _cagir() -> T:
            yanit = self._client.models.generate_content(
                model=self.metin_modeli,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=sema,
                ),
            )
            metin = getattr(yanit, "text", None)
            if not metin or not metin.strip():
                raise ValueError("Boş yanıt (olası güvenlik filtresi)")
            return sema.model_validate_json(metin)

        return self._tekrar_dene(oge_id, _cagir)

    def gorsel_uret(
        self, prompt: str, referanslar: list[Path], oge_id: str = ""
    ) -> bytes:
        parcalar: list = [prompt]
        for ref in referanslar:
            mime, _ = mimetypes.guess_type(str(ref))
            parcalar.append(
                types.Part.from_bytes(
                    data=Path(ref).read_bytes(),
                    mime_type=mime or "image/png",
                )
            )

        def _cagir() -> bytes:
            yanit = self._client.models.generate_content(
                model=self.gorsel_modeli,
                contents=parcalar,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio="16:9"),
                ),
            )
            for aday in getattr(yanit, "candidates", None) or []:
                icerik = getattr(aday, "content", None)
                for parca in getattr(icerik, "parts", None) or []:
                    inline = getattr(parca, "inline_data", None)
                    veri = getattr(inline, "data", None) if inline else None
                    if isinstance(veri, bytes) and veri:
                        return veri
                    if isinstance(veri, str) and veri:
                        return base64.b64decode(veri)
            raise ValueError("Görsel üretilmedi (olası güvenlik filtresi)")

        return self._tekrar_dene(oge_id, _cagir)
