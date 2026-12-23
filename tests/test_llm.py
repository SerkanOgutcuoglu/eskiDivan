from pathlib import Path
from types import SimpleNamespace

import pytest

from divan.llm import GeminiLLM, UretimHatasi
from divan.models import KelimeAnlam
from tests.fakes import FakeLLM


class _SahteModels:
    def __init__(self, yanitlar: list):
        self._yanitlar = list(yanitlar)
        self.cagrilanlar: list[dict] = []

    def generate_content(self, **kwargs):
        self.cagrilanlar.append(kwargs)
        siradaki = self._yanitlar.pop(0)
        if isinstance(siradaki, Exception):
            raise siradaki
        return siradaki


def _gemini_sahte_ile(yanitlar: list, deneme: int = 3) -> tuple[GeminiLLM, _SahteModels]:
    sahte = _SahteModels(yanitlar)
    llm = GeminiLLM(api_key="test-key", deneme=deneme)
    llm._client = SimpleNamespace(models=sahte)
    return llm, sahte


def test_gecersiz_json_sonra_gecerli_yanit_tekrar_dener(monkeypatch):
    monkeypatch.setattr("divan.llm.time.sleep", lambda _: None)
    llm, sahte = _gemini_sahte_ile(
        [
            SimpleNamespace(text="{bozuk json"),
            SimpleNamespace(text='{"kelime": "eşk", "anlam": "gözyaşı"}'),
        ]
    )
    sonuc = llm.json_uret("şerh yap", KelimeAnlam, oge_id="b01")
    assert sonuc == KelimeAnlam(kelime="eşk", anlam="gözyaşı")
    assert len(sahte.cagrilanlar) == 2


def test_hep_gecersizse_uretim_hatasi_oge_id_ile(monkeypatch):
    beklemeler: list[float] = []
    monkeypatch.setattr("divan.llm.time.sleep", beklemeler.append)
    llm, sahte = _gemini_sahte_ile(
        [
            SimpleNamespace(text="{bozuk"),
            SimpleNamespace(text="{hala bozuk"),
            SimpleNamespace(text="yine bozuk"),
        ],
        deneme=3,
    )
    with pytest.raises(UretimHatasi) as exc:
        llm.json_uret("şerh yap", KelimeAnlam, oge_id="b03")
    assert "b03" in str(exc.value)
    assert len(sahte.cagrilanlar) == 3
    assert beklemeler == [1, 2]


def test_bos_yanit_guvenlik_engeli_hata_sayilir(monkeypatch):
    monkeypatch.setattr("divan.llm.time.sleep", lambda _: None)
    llm, sahte = _gemini_sahte_ile(
        [
            SimpleNamespace(text=None),
            SimpleNamespace(text=""),
            SimpleNamespace(text='{"kelime": "od", "anlam": "ateş"}'),
        ]
    )
    sonuc = llm.json_uret("şerh", KelimeAnlam, oge_id="b02")
    assert sonuc.kelime == "od"
    assert len(sahte.cagrilanlar) == 3


def test_gorsel_uret_referans_ve_hata(monkeypatch, tmp_path: Path):
    monkeypatch.setattr("divan.llm.time.sleep", lambda _: None)
    ref = tmp_path / "karakter.png"
    ref.write_bytes(b"\x89PNG\r\n\x1a\n")

    bos_yanit = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[]))])
    gorsel_parca = SimpleNamespace(
        inline_data=SimpleNamespace(data=b"sahte-png-bayt", mime_type="image/png")
    )
    dolu_yanit = SimpleNamespace(
        candidates=[SimpleNamespace(content=SimpleNamespace(parts=[gorsel_parca]))]
    )

    llm, sahte = _gemini_sahte_ile([bos_yanit, dolu_yanit])
    bayt = llm.gorsel_uret("Ottoman courtyard", [ref], oge_id="b01-c1")
    assert bayt == b"sahte-png-bayt"
    assert len(sahte.cagrilanlar) == 2

    llm_hata, _ = _gemini_sahte_ile([bos_yanit, bos_yanit], deneme=2)
    with pytest.raises(UretimHatasi) as exc:
        llm_hata.gorsel_uret("prompt", [], oge_id="b01-c2")
    assert "b01-c2" in str(exc.value)


def test_fake_llm_sirali_yanit_verir(tmp_path: Path):
    fake = FakeLLM(
        yanitlar=[
            '{"kelime": "eşk", "anlam": "gözyaşı"}',
            UretimHatasi("test"),
        ]
    )
    assert fake.metin_modeli == "fake-metin"
    ilk = fake.json_uret("p1", KelimeAnlam, oge_id="b01")
    assert ilk.kelime == "eşk"
    with pytest.raises(UretimHatasi):
        fake.json_uret("p2", KelimeAnlam, oge_id="b02")
    assert fake.cagrilar == [("json", "p1"), ("json", "p2")]
    ref = tmp_path / "r.png"
    assert fake.gorsel_uret("img", [ref], oge_id="b01-c1").startswith(b"\x89PNG")
    assert fake.gorsel_cagrilar == [("img", [ref])]
