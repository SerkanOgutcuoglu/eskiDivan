"""Gazel klasörü, JSON/YAML okuma-yazma ve işlem günlüğü."""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

import yaml
from pydantic import BaseModel

from divan.models import Gazel

T = TypeVar("T", bound=BaseModel)

KORUNAN: set[str] = {
    "serh_onayli.json",
    "sahne_onayli.json",
    "inceleme_serh.json",
    "inceleme_sahne.json",
}


class ZatenVar(Exception):
    """Korunan bir dosya üstüne yazılmak istendiğinde fırlatılır."""


class GazelDeposu:
    def __init__(self, kok: Path, gazel_id: str) -> None:
        self.kok = Path(kok)
        self.gazel_id = gazel_id
        self.dizin = self.kok / gazel_id

    def gazel(self) -> Gazel:
        yol = self.dizin / "gazel.yaml"
        ham = yaml.safe_load(yol.read_text(encoding="utf-8"))
        return Gazel.model_validate(ham)

    def yaz(
        self,
        ad: str,
        veri: BaseModel | list[BaseModel],
        ustune_yaz: bool = False,
    ) -> Path:
        self.dizin.mkdir(parents=True, exist_ok=True)
        yol = self.dizin / ad
        if ad in KORUNAN and yol.exists() and not ustune_yaz:
            raise ZatenVar(f"Korunan dosya zaten var: {yol}")
        if isinstance(veri, list):
            payload: Any = [oge.model_dump(mode="json") for oge in veri]
        else:
            payload = veri.model_dump(mode="json")
        yol.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return yol

    def oku(self, ad: str, sema: type[T]) -> T | None:
        yol = self.dizin / ad
        if not yol.exists():
            return None
        return sema.model_validate_json(yol.read_text(encoding="utf-8"))

    def oku_liste(self, ad: str, sema: type[T]) -> list[T] | None:
        yol = self.dizin / ad
        if not yol.exists():
            return None
        ham = json.loads(yol.read_text(encoding="utf-8"))
        return [sema.model_validate(oge) for oge in ham]

    def logla(self, adim: str, **alanlar: Any) -> None:
        self.dizin.mkdir(parents=True, exist_ok=True)
        kayit = {
            "zaman": datetime.now(timezone.utc).isoformat(),
            "adim": adim,
            **alanlar,
        }
        satir = json.dumps(kayit, ensure_ascii=False)
        with (self.dizin / "log.jsonl").open("a", encoding="utf-8") as f:
            f.write(satir + "\n")

    def kare_yolu(self, cekim_id: str) -> Path:
        alt = self.dizin / "kareler"
        alt.mkdir(parents=True, exist_ok=True)
        return alt / f"{cekim_id}.png"

    def klip_yolu(self, cekim_id: str) -> Path:
        alt = self.dizin / "klipler"
        alt.mkdir(parents=True, exist_ok=True)
        return alt / f"{cekim_id}.mp4"

    def karakter_yolu(self, karakter_id: str) -> Path:
        alt = self.dizin / "karakterler"
        alt.mkdir(parents=True, exist_ok=True)
        return alt / f"{karakter_id}.png"

    def cikti_dizini(self) -> Path:
        alt = self.dizin / "cikti"
        alt.mkdir(parents=True, exist_ok=True)
        return alt


def tum_gazeller(kok: Path) -> list[str]:
    kok = Path(kok)
    if not kok.exists():
        return []
    return sorted(
        d.name for d in kok.iterdir() if d.is_dir() and (d / "gazel.yaml").is_file()
    )
