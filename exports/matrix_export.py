from __future__ import annotations
from pathlib import Path
from typing import Dict, List, Set
import csv
import math

# Mapping strings look like: "ISO 27001: A.5.1", "SOC 2: CC7.2", etc.
def _framework_from_ref(ref: str) -> str:
    head = ref.split(":", 1)[0].strip()
    # normalize a couple of common variants
    head = head.replace("SOC2", "SOC 2").replace("ISO27001", "ISO 27001")
    head = head.replace("NIST 800-171/DFARS", "NIST 800-171")
    head = head.replace("PCI-DSS", "PCI DSS")
    return head

def _collect_frameworks_for_levels(practice: str, level_from: int, level_to: int,
                                   mappings: Dict[str, Dict[str, List[str]]]) -> Set[str]:
    fw: Set[str] = set()
    if practice not in mappings:
        return fw
    for lvl in range(level_from, level_to + 1):
        for ref in mappings[practice].get(str(lvl), []):
            fw.add(_framework_from_ref(ref))
    return fw

def _all_frameworks(mappings: Dict[str, Dict[str, List[str]]]) -> List[str]:
    fws: Set[str] = set()
    for pmap in mappings.values():
        for level_refs in pmap.values():
            for ref in level_refs:
                fws.add(_framework_from_ref(ref))
    # nice canonical order
    preferred = ["ISO 27001","SOC 2","SOC 3","HIPAA","HITRUST r2","GDPR","NIST 800-171","PCI DSS"]
    # include preferred first when present, then any extras alphabetically
    rest = sorted(f for f in fws if f not in preferred)
    return [f for f in preferred if f in fws] + rest

def export_compliance_matrices(
    practice_scores: Dict[str, float],
    targets_map: Dict[str, int],
    mappings: Dict[str, Dict[str, List[str]]],
    outdir: Path,
) -> None:
    outdir.mkdir(parents=True, exist_ok=True)

    frameworks = _all_frameworks(mappings)

    # Build Current coverage and Gap-to-target coverage matrices
    # Rows: Practices, Cols: Frameworks
    current_rows = []
    gap_rows = []

    for practice, current in sorted(practice_scores.items()):
        achieved_level = int(math.floor(current))
        target_level = int(targets_map.get(practice, achieved_level))
        # current coverage unions refs for levels 1..achieved
        current_fw = _collect_frameworks_for_levels(practice, 1, achieved_level, mappings) if achieved_level >= 1 else set()
        # gap coverage unions refs for missing levels (achieved+1..target)
        gap_fw = _collect_frameworks_for_levels(practice, achieved_level + 1, target_level, mappings) if target_level > achieved_level else set()

        current_rows.append([practice] + [("✔" if fw in current_fw else "") for fw in frameworks])
        gap_rows.append([practice] + [("▲" if fw in gap_fw else "") for fw in frameworks])

    # Write CSVs
    with open(outdir / "matrix_current.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Practice"] + frameworks)
        w.writerows(current_rows)

    with open(outdir / "matrix_gap_to_target.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Practice"] + frameworks)
        w.writerows(gap_rows)
