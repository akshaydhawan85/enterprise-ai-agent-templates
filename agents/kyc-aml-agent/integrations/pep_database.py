"""
KYC/AML Agent — Politically Exposed Persons (PEP) Database
Mock PEP database with realistic entries for heads of state, ministers, legislators, etc.
"""

from __future__ import annotations

import re
import uuid
from datetime import date
from difflib import SequenceMatcher
from typing import Any, Optional

from models.schemas import PEPMatch


# ── Mock PEP Database ───────────────────────────────────────────────────────

PEP_ENTRIES: list[dict[str, Any]] = [
    {
        "pep_id": "PEP-US-001",
        "name": "JOSEPH ROBINETTE BIDEN JR",
        "position": "President of the United States",
        "country": "US",
        "level": "head_of_state",
        "status": "active",
        "start_date": "2021-01-20",
        "associates": ["Antony Blinken", "Janet Yellen", "Lloyd Austin"],
        "family_members": ["Jill Biden", "Hunter Biden", "Ashley Biden"],
        "aliases": ["Joe Biden", "Joseph Biden"],
    },
    {
        "pep_id": "PEP-UK-001",
        "name": "KEIR STARMER",
        "position": "Prime Minister of the United Kingdom",
        "country": "GB",
        "level": "head_of_state",
        "status": "active",
        "start_date": "2024-07-05",
        "associates": ["Rachel Reeves", "David Lammy"],
        "family_members": ["Victoria Starmer"],
        "aliases": ["Sir Keir Starmer"],
    },
    {
        "pep_id": "PEP-RU-001",
        "name": "VLADIMIR VLADIMIROVICH PUTIN",
        "position": "President of the Russian Federation",
        "country": "RU",
        "level": "head_of_state",
        "status": "active",
        "start_date": "2012-05-07",
        "associates": ["Sergei Lavrov", "Nikolai Patrushev", "Dmitry Medvedev"],
        "family_members": ["Katerina Tikhonova", "Maria Vorontsova"],
        "aliases": ["V.V. Putin", "Vladimir Putin"],
    },
    {
        "pep_id": "PEP-CN-001",
        "name": "XI JINPING",
        "position": "President of the People's Republic of China",
        "country": "CN",
        "level": "head_of_state",
        "status": "active",
        "start_date": "2013-03-14",
        "associates": ["Li Qiang", "Wang Yi"],
        "family_members": ["Peng Liyuan", "Xi Mingze"],
        "aliases": ["Xi Jin Ping"],
    },
    {
        "pep_id": "PEP-NG-001",
        "name": "BOLA AHMED TINUBU",
        "position": "President of Nigeria",
        "country": "NG",
        "level": "head_of_state",
        "status": "active",
        "start_date": "2023-05-29",
        "associates": ["Kashim Shettima"],
        "family_members": ["Oluremi Tinubu"],
        "aliases": ["Bola Tinubu", "Jagaban"],
    },
    {
        "pep_id": "PEP-DE-002",
        "name": "CHRISTIAN LINDNER",
        "position": "Former Federal Minister of Finance",
        "country": "DE",
        "level": "minister",
        "status": "former",
        "start_date": "2021-12-08",
        "end_date": "2024-11-06",
        "associates": ["Olaf Scholz"],
        "family_members": ["Franca Lehfeldt"],
        "aliases": [],
    },
    {
        "pep_id": "PEP-BR-001",
        "name": "LUIZ INACIO LULA DA SILVA",
        "position": "President of Brazil",
        "country": "BR",
        "level": "head_of_state",
        "status": "active",
        "start_date": "2023-01-01",
        "associates": ["Fernando Haddad", "Geraldo Alckmin"],
        "family_members": ["Rosangela da Silva"],
        "aliases": ["Lula", "Lula da Silva"],
    },
    {
        "pep_id": "PEP-SA-001",
        "name": "MOHAMMED BIN SALMAN AL SAUD",
        "position": "Crown Prince of Saudi Arabia",
        "country": "SA",
        "level": "head_of_state",
        "status": "active",
        "start_date": "2017-06-21",
        "associates": ["Khalid bin Salman"],
        "family_members": ["King Salman bin Abdulaziz"],
        "aliases": ["MBS", "Mohammed bin Salman"],
    },
    {
        "pep_id": "PEP-KE-003",
        "name": "GIDEON MOI",
        "position": "Senator of Baringo County",
        "country": "KE",
        "level": "legislator",
        "status": "active",
        "start_date": "2013-03-04",
        "associates": ["Raila Odinga"],
        "family_members": ["Daniel arap Moi"],
        "aliases": [],
    },
    {
        "pep_id": "PEP-MX-002",
        "name": "GENARO GARCIA LUNA",
        "position": "Former Secretary of Public Security",
        "country": "MX",
        "level": "minister",
        "status": "former",
        "start_date": "2006-12-01",
        "end_date": "2012-11-30",
        "associates": ["Felipe Calderon"],
        "family_members": [],
        "aliases": ["Genaro Luna"],
    },
    {
        "pep_id": "PEP-MY-001",
        "name": "NAJIB RAZAK",
        "position": "Former Prime Minister of Malaysia",
        "country": "MY",
        "level": "head_of_state",
        "status": "former",
        "start_date": "2009-04-03",
        "end_date": "2018-05-10",
        "associates": ["Jho Low"],
        "family_members": ["Rosmah Mansor"],
        "aliases": ["Najib Tun Razak", "Mohammad Najib bin Abdul Razak"],
    },
    {
        "pep_id": "PEP-UA-002",
        "name": "VIKTOR YANUKOVYCH",
        "position": "Former President of Ukraine",
        "country": "UA",
        "level": "head_of_state",
        "status": "former",
        "start_date": "2010-02-25",
        "end_date": "2014-02-22",
        "associates": ["Paul Manafort"],
        "family_members": ["Oleksandr Yanukovych"],
        "aliases": ["Yanukovich"],
    },
]


