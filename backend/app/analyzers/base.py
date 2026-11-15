"""Tipe dasar untuk analyzer.

Satu analyzer mengembalikan `AnalyzerResult` berisi daftar `Indicator`.
`category` dipakai scoring untuk memisahkan komponen rule vs intel:

- ``url``/``email``/``message`` -> dihitung sebagai **rule_score**
- ``intel``                    -> dihitung sebagai **intel_score**
- ``ml``                       -> (cadangan) indikator dari model, jarang dipakai
"""

from dataclasses import dataclass, field


@dataclass
class Indicator:
    """Satu alasan/indikator yang terpicu. `code` unik sesuai katalog 03_ARCHITECTURE.md."""

    code: str
    category: str  # url | email | message | intel | ml
    severity: str  # info | low | medium | high | critical
    weight: int
    title: str
    description: str
    evidence: str | None = None


@dataclass
class AnalyzerResult:
    """Hasil satu analyzer: kumpulan indikator (skor dihitung di scoring, bukan di sini)."""

    indicators: list[Indicator] = field(default_factory=list)

    def extend(self, other: "AnalyzerResult") -> None:
        self.indicators.extend(other.indicators)
