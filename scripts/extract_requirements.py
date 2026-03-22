from __future__ import annotations

import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pkg": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def load_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    values: list[str] = []
    for item in root.findall("main:si", NS):
        text = "".join(node.text or "" for node in item.iterfind(".//main:t", NS))
        values.append(text.strip())
    return values


def read_cell(cell: ET.Element, shared_strings: list[str]) -> str:
    cell_type = cell.attrib.get("t")
    if cell_type == "s":
        value = cell.find("main:v", NS)
        return shared_strings[int(value.text)] if value is not None and value.text else ""
    if cell_type == "inlineStr":
        return "".join(node.text or "" for node in cell.iterfind(".//main:t", NS)).strip()
    value = cell.find("main:v", NS)
    return (value.text or "").strip() if value is not None else ""


def workbook_sheet_targets(archive: zipfile.ZipFile) -> list[tuple[str, str]]:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    rel_map = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
    sheets: list[tuple[str, str]] = []
    for sheet in workbook.find("main:sheets", NS) or []:
        rel_id = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        sheets.append((sheet.attrib["name"], f"xl/{rel_map[rel_id]}"))
    return sheets


def extract_workbook(source: Path) -> dict[str, list[dict[str, str]]]:
    data: dict[str, list[dict[str, str]]] = {}
    with zipfile.ZipFile(source) as archive:
        shared_strings = load_shared_strings(archive)
        for sheet_name, target in workbook_sheet_targets(archive):
            root = ET.fromstring(archive.read(target))
            rows = root.findall(".//main:sheetData/main:row", NS)
            headers: list[str] = []
            items: list[dict[str, str]] = []
            for index, row in enumerate(rows):
                values = [read_cell(cell, shared_strings) for cell in row.findall("main:c", NS)]
                if index == 0:
                    headers = values
                    continue
                if not any(values):
                    continue
                item: dict[str, str] = {}
                for value_index, header in enumerate(headers):
                    key = header or f"column_{value_index + 1}"
                    item[key] = values[value_index] if value_index < len(values) else ""
                items.append(item)
            data[sheet_name] = items
    return data


def build_payload(requirements: dict[str, list[dict[str, str]]]) -> dict[str, object]:
    summary = []
    for sheet_name, items in requirements.items():
        summary.append(
            {
                "sheet": sheet_name,
                "count": len(items),
                "sampleCodes": [item.get("Type", "") for item in items[:4] if item.get("Type")],
            }
        )
    return {"summary": summary, "sheets": requirements}


def main() -> int:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/Users/mads/Downloads/Kravspec 2026.xlsx")
    output = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("data/requirements.json")
    if not source.exists():
        raise SystemExit(f"Kildedata ikke fundet: {source}")
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = build_payload(extract_workbook(source))
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Skrev {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
