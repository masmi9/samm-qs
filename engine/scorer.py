from typing import Dict, Any, Tuple

LevelScore = float 

class Scorer:
    def __init__(self, model: Dict[str, Any], weights: Dict[str, float]|None=None):
        self.model = model
        self.weights = weights or {}

    @staticmethod
    def _level_completion(criteria_answers: list[float]) -> LevelScore:
        # Conservative: level score = min of criteria (all must be met)
        return min(criteria_answers) if criteria_answers else 0.0

    def stream_score(self, answers: Dict[str, Any]) -> Tuple[float, dict]:
        # answers per level: {"1": [0|0.5|1, ...], "2": [...], "3": [...]}
        levels = {int(k): self._level_completion(v) for k, v in answers.items()}
        cumulative = 0.0
        achieved = 0
        for lvl in sorted(levels):
            if levels[lvl] >= 1.0:
                achieved = lvl
            cumulative += levels[lvl]
        detail = {"levels": levels, "achieved": achieved}
        # return fractional 0..3 by summing partials (e.g., 1.0+0.5+0 = 1.5)
        return cumulative, detail

    def practice_score(self, practice_name: str, stream_answers: Dict[str, Any]) -> Tuple[float, dict]:
        # two streams per practice
        stream_scores, details = [], {}
        for stream_name, lvl_answers in stream_answers.items():
            s, d = self.stream_score(lvl_answers)
            stream_scores.append(s)
            details[stream_name] = d
        # practice score = min(stream totals) if enforcing parallel maturity, else avg
        practice_total = min(stream_scores) # conservative: both streams should rise together
        return practice_total, {"streams": details}