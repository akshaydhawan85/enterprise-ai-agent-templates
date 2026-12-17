"""
Finding versioning service.

Every change to a finding is tracked with:
- Full snapshot of the finding state
- Who made the change
- When it was made
- Why it was changed (reason)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.schemas import Finding, FindingVersion

logger = structlog.get_logger()


class FindingVersionService:
    """Manages version history for findings."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_version(
        self,
        finding: Finding,
        change_reason: str,
        changed_by: str,
    ) -> FindingVersion:
        """Create a version snapshot of the finding's current state."""
        # Build the full snapshot
        snapshot = {
            "id": finding.id,
            "deal_room_id": finding.deal_room_id,
            "title": finding.title,
            "description": finding.description,
            "category": finding.category.value if finding.category else None,
            "severity": finding.severity.value if finding.severity else None,
            "status": finding.status.value if finding.status else None,
            "citations": finding.citations or [],
            "cross_references": finding.cross_references or [],
            "financial_impact_low": finding.financial_impact_low,
            "financial_impact_high": finding.financial_impact_high,
            "recommended_action": finding.recommended_action,
            "attorney_notes": finding.attorney_notes,
            "created_by": finding.created_by,
            "approved_by": finding.approved_by,
            "approved_at": finding.approved_at.isoformat() if finding.approved_at else None,
        }

        version = FindingVersion(
            finding_id=finding.id,
            version_number=finding.current_version,
            title=finding.title,
            description=finding.description,
            severity=finding.severity,
            status=finding.status,
            citations=finding.citations or [],
            cross_references=finding.cross_references or [],
            change_reason=change_reason,
            changed_by=changed_by,
            snapshot=snapshot,
        )

        self.db.add(version)
        await self.db.flush()

        logger.info(
            "finding_version_created",
            finding_id=finding.id,
            version_number=finding.current_version,
            changed_by=changed_by,
            reason=change_reason[:100],
        )

        return version

    async def get_version_history(
        self, finding_id: str
    ) -> list[FindingVersion]:
        """Get the complete version history for a finding, newest first."""
        result = await self.db.execute(
            select(FindingVersion)
            .where(FindingVersion.finding_id == finding_id)
            .order_by(FindingVersion.version_number.desc())
        )
        return list(result.scalars())

    async def get_version(
        self, finding_id: str, version_number: int
    ) -> FindingVersion | None:
        """Get a specific version of a finding."""
        result = await self.db.execute(
            select(FindingVersion).where(
                FindingVersion.finding_id == finding_id,
                FindingVersion.version_number == version_number,
            )
        )
        return result.scalar_one_or_none()

    async def diff_versions(
        self,
        finding_id: str,
        version_a: int,
        version_b: int,
    ) -> dict:
        """Compare two versions of a finding and return the differences."""
        va = await self.get_version(finding_id, version_a)
        vb = await self.get_version(finding_id, version_b)

        if not va or not vb:
            raise ValueError(
                f"Version not found: {'v' + str(version_a) if not va else 'v' + str(version_b)}"
            )

        diff = {
            "finding_id": finding_id,
            "from_version": version_a,
            "to_version": version_b,
            "changes": [],
        }

        snap_a = va.snapshot
        snap_b = vb.snapshot

        # Compare all keys in the snapshots
        all_keys = set(snap_a.keys()) | set(snap_b.keys())
        skip_keys = {"id", "deal_room_id", "created_by"}

        for key in sorted(all_keys - skip_keys):
            val_a = snap_a.get(key)
            val_b = snap_b.get(key)
            if val_a != val_b:
                diff["changes"].append({
                    "field": key,
                    "from": val_a,
                    "to": val_b,
                })

        diff["from_changed_by"] = va.changed_by
        diff["to_changed_by"] = vb.changed_by
        diff["from_reason"] = va.change_reason
        diff["to_reason"] = vb.change_reason

        return diff

    async def restore_version(
        self,
        finding_id: str,
        version_number: int,
        restored_by: str,
    ) -> Finding:
        """Restore a finding to a previous version state."""
        version = await self.get_version(finding_id, version_number)
        if not version:
            raise ValueError(f"Version {version_number} not found for finding {finding_id}.")

        finding = await self.db.get(Finding, finding_id)
        if not finding:
            raise ValueError(f"Finding {finding_id} not found.")

        # Snapshot current state before restoring
        await self.create_version(
            finding=finding,
            change_reason=f"Pre-restore snapshot (restoring to v{version_number})",
            changed_by=restored_by,
        )

        # Restore from snapshot
        snap = version.snapshot
        finding.title = snap.get("title", finding.title)
        finding.description = snap.get("description", finding.description)
        finding.citations = snap.get("citations", finding.citations)
        finding.cross_references = snap.get("cross_references", finding.cross_references)
        finding.financial_impact_low = snap.get("financial_impact_low")
        finding.financial_impact_high = snap.get("financial_impact_high")
        finding.recommended_action = snap.get("recommended_action")
        finding.attorney_notes = snap.get("attorney_notes")
        finding.current_version += 1

        # Create a version record for the restore
        await self.create_version(
            finding=finding,
            change_reason=f"Restored to version {version_number}",
            changed_by=restored_by,
        )

        await self.db.commit()
        await self.db.refresh(finding)

        logger.info(
            "finding_restored",
            finding_id=finding_id,
            restored_to_version=version_number,
            restored_by=restored_by,
            new_version=finding.current_version,
        )

        return finding
