"""Lux tabs for the two authored reports: the TTF partition and the coverage audit."""

from __future__ import annotations

from typing import Any, Self, final

from punt_lux.protocol import (
    CollapsingHeaderElement,
    Element,
    GroupElement,
    SeparatorElement,
    TableElement,
    TextElement,
)
from punt_lux.protocol.elements.table_flags import TableFlags

from punt_zspec.domain.audit import AuditReport
from punt_zspec.domain.partition import PartitionReport

__all__ = ["AuthoredReportTabs"]


@final
class AuthoredReportTabs:
    """Build the Partition and Audit tabs of a spec scene, ids namespaced by prefix."""

    _prefix: str
    __slots__ = ("_prefix",)

    def __new__(cls, prefix: str) -> Self:
        """Namespace every element id with ``prefix``, as the spec scene does."""
        self = super().__new__(cls)
        self._prefix = prefix
        return self

    def partition(self, report: PartitionReport) -> list[Element]:
        """Summary metrics and a per-operation partition table."""
        p = self._prefix
        elements: list[Element] = [
            GroupElement(
                id=f"{p}part-metrics",
                layout="columns",
                children=[
                    TextElement(
                        id=f"{p}part-ops",
                        content=f"Operations: {len(report.operations)}",
                    ),
                    TextElement(
                        id=f"{p}part-total",
                        content=f"Partitions: {report.total_partitions}",
                    ),
                    TextElement(
                        id=f"{p}part-accepted",
                        content=f"Accepted: {report.total_accepted}",
                    ),
                    TextElement(
                        id=f"{p}part-rejected",
                        content=f"Rejected: {report.total_rejected}",
                    ),
                ],
            ),
            SeparatorElement(),
        ]

        part_cols = [
            "#",
            "Class",
            "Branch",
            "Status",
            "Inputs",
            "Pre-state",
            "Post-state",
            "Notes",
        ]
        for op in report.operations:
            summary = op.summary
            rows = [
                [
                    str(part.id),
                    part.class_name,
                    str(part.branch) if part.branch is not None else "-",
                    part.status.value,
                    self._format_dict(part.inputs),
                    self._format_dict(part.pre_state),
                    self._format_dict(part.post_state)
                    if part.post_state
                    else "(no change)",
                    part.notes,
                ]
                for part in op.partitions
            ]
            table = TableElement(
                id=f"{p}part-{op.name}",
                columns=part_cols,
                rows=rows,
                flags=TableFlags(resizable=True),
            )
            a, r, pr = summary["accepted"], summary["rejected"], summary["pruned"]
            elements.append(
                CollapsingHeaderElement(
                    id=f"{p}part-section-{op.name}",
                    label=f"{op.name} ({a}A / {r}R / {pr}P)",
                    open=True,
                    children=[table],
                )
            )

        return elements

    def audit(self, report: AuditReport) -> list[Element]:
        """Coverage summary, per-category breakdown, and constraint tables."""
        p = self._prefix
        elements: list[Element] = [
            GroupElement(
                id=f"{p}audit-metrics",
                layout="columns",
                children=[
                    TextElement(
                        id=f"{p}audit-coverage",
                        content=(
                            f"Coverage: {report.covered_count}"
                            f"/{report.total}"
                            f" ({report.percentage}%)"
                        ),
                    ),
                    TextElement(
                        id=f"{p}audit-tests",
                        content=f"Test dir: {report.test_directory}",
                    ),
                ],
            )
        ]

        by_cat = report.by_category
        if by_cat:
            cat_rows = [
                [cat, str(vals["covered"]), str(vals["total"])]
                for cat, vals in by_cat.items()
            ]
            elements.append(
                TableElement(
                    id=f"{p}audit-categories",
                    columns=["Category", "Covered", "Total"],
                    rows=cat_rows,
                    flags=TableFlags(),
                )
            )

        elements.append(SeparatorElement())

        if report.constraints:
            covered_rows = [
                [
                    c.text,
                    c.category,
                    c.source,
                    c.covered_by or "",
                    c.confidence.value if c.confidence else "",
                ]
                for c in report.constraints
            ]
            elements.append(
                CollapsingHeaderElement(
                    id=f"{p}audit-covered",
                    label=f"Covered Constraints ({len(report.constraints)})",
                    open=False,
                    children=[
                        TableElement(
                            id=f"{p}audit-covered-table",
                            columns=[
                                "Constraint",
                                "Category",
                                "Source",
                                "Covered By",
                                "Confidence",
                            ],
                            rows=covered_rows,
                            flags=TableFlags(resizable=True),
                        )
                    ],
                )
            )

        if report.uncovered:
            uncovered_rows = [
                [u.text, u.category, u.source, u.suggestion, u.test_pattern]
                for u in report.uncovered
            ]
            elements.append(
                CollapsingHeaderElement(
                    id=f"{p}audit-uncovered",
                    label=f"Uncovered Constraints ({len(report.uncovered)})",
                    open=True,
                    children=[
                        TableElement(
                            id=f"{p}audit-uncovered-table",
                            columns=[
                                "Constraint",
                                "Category",
                                "Source",
                                "Suggestion",
                                "Test Pattern",
                            ],
                            rows=uncovered_rows,
                            flags=TableFlags(resizable=True),
                        )
                    ],
                )
            )

        return elements

    @staticmethod
    def _format_dict(d: dict[str, Any]) -> str:
        """Format a dict as compact key=value pairs."""
        if not d:
            return ""
        return ", ".join(f"{k}={v}" for k, v in d.items())
