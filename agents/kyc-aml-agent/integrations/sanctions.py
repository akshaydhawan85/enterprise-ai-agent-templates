"""
KYC/AML Agent — Sanctions List Screening
Mock clients for OFAC SDN, EU, and UN sanctions lists with realistic response structures.
Uses fuzzy name matching to simulate real-world screening.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from difflib import SequenceMatcher
from typing import Any, Optional

from models.schemas import SanctionsListType, SanctionsMatch


# ── Mock Sanctions Data ─────────────────────────────────────────────────────
# Realistic sanctions entries for demonstration/testing

OFAC_SDN_ENTRIES: list[dict[str, Any]] = [
    {
        "entry_id": "OFAC-SDN-36922",
        "name": "MOHAMMAD REZA ZAHEDI",
        "entry_type": "individual",
        "program": "SDGT",
        "aliases": ["Abu Mahdi", "Reza Zahedi"],
        "country": "IR",
        "remarks": "Senior IRGC-QF commander. DOB 1960.",
        "listed_date": "2019-04-15",
    },
    {
        "entry_id": "OFAC-SDN-41553",
        "name": "VIKTOR BOUT",
        "entry_type": "individual",
        "program": "SDNTK",
        "aliases": ["Victor Anatoliyevich Bout", "Viktor Butt", "Victor But"],
        "country": "RU",
        "remarks": "International arms dealer.",
        "listed_date": "2004-06-09",
    },
    {
        "entry_id": "OFAC-SDN-47882",
        "name": "DAWOOD IBRAHIM KASKAR",
        "entry_type": "individual",
        "program": "SDGT",
        "aliases": ["Dawood Ibrahim", "Sheikh Dawood Hassan"],
        "country": "PK",
        "remarks": "Indian crime boss linked to terrorism.",
        "listed_date": "2003-10-16",
    },
    {
        "entry_id": "OFAC-SDN-55190",
        "name": "SINALOA CARTEL",
        "entry_type": "entity",
        "program": "SDNTK",
        "aliases": ["Cartel de Sinaloa", "CDS"],
        "country": "MX",
        "remarks": "Major drug trafficking organization.",
        "listed_date": "2012-02-17",
    },
    {
        "entry_id": "OFAC-SDN-60234",
        "name": "BANK MELLI IRAN",
        "entry_type": "entity",
        "program": "IRAN",
        "aliases": ["BMI", "National Bank of Iran"],
        "country": "IR",
        "remarks": "State-owned bank facilitating proliferation.",
        "listed_date": "2007-10-25",
    },
    {
        "entry_id": "OFAC-SDN-71092",
        "name": "ALEXANDER VINNIK",
        "entry_type": "individual",
        "program": "CYBER2",
        "aliases": ["Mr. Bitcoin", "WME"],
        "country": "RU",
        "remarks": "Cryptocurrency money laundering. BTC-e exchange operator.",
        "listed_date": "2020-12-10",
    },
    {
        "entry_id": "OFAC-SDN-80145",
        "name": "HEZBOLLAH",
        "entry_type": "entity",
        "program": "SDGT",
        "aliases": ["Hizballah", "Party of God", "Islamic Jihad Organization"],
        "country": "LB",
        "remarks": "Designated foreign terrorist organization.",
        "listed_date": "2001-10-31",
    },
    {
        "entry_id": "OFAC-SDN-83291",
        "name": "PETROLEO DE VENEZUELA S.A.",
        "entry_type": "entity",
        "program": "VENEZUELA",
        "aliases": ["PDVSA", "PdVSA"],
        "country": "VE",
        "remarks": "Venezuelan state-owned oil company.",
        "listed_date": "2019-01-28",
    },
]

EU_SANCTIONS_ENTRIES: list[dict[str, Any]] = [
    {
        "entry_id": "EU-2022-14882",
        "name": "VLADIMIR VLADIMIROVICH PUTIN",
        "entry_type": "individual",
        "program": "RUS",
        "aliases": ["V.V. Putin"],
        "country": "RU",
        "remarks": "President of the Russian Federation.",
        "listed_date": "2022-02-25",
    },
    {
        "entry_id": "EU-2022-14890",
        "name": "SERGEI VIKTOROVICH LAVROV",
        "entry_type": "individual",
        "program": "RUS",
        "aliases": ["Sergey Lavrov"],
        "country": "RU",
        "remarks": "Minister of Foreign Affairs of Russia.",
        "listed_date": "2022-02-25",
    },
    {
        "entry_id": "EU-2021-08341",
        "name": "WAGNER GROUP",
        "entry_type": "entity",
        "program": "RUS",
        "aliases": ["PMC Wagner", "Vagner"],
        "country": "RU",
        "remarks": "Private military company.",
        "listed_date": "2021-12-13",
    },
    {
        "entry_id": "EU-2023-21003",
        "name": "ALISHER BURKHANOVICH USMANOV",
        "entry_type": "individual",
        "program": "RUS",
        "aliases": ["Alisher Usmanov"],
        "country": "RU",
        "remarks": "Russian oligarch close to Kremlin.",
        "listed_date": "2022-02-28",
    },
]

UN_SANCTIONS_ENTRIES: list[dict[str, Any]] = [
    {
        "entry_id": "UN-SC-KPi-004",
        "name": "KIM JONG UN",
        "entry_type": "individual",
        "program": "DPRK",
        "aliases": ["Kim Jong-un", "Kim Chong-un"],
        "country": "KP",
        "remarks": "Supreme Leader of North Korea.",
        "listed_date": "2016-11-30",
    },
    {
        "entry_id": "UN-SC-QDi-001",
        "name": "AYMAN MUHAMMED RABI AL-ZAWAHIRI",
        "entry_type": "individual",
        "program": "AL-QAIDA",
        "aliases": ["Ayman al-Zawahiri", "The Doctor"],
        "country": "EG",
        "remarks": "Former Al-Qaeda leader.",
        "listed_date": "2001-01-25",
    },
    {
        "entry_id": "UN-SC-TAi-012",
        "name": "TALIBAN",
        "entry_type": "entity",
        "program": "TALIBAN",
        "aliases": ["Islamic Emirate of Afghanistan", "Taleban"],
        "country": "AF",
        "remarks": "De facto government of Afghanistan.",
        "listed_date": "1999-10-15",
    },
    {
        "entry_id": "UN-SC-KPe-008",
        "name": "KOREA MINING DEVELOPMENT TRADING CORPORATION",
        "entry_type": "entity",
        "program": "DPRK",
        "aliases": ["KOMID", "Changgwang Sinyong Corporation"],
        "country": "KP",
        "remarks": "DPRK primary arms dealer.",
        "listed_date": "2009-04-24",
    },
]


def _normalize_name(name: str) -> str:
    """Normalize a name for comparison: lowercase, remove punctuation, collapse whitespace."""
    name = name.lower().strip()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", " ", name)
    return name


def _fuzzy_match_score(query: str, target: str) -> float:
    """Calculate fuzzy match score between two names."""
    query_norm = _normalize_name(query)
    target_norm = _normalize_name(target)

    # Exact match
    if query_norm == target_norm:
        return 1.0

    # SequenceMatcher ratio
    ratio = SequenceMatcher(None, query_norm, target_norm).ratio()

    # Boost for substring match
    if query_norm in target_norm or target_norm in query_norm:
        ratio = max(ratio, 0.85)

    # Token-based matching (handles reordered names)
    query_tokens = set(query_norm.split())
    target_tokens = set(target_norm.split())
    if query_tokens and target_tokens:
        overlap = len(query_tokens & target_tokens)
        token_ratio = overlap / max(len(query_tokens), len(target_tokens))
        ratio = max(ratio, token_ratio * 0.95)

    # Names with extra middle names or patronymics ("Viktor Bout" vs "Viktor Anatoliyevich Bout"):
    # when every token of the shorter name appears in the longer one, treat it as a strong match.
    if query_tokens and target_tokens:
        shorter, longer = sorted((query_tokens, target_tokens), key=len)
        if len(shorter) >= 2 and shorter <= longer:
            ratio = max(ratio, 0.85)

    return round(ratio, 4)


def _search_list(
    entries: list[dict[str, Any]],
    list_type: SanctionsListType,
    query_name: str,
    threshold: float,
    country: Optional[str] = None,
) -> list[SanctionsMatch]:
    """Search a sanctions list for matches above threshold."""
    matches: list[SanctionsMatch] = []

    for entry in entries:
        # Check primary name
        best_score = _fuzzy_match_score(query_name, entry["name"])

        # Check aliases
        for alias in entry.get("aliases", []):
            alias_score = _fuzzy_match_score(query_name, alias)
            best_score = max(best_score, alias_score)

        # Country filter boost
        if country and entry.get("country") == country.upper():
            best_score = min(best_score + 0.05, 1.0)

        if best_score >= threshold:
            listed_date = None
            if entry.get("listed_date"):
                listed_date = date.fromisoformat(entry["listed_date"])

            matches.append(
                SanctionsMatch(
                    list_type=list_type,
                    list_entry_id=entry["entry_id"],
                    matched_name=entry["name"],
                    match_score=best_score,
                    entry_type=entry["entry_type"],
                    program=entry.get("program"),
                    aliases=entry.get("aliases", []),
                    country=entry.get("country"),
                    remarks=entry.get("remarks"),
                    listed_date=listed_date,
                    source_url=f"https://sanctionssearch.example.com/details/{entry['entry_id']}",
                )
            )

    return sorted(matches, key=lambda m: m.match_score, reverse=True)


class SanctionsClient:
    """Client for searching sanctions lists (OFAC SDN, EU, UN)."""

    def __init__(self, threshold: float = 0.85):
        self.threshold = threshold

    async def search_ofac(
        self, name: str, country: Optional[str] = None
    ) -> list[SanctionsMatch]:
        """Search OFAC SDN list."""
        return _search_list(
            OFAC_SDN_ENTRIES, SanctionsListType.OFAC_SDN, name, self.threshold, country
        )

    async def search_eu(
        self, name: str, country: Optional[str] = None
    ) -> list[SanctionsMatch]:
        """Search EU consolidated sanctions list."""
        return _search_list(
            EU_SANCTIONS_ENTRIES, SanctionsListType.EU_SANCTIONS, name, self.threshold, country
        )

    async def search_un(
        self, name: str, country: Optional[str] = None
    ) -> list[SanctionsMatch]:
        """Search UN Security Council sanctions list."""
        return _search_list(
            UN_SANCTIONS_ENTRIES, SanctionsListType.UN_SANCTIONS, name, self.threshold, country
        )

    async def search_all(
        self, name: str, country: Optional[str] = None
    ) -> list[SanctionsMatch]:
        """Search all sanctions lists and return consolidated results."""
        all_matches: list[SanctionsMatch] = []

        ofac_results = await self.search_ofac(name, country)
        eu_results = await self.search_eu(name, country)
        un_results = await self.search_un(name, country)

        all_matches.extend(ofac_results)
        all_matches.extend(eu_results)
        all_matches.extend(un_results)

        return sorted(all_matches, key=lambda m: m.match_score, reverse=True)

    async def get_entry_details(
        self, list_type: SanctionsListType, entry_id: str
    ) -> Optional[dict[str, Any]]:
        """Get detailed information about a specific sanctions entry."""
        entries_map = {
            SanctionsListType.OFAC_SDN: OFAC_SDN_ENTRIES,
            SanctionsListType.EU_SANCTIONS: EU_SANCTIONS_ENTRIES,
            SanctionsListType.UN_SANCTIONS: UN_SANCTIONS_ENTRIES,
        }
        entries = entries_map.get(list_type, [])
        for entry in entries:
            if entry["entry_id"] == entry_id:
                return entry
        return None
