from typing import Dict, Any, List

def build_roadmap(
    scores: Dict[str, float], 
    targets: Dict[str, int], 
    owners: Dict[str, str],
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

        # Back-compat aliases if other code expects these names:
        item["current"] = item["current"]
        item["target"] = item["target"]

        items.append(item)

    # sort largest gap first
    items.sort(key=lambda x: (x["priority"] != "High", -x["gap"], x["practice"]))
    return items