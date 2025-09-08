from typing import Dict, Any, List, Optional
import math

def _collect_refs_for_gap(practice: str, current: float, target:int, 
                          mappings: Optional[Dict[str, Dict[str, List[str]]]]) -> List[str]:
    if not mappings or practice not in mappings:
        return []
    refs = set()
    start_level = math.floor(current) + 1
    for lvl in range(start_level, target + 1):
        level_refs = mappings[practice].get(str(lvl), [])
        for r in level_refs:
            refs.add(r)
    return sorted(refs)

def build_roadmap(
    scores: Dict[str, float], 
    targets: Dict[str, int], 
    owners: Dict[str, str],
    mappings: Optional[Dict[str, Dict[str, List[str]]]] = None,
) -> List[dict]:
    items: List[dict] = []

    for practice, current in scores.items():
        target = targets.get(practice)
        if target is None:
            continue

        current_f = float(current)
        target_i = int(target)
        gap = max(0.0, target_i - current_f)
        if gap <= 0:
            continue

        item = {
            "practice": practice,
            "current": round(current_f, 2),
            "target": target_i,
            "owner": owners.get(practice, "TBD"),
            "priority": "High" if gap >= 1.0 else "Medium",
            "gap": round(gap, 2),
            "next_steps": f"Meet remaining criteria for ML{int(current_f)+1}..ML{target_i}",
        }

        # attach compliance references for the missing levels
        refs = _collect_refs_for_gap(practice, current_f, target_i, mappings)
        if refs:
            item["compliances_refs"] = "; ".join(refs)

        items.append(item)

    # sort largest gap first
    items.sort(key=lambda x: (x["priority"] != "High", -x["gap"], x["practice"]))
    return items