#!/usr/bin/env python3
"""單字庫管理、統計與對戰結算"""

import json
import os
import random
import threading
from typing import Any, Dict, List


class WordManager:
    def __init__(self, json_path: str = "data/words.json") -> None:
        self.json_path = json_path
        self.lock = threading.Lock()
        self.words: List[Dict[str, str]] = []
        self.stats: Dict[str, int] = {}
        self.reload()

    def reload(self) -> int:
        with self.lock:
            if not os.path.exists(self.json_path):
                folder = os.path.dirname(self.json_path)
                if folder:
                    os.makedirs(folder, exist_ok=True)
                self.words = [{"word": "socket", "meaning": "通訊端"}]
                self._save_unlocked()
            else:
                with open(self.json_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                self.words = [
                    {
                        "word": str(item["word"]).strip(),
                        "meaning": str(item["meaning"]).strip(),
                    }
                    for item in raw
                    if item.get("word") and item.get("meaning")
                ]
            for item in self.words:
                self.stats.setdefault(item["word"].lower(), 0)
            return len(self.words)

    def _save_unlocked(self) -> None:
        folder = os.path.dirname(self.json_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(self.words, f, ensure_ascii=False, indent=2)

    def add_word(self, word: str, meaning: str) -> Dict[str, Any]:
        w = word.strip()
        m = meaning.strip()
        if not w or not m:
            return {"ok": False, "msg": "單字與中文釋義不可為空"}

        with self.lock:
            for item in self.words:
                if item["word"].lower() == w.lower():
                    return {"ok": False, "msg": f"'{w}' 已在單字庫中"}
            self.words.append({"word": w, "meaning": m})
            self.stats.setdefault(w.lower(), 0)
            self._save_unlocked()
            return {"ok": True, "msg": f"已新增 '{w}'（共 {len(self.words)} 題）"}

    def pick_question(self, used: set) -> Dict[str, str]:
        with self.lock:
            if not self.words:
                raise ValueError("單字庫為空")
            pool = [w for w in self.words if w["word"].lower() not in used]
            if not pool:
                pool = list(self.words)
            chosen = dict(random.choice(pool))
            self.stats[chosen["word"].lower()] = self.stats.get(chosen["word"].lower(), 0) + 1
            return chosen

    def top_stats(self, limit: int = 5) -> List[Dict[str, Any]]:
        with self.lock:
            ranked = sorted(self.stats.items(), key=lambda x: x[1], reverse=True)[:limit]
            return [{"word": k, "count": v} for k, v in ranked]


class MatchResult:
    def __init__(self, p1: str, p2: str) -> None:
        self.players = [p1, p2]
        self.scores = {p1: 0, p2: 0}
        self.wrong: Dict[str, List[Dict[str, str]]] = {p1: [], p2: []}
        self._seen: Dict[str, set] = {p1: set(), p2: set()}

    def add_point(self, player: str) -> None:
        if player in self.scores:
            self.scores[player] += 1

    def add_wrong(self, player: str, q: Dict[str, str], guess: str) -> None:
        if player not in self.wrong:
            return
        key = q["word"].lower()
        if key not in self._seen[player]:
            self._seen[player].add(key)
            self.wrong[player].append(
                {"word": q["word"], "meaning": q["meaning"], "guess": guess}
            )

    def summary(self) -> Dict[str, Any]:
        p1, p2 = self.players
        s1, s2 = self.scores[p1], self.scores[p2]
        if s1 > s2:
            winner, tie = p1, False
        elif s2 > s1:
            winner, tie = p2, False
        else:
            winner, tie = "平手", True
        return {
            "winner": winner,
            "is_tie": tie,
            "scores": dict(self.scores),
            "wrong": {p: list(v) for p, v in self.wrong.items()},
        }