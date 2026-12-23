"""Projenin pydantic veri modelleri."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from divan.config import CEKIM_MAX_SN, CEKIM_MIN_SN


class Beyit(BaseModel):
    id: str = Field(pattern=r"^b\d{2}$")
    misra1: str
    misra2: str


class Gazel(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]+$")
    sair: str
    baslik: str
    donem: str
    kaynak: str
    beyitler: list[Beyit] = Field(min_length=1)

    @model_validator(mode="after")
    def _benzersiz_beyit_idleri(self) -> "Gazel":
        gorulen: set[str] = set()
        for beyit in self.beyitler:
            if beyit.id in gorulen:
                raise ValueError(f"Yinelenen beyit id: {beyit.id}")
            gorulen.add(beyit.id)
        return self


class KelimeAnlam(BaseModel):
    kelime: str
    anlam: str


class Mecaz(BaseModel):
    ifade: str
    tur: str
    kastedilen: str


class Serh(BaseModel):
    beyit_id: str = Field(pattern=r"^b\d{2}$")
    kelimeler: list[KelimeAnlam]
    mecazlar: list[Mecaz]
    duz_anlam: str
    kastedilen_anlam: str
    katman: Literal["asik", "tasavvufi", "felsefi", "karma"]
    aciklama: str = Field(max_length=220)


class GazelSerhi(BaseModel):
    gazel_id: str
    tema: str
    serhler: list[Serh]
    model: str = ""
    prompt_surumu: str = ""
    mod: Literal["zero-shot", "few-shot"] = "zero-shot"


class StilKarti(BaseModel):
    donem: str
    mekan: str
    kostum: str
    isik: str
    renk_paleti: str
    kamera_dili: str
    yasaklar: list[str]


class KarakterKarti(BaseModel):
    id: str
    ad: str
    tarif: str


class Cekim(BaseModel):
    id: str = Field(pattern=r"^b\d{2}-c\d$")
    beyit_id: str = Field(pattern=r"^b\d{2}$")
    sure_sn: float = Field(ge=CEKIM_MIN_SN, le=CEKIM_MAX_SN)
    gorunen: str
    kamera: str
    mecaz_gosterimi: str
    gosterim: Literal["sembolik", "birebir"]
    politika_gerekcesi: str
    karakterler: list[str]
    kare_prompt: str
    video_prompt: str


class AltyaziBlogu(BaseModel):
    beyit_id: str = Field(pattern=r"^b\d{2}$")
    tur: Literal["beyit", "aciklama"]
    metin: str
    sure_sn: float


class SahnePlani(BaseModel):
    gazel_id: str
    stil: StilKarti
    karakterler: list[KarakterKarti]
    cekimler: list[Cekim]
    altyazilar: list[AltyaziBlogu] = Field(default_factory=list)
    model: str = ""
    prompt_surumu: str = ""


class InceKayit(BaseModel):
    oge_id: str
    onay: bool | None
    duzeltme: str = ""


class InceTuru(BaseModel):
    tur: int = Field(ge=1)
    kayitlar: list[InceKayit]
