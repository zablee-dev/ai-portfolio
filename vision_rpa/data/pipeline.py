from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class DataRow:
    row_id: int
    values: dict[str, str]
    outputs: dict[str, str] = field(default_factory=dict)
    status: str = "pending"
    error: str | None = None


class DataPipeline:
    def load_csv(self, path: Path) -> list[DataRow]:
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            return [DataRow(row_id=index, values={k: v or "" for k, v in row.items()}) for index, row in enumerate(reader, start=1)]

    def merge_form_rows(self, rows: list[dict[str, str]]) -> list[DataRow]:
        return [DataRow(row_id=index, values=row) for index, row in enumerate(rows, start=1)]

    def export_csv(self, path: Path, rows: list[DataRow]) -> None:
        if not rows:
            raise RuntimeError("No rows to export")
        input_headers = list(rows[0].values.keys())
        output_headers = self._collect_output_headers(rows)
        headers = [*input_headers, *output_headers, "status", "error"]

        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=headers)
            writer.writeheader()
            for row in rows:
                record = {**row.values, **{header: row.outputs.get(header, "") for header in output_headers}}
                record["status"] = row.status
                record["error"] = row.error or ""
                writer.writerow(record)

    def _collect_output_headers(self, rows: list[DataRow]) -> list[str]:
        headers: list[str] = []
        seen: set[str] = set()
        for row in rows:
            for key in row.outputs:
                if key not in seen:
                    headers.append(key)
                    seen.add(key)
        return headers
