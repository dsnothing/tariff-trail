"""The interface every product-area pack must implement. LOCKED (see models.py).

A pack is one product area (e.g. knit clothing, Chapter 61). It contains:
- the facts it needs (FactSpecs), on top of the shared TEXTILE_FACTS if relevant
- its decision map (an ordered list of DecisionNodeSpecs)
- a pure-Python function per decision node
- a final step that turns the decisions into a 10-digit code using the
  official tariff table (never invented by an LLM)

Hard rules for pack authors:
1. Packs NEVER call an LLM or the network. They receive already-extracted
   facts. Language understanding happens once, in the engine's extractor,
   so every LLM output is logged with its sources in one place.
2. Every node function is deterministic for the same inputs (MODEL nodes may
   load a saved scorer, but must not train at run time).
3. Every DecisionResult must cite at least one LegalRef when method == RULE.
4. If a required fact is missing, return status NEEDS_INFO with answer
   "UNKNOWN" -- never guess.
5. If facts conflict (FactSet.conflicts touches a fact you use), return
   status CONFLICT -- never pick one side silently.
6. If the product is not in your area, scope_check returns OUT_OF_SCOPE with
   a reason. Refusing is a correct, tested behaviour.
"""

from __future__ import annotations

from typing import Callable, Protocol, runtime_checkable

from contracts.models import (
    DecisionNodeSpec,
    DecisionResult,
    FactSet,
    FactSpec,
)

# A node function gets the facts, the results of earlier nodes (by node_id),
# and the tariff table lookup helper. It returns exactly one DecisionResult.
NodeFn = Callable[[FactSet, dict[str, DecisionResult], "TariffTable"], DecisionResult]


class TariffRow(Protocol):
    # Canonical form via contracts.normalize_hts, e.g. "6109.10" or "6109.10.0012".
    # Unnumbered group-header rows in the USITC export (e.g. "Men's or boys':")
    # have htsno == "" and must be kept: they carry meaning for the 10-digit lines below them.
    htsno: str
    indent: int
    description: str
    general: str  # "General" duty column text, may be "" on parent rows
    units: list[str]


@runtime_checkable
class TariffTable(Protocol):
    """Read-only access to the official USITC HTS export (see data/README)."""

    edition: str

    def get(self, htsno: str) -> TariffRow | None: ...

    def children(self, htsno: str) -> list[TariffRow]: ...

    def effective_rate(self, htsno: str) -> str:
        """General-column rate for a code, inherited from the nearest parent row
        that has one (the HTS only prints rates on some rows)."""
        ...

    def lineage(self, htsno: str) -> list[str]:
        """Descriptions of every ancestor row, including unnumbered group headers,
        from the heading down to the line itself. Example for 6109.10.0012:
        ["T-shirts, singlets, tank tops ...", "Of cotton", "Men's or boys':",
         "Other T-shirts:", "Men's (338)"]"""
        ...


@runtime_checkable
class Pack(Protocol):
    pack_id: str  # e.g. "apparel_knit_61"
    title: str  # plain-language name, e.g. "Knitted or crocheted clothing (HTSUS Chapter 61)"
    chapters: list[str]  # e.g. ["61"]

    def fact_specs(self) -> list[FactSpec]:
        """Facts this pack needs. Include contracts.models.TEXTILE_FACTS for clothing."""
        ...

    def decision_map(self) -> list[DecisionNodeSpec]:
        """Ordered decision nodes. The first node must be the scope check."""
        ...

    def node_functions(self) -> dict[str, NodeFn]:
        """node_id -> function. Must cover every node in decision_map()."""
        ...

    def final_code(
        self, facts: FactSet, decisions: dict[str, DecisionResult], table: TariffTable
    ) -> tuple[str | None, list[str]]:
        """Return (10-digit HTS code or None, plain-language reasons).
        The code MUST exist in the table as a 10-digit statistical line."""
        ...