def _normalize_name(name: str) -> str:
    """Normalize a name for comparison."""
    name = name.lower().strip()
    name = re.sub(r"[^\w\s]", "", name)
    name = re.sub(r"\s+", " ", name)
    return name


def _fuzzy_match_score(query: str, target: str) -> float:
    """Calculate fuzzy match score between two names."""
    query_norm = _normalize_name(query)
    target_norm = _normalize_name(target)

    if query_norm == target_norm:
        return 1.0

    ratio = SequenceMatcher(None, query_norm, target_norm).ratio()

    if query_norm in target_norm or target_norm in query_norm:
        ratio = max(ratio, 0.85)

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


class PEPClient:
    """Client for searching Politically Exposed Persons database."""

    def __init__(self, threshold: float = 0.80):
        self.threshold = threshold

    async def search(
        self,
        name: str,
        country: Optional[str] = None,
        include_associates: bool = True,
        include_family: bool = True,
    ) -> list[PEPMatch]:
        """Search PEP database by name, optionally filtering by country."""
        matches: list[PEPMatch] = []

        for entry in PEP_ENTRIES:
            # Country filter
            if country and entry["country"] != country.upper():
                continue

            # Check primary name
            best_score = _fuzzy_match_score(name, entry["name"])

            # Check aliases
            for alias in entry.get("aliases", []):
                alias_score = _fuzzy_match_score(name, alias)
                best_score = max(best_score, alias_score)

            # Optionally check associates
            is_associate = False
            if include_associates:
                for associate in entry.get("associates", []):
                    assoc_score = _fuzzy_match_score(name, associate)
                    if assoc_score >= self.threshold:
                        is_associate = True
                        best_score = max(best_score, assoc_score * 0.9)

            # Optionally check family members
            is_family = False
            if include_family:
                for family_member in entry.get("family_members", []):
                    fam_score = _fuzzy_match_score(name, family_member)
                    if fam_score >= self.threshold:
                        is_family = True
                        best_score = max(best_score, fam_score * 0.9)

            if best_score >= self.threshold:
                start_date = None
                if entry.get("start_date"):
                    start_date = date.fromisoformat(entry["start_date"])
                end_date = None
                if entry.get("end_date"):
                    end_date = date.fromisoformat(entry["end_date"])

                matches.append(
                    PEPMatch(
                        pep_id=entry["pep_id"],
                        matched_name=entry["name"],
                        match_score=best_score,
                        position=entry["position"],
                        country=entry["country"],
                        level=entry["level"],
                        status=entry["status"],
                        start_date=start_date,
                        end_date=end_date,
                        associates=entry.get("associates", []),
                        family_members=entry.get("family_members", []),
                        source=f"https://pep-database.example.com/profile/{entry['pep_id']}",
                    )
                )

        return sorted(matches, key=lambda m: m.match_score, reverse=True)

    async def get_profile(self, pep_id: str) -> Optional[dict[str, Any]]:
        """Get detailed PEP profile by ID."""
        for entry in PEP_ENTRIES:
            if entry["pep_id"] == pep_id:
                return entry
        return None

    async def search_by_position(
        self, position_keyword: str, country: Optional[str] = None
    ) -> list[PEPMatch]:
        """Search PEP database by position keyword."""
        matches: list[PEPMatch] = []
        keyword_lower = position_keyword.lower()

        for entry in PEP_ENTRIES:
            if country and entry["country"] != country.upper():
                continue

            if keyword_lower in entry["position"].lower():
                start_date = None
                if entry.get("start_date"):
                    start_date = date.fromisoformat(entry["start_date"])
                end_date = None
                if entry.get("end_date"):
                    end_date = date.fromisoformat(entry["end_date"])

                matches.append(
                    PEPMatch(
                        pep_id=entry["pep_id"],
                        matched_name=entry["name"],
                        match_score=1.0,
                        position=entry["position"],
                        country=entry["country"],
                        level=entry["level"],
                        status=entry["status"],
                        start_date=start_date,
                        end_date=end_date,
                        associates=entry.get("associates", []),
                        family_members=entry.get("family_members", []),
                        source=f"https://pep-database.example.com/profile/{entry['pep_id']}",
                    )
                )

        return matches
