#!/usr/bin/env python3
"""三分類單字庫管理、動態新增/刪除、統計與對戰結算"""

import json
import os
import random
import threading
from typing import Any, Dict, List

CATEGORIES: Dict[str, str] = {
    "weather": "天氣",
    "biology": "生物",
    "electronics": "電子產品",
}

DEFAULT_WORDS_DATA: Dict[str, List[Dict[str, str]]] = {
    "weather": [
        {"word": "humidity", "meaning": "濕度"},
        {"word": "typhoon", "meaning": "颱風"},
        {"word": "forecast", "meaning": "氣象預報"},
        {"word": "drizzle", "meaning": "毛毛雨"},
        {"word": "thunderstorm", "meaning": "雷雨；雷暴"},
        {"word": "breeze", "meaning": "微風"},
        {"word": "drought", "meaning": "乾旱"},
        {"word": "frost", "meaning": "霜；結霜"},
        {"word": "barometer", "meaning": "氣壓計"},
        {"word": "overcast", "meaning": "陰天的；密雲的"},
    ],
    "biology": [
        {"word": "photosynthesis", "meaning": "光合作用"},
        {"word": "ecosystem", "meaning": "生態系統"},
        {"word": "chromosome", "meaning": "染色體"},
        {"word": "organism", "meaning": "生物體；有機體"},
        {"word": "evolution", "meaning": "演化；進化"},
        {"word": "enzyme", "meaning": "酵素；酶"},
        {"word": "habitat", "meaning": "棲息地"},
        {"word": "metabolism", "meaning": "新陳代謝"},
        {"word": "membrane", "meaning": "細胞膜；膜"},
        {"word": "species", "meaning": "物種"},
    ],
    "electronics": [
        {"word": "capacitor", "meaning": "電容器"},
        {"word": "transistor", "meaning": "電晶體"},
        {"word": "resistor", "meaning": "電阻器"},
        {"word": "microcontroller", "meaning": "微控制器"},
        {"word": "sensor", "meaning": "感測器"},
        {"word": "circuit", "meaning": "電路"},
        {"word": "voltage", "meaning": "電壓"},
        {"word": "oscilloscope", "meaning": "示波器"},
        {"word": "inductor", "meaning": "電感器"},
        {"word": "firmware", "meaning": "韌體"},
    ],
}


class WordManager:
    def __init__(self, json_path: str = "data/words.json") -> None:
        self.json_path = json_path
        self.lock = threading.Lock()
        self.categories: Dict[str, List[Dict[str, str]]] = {}
        self.stats: Dict[str, int] = {}
        self.reload()

    def reload(self) -> None:
        with self.lock:
            if not os.path.exists(self.json_path):
                folder = os.path.dirname(self.json_path)
                if folder:
                    os.makedirs(folder, exist_ok=True)
                self.categories = {
                    k: [dict(x) for x in v] for k, v in DEFAULT_WORDS_DATA.items()
                }
                self._save_unlocked()
            else:
                with open(self.json_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)

                parsed: Dict[str, List[Dict[str, str]]] = {}
                for cat in CATEGORIES:
                    items = raw.get(cat, []) if isinstance(raw, dict) else []
                    parsed[cat] = [
                        {
                            "word": str(it["word"]).strip(),
                            "meaning": str(it["meaning"]).strip(),
                        }
                        for it in items
                        if isinstance(it, dict) and it.get("word") and it.get("meaning")
                    ]
                self.categories = parsed

            for items in self.categories.values():
                for it in items:
                    self.stats.setdefault(it["word"].lower(), 0)

    def _save_unlocked(self) -> None:
        folder = os.path.dirname(self.json_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.json_path, "w", encoding="utf-8") as f:
            json.dump(self.categories, f, ensure_ascii=False, indent=2)

    def category_count(self, category: str) -> int:
        with self.lock:
            return len(self.categories.get(category, []))

    def add_word(self, word: str, meaning: str, category: str = "weather") -> Dict[str, Any]:
        cat = category if category in CATEGORIES else "weather"
        w = word.strip()
        m = meaning.strip()
        if not w or not m:
            return {"ok": False, "msg": "單字與中文釋義不可為空"}

        with self.lock:
            bucket = self.categories.setdefault(cat, [])
            for item in bucket:
                if item["word"].lower() == w.lower():
                    return {"ok": False, "msg": f"'{w}' 已在 [{CATEGORIES[cat]}] 單字庫中"}
            bucket.append({"word": w, "meaning": m})
            self.stats.setdefault(w.lower(), 0)
            self._save_unlocked()
            return {
                "ok": True,
                "msg": f"已新增 '{w}' 到 [{CATEGORIES[cat]}]（該類共 {len(bucket)} 題）",
            }

    def remove_word(self, word: str, category: str = "weather") -> Dict[str, Any]:
        """刪除指定種類中的單字並同步儲存 JSON"""
        cat = category if category in CATEGORIES else "weather"
        w = word.strip()
        if not w:
            return {"ok": False, "msg": "請輸入要刪除的英文單字"}

        with self.lock:
            bucket = self.categories.get(cat, [])
            for idx, item in enumerate(bucket):
                if item["word"].lower() == w.lower():
                    removed = bucket.pop(idx)
                    self._save_unlocked()
                    return {
                        "ok": True,
                        "msg": f"已從 [{CATEGORIES[cat]}] 刪除 '{removed['word']}'（該類剩餘 {len(bucket)} 題）",
                    }
            return {"ok": False, "msg": f"[{CATEGORIES[cat]}] 單字庫中找不到 '{w}'"}

    def pick_question(self, category: str, used: set) -> Dict[str, str]:
        cat = category if category in CATEGORIES else "weather"
        with self.lock:
            bucket = self.categories.get(cat, [])
            if not bucket:
                for fallback_list in self.categories.values():
                    if fallback_list:
                        bucket = fallback_list
                        break
            if not bucket:
                raise ValueError("所有單字庫皆為空")

            pool = [w for w in bucket if w["word"].lower() not in used]
            if not pool:
                pool = list(bucket)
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
