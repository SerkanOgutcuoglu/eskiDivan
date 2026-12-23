"""Testler için sahte LLM."""

import base64
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

PNG_1x1: bytes = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


class FakeLLM:
    def __init__(
        self,
        yanitlar: list[str | Exception] | None = None,
        gorsel: bytes = PNG_1x1,
        gorsel_yanitlar: list[bytes | Exception] | None = None,
    ) -> None:
        self.metin_modeli = "fake-metin"
        self.gorsel_modeli = "fake-gorsel"
        self._yanitlar: list[str | Exception] = list(yanitlar or [])
        self._gorsel = gorsel
        self._gorsel_yanitlar: list[bytes | Exception] = list(gorsel_yanitlar or [])
        self.cagrilar: list[tuple[str, str]] = []
        self.gorsel_cagrilar: list[tuple[str, list[Path]]] = []

    def json_uret(self, prompt: str, sema: type[T], oge_id: str = "") -> T:
        self.cagrilar.append(("json", prompt))
        if not self._yanitlar:
            raise AssertionError(f"FakeLLM için beklenen JSON yanıt kalmadı ({oge_id})")
        siradaki = self._yanitlar.pop(0)
        if isinstance(siradaki, Exception):
            raise siradaki
        return sema.model_validate_json(siradaki)

    def gorsel_uret(
        self, prompt: str, referanslar: list[Path], oge_id: str = ""
    ) -> bytes:
        self.cagrilar.append(("gorsel", prompt))
        self.gorsel_cagrilar.append((prompt, list(referanslar)))
        if self._gorsel_yanitlar:
            siradaki = self._gorsel_yanitlar.pop(0)
            if isinstance(siradaki, Exception):
                raise siradaki
            return siradaki
        return self._gorsel
