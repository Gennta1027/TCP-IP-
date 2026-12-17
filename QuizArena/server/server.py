#!/usr/bin/env python3
"""1v1 英文單字搶答伺服器（支援賽前選種類、單字加減、玩家退出後保留另一位續等）"""

# ==========================================
# 【可在此直接修改預設 IP 與 PORT】
# DEFAULT_HOST = "0.0.0.0"  # 0.0.0.0 允許同區網其他電腦連線；本機測試可用 "127.0.0.1"
# DEFAULT_PORT = 1060       # 預設埠號 1060
# ==========================================
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 1060

import logging
import os
import socket
import threading
import time
from typing import List, Optional

from server.protocol import recv_json, send_json
from server.word_manager import CATEGORIES, MatchResult, WordManager

ROUND_SEC = 15
TOTAL_SEC = 180

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA_FILE = os.path.join(BASE_DIR, "data", "words.json")
DEFAULT_LOG_FILE = os.path.join(BASE_DIR, "server.log")

CAT_ALIASES = {
    "1": "weather",
    "weather": "weather",
    "天氣": "weather",
    "2": "biology",
    "biology": "biology",
    "生物": "biology",
    "3": "electronics",
    "electronics": "electronics",
    "電子": "electronics",
    "電子產品": "electronics",
}


def init_logger(log_path: str = DEFAULT_LOG_FILE) -> logging.Logger:
    logger = logging.getLogger("QuizArena")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        fh = logging.FileHandler(log_path, encoding="utf-8")
        sh = logging.StreamHandler()
        fh.setFormatter(fmt)
        sh.setFormatter(fmt)
        logger.addHandler(fh)
        logger.addHandler(sh)
    return logger


class ClientConn:
    def __init__(self, name: str, sock: socket.socket) -> None:
        self.name = name
        self.sock = sock
        self.send_lock = threading.Lock()
        self.alive = True

    def send(self, payload: dict) -> None:
        if not self.alive:
            return
        with self.send_lock:
            try:
                send_json(self.sock, payload)
            except OSError:
                self.alive = False


class MatchRoom:
    def __init__(
        self,
        p1: ClientConn,
        p2: ClientConn,
        wm: WordManager,
        logger: logging.Logger,
        done_cb,
    ) -> None:
        self.players: List[ClientConn] = [p1, p2]
        self.wm = wm
        self.logger = logger
        self.done_cb = done_cb

        self.lock = threading.Lock()
        self.category_event = threading.Event()
        self.round_done = threading.Event()
        self.game_done = threading.Event()

        self.category: str = "weather"
        self.waiting_for_category: bool = True

        self.result = MatchResult(p1.name, p2.name)
        self.used_words = set()
        self.current_q: Optional[dict] = None
        self.solved = False
        self.round_no = 0
        self.start_ts = 0.0

    def broadcast(self, payload: dict) -> None:
        for p in list(self.players):
            p.send(payload)

    def left_sec(self) -> int:
        return max(0, int(TOTAL_SEC - (time.monotonic() - self.start_ts)))

    def _select_category_locked(self, player_name: str, choice_text: str) -> None:
        """呼叫前必須已經持有 self.lock"""
        chosen_cat = CAT_ALIASES.get(choice_text.strip().lower())
        sender = next((p for p in self.players if p.name == player_name), None)
        if not self.waiting_for_category:
            return

        if not chosen_cat:
            if sender:
                sender.send(
                    {
                        "type": "info",
                        "message": "請輸入 1、2 或 3 選擇單字種類（1: 天氣 / 2: 生物 / 3: 電子產品）",
                    }
                )
            return

        self.category = chosen_cat
        self.waiting_for_category = False
        self.category_event.set()

    def run(self) -> None:
        self.wm.reload()
        cat_menu = (
            f"兩位玩家已連線！請輸入數字選擇單字種類：\n"
            f"  1. {CATEGORIES['weather']}（{self.wm.category_count('weather')} 題）\n"
            f"  2. {CATEGORIES['biology']}（{self.wm.category_count('biology')} 題）\n"
            f"  3. {CATEGORIES['electronics']}（{self.wm.category_count('electronics')} 題）"
        )
        self.players[0].send({"type": "choose_category", "message": cat_menu})
        self.players[1].send(
            {"type": "info", "message": f"兩位玩家已連線！等待 {self.players[0].name} 選擇單字種類..."}
        )

        while not self.category_event.is_set() and not self.game_done.is_set():
            self.category_event.wait(timeout=0.5)

        if self.game_done.is_set():
            return

        cat_label = CATEGORIES[self.category]
        self.start_ts = time.monotonic()
        self.logger.info(
            "Match start: %s vs %s | category=%s",
            self.players[0].name,
            self.players[1].name,
            self.category,
        )
        self.broadcast(
            {
                "type": "info",
                "message": (
                    f"單字種類【{cat_label}】選定！對戰開始！"
                    f"總限時 3 分鐘，每題 15 秒，答錯可重複作答，先答對得 1 分！"
                ),
            }
        )

        while not self.game_done.is_set():
            remain = self.left_sec()
            if remain <= 0:
                self._end("3 分鐘時間到！")
                break

            self._play_round(remain)

            if self.left_sec() <= 0 and not self.game_done.is_set():
                self._end("3 分鐘時間到！")
                break

            self.game_done.wait(timeout=min(0.3, float(self.left_sec())))

    def _play_round(self, remain: int) -> None:
        with self.lock:
            if self.game_done.is_set():
                return
            self.round_no += 1
            q = self.wm.pick_question(self.category, self.used_words)
            self.used_words.add(q["word"].lower())
            self.current_q = q
            self.solved = False
            self.round_done.clear()

        limit = min(ROUND_SEC, remain)
        self.broadcast(
            {
                "type": "question",
                "round": self.round_no,
                "category": CATEGORIES[self.category],
                "meaning": q["meaning"],
                "round_sec": limit,
                "total_left": remain,
            }
        )

        got_answer = self.round_done.wait(timeout=limit)

        with self.lock:
            q_now = self.current_q
            was_solved = self.solved
            self.current_q = None

        if self.game_done.is_set() or q_now is None:
            return

        if not got_answer and not was_solved:
            for p in self.players:
                self.result.add_wrong(p.name, q_now, "(逾時)")
            self.logger.info("Round %d timeout. Answer=%s", self.round_no, q_now["word"])
            self.broadcast(
                {
                    "type": "timeout",
                    "answer": q_now["word"],
                    "meaning": q_now["meaning"],
                    "scores": dict(self.result.scores),
                    "total_left": self.left_sec(),
                }
            )

    def guess(self, player_name: str, text: str) -> None:
        ans = text.strip()
        if not ans:
            return
        sender = next((p for p in self.players if p.name == player_name), None)

        with self.lock:
            if self.waiting_for_category:
                self._select_category_locked(player_name, ans)
                return

            if self.game_done.is_set() or self.current_q is None or self.solved:
                if sender:
                    sender.send({"type": "info", "message": "目前不在作答時間內，請等下一題。"})
                return

            target = self.current_q["word"]
            if ans.lower() == target.lower():
                self.solved = True
                self.result.add_point(player_name)
                meaning = self.current_q["meaning"]
                scores = dict(self.result.scores)
                self.round_done.set()
                self.logger.info("Round %d won by %s (%s)", self.round_no, player_name, target)
                self.broadcast(
                    {
                        "type": "win",
                        "winner": player_name,
                        "answer": target,
                        "meaning": meaning,
                        "scores": scores,
                        "total_left": self.left_sec(),
                    }
                )
            else:
                self.result.add_wrong(player_name, self.current_q, ans)
                if sender:
                    sender.send(
                        {
                            "type": "info",
                            "message": f"'{ans}' 答錯囉（已記錯題），可繼續作答！",
                        }
                    )

    def disconnect(self, player_name: str) -> None:
        """任一方退出時：結束本局，通知並保留另一位玩家回到等待大廳"""
        with self.lock:
            if self.game_done.is_set():
                return
            self.game_done.set()
            self.round_done.set()
            self.category_event.set()
            remainers = [
                p for p in self.players
                if p.name != player_name and p.alive
            ]

        self.logger.info(
            "Player %s left match; remainers=%s",
            player_name,
            [p.name for p in remainers],
        )

        for r in remainers:
            r.send(
                {
                    "type": "info",
                    "message": (
                        f"玩家 {player_name} 已退出，本局提前結束。"
                        "你已回到等待大廳，繼續等待新玩家加入..."
                    ),
                }
            )

        if callable(self.done_cb):
            self.done_cb(self, remainers)

    def _end(self, reason: str) -> None:
        with self.lock:
            if self.game_done.is_set():
                return
            self.game_done.set()
            self.round_done.set()
            self.category_event.set()
            summary = self.result.summary()

        self.logger.info("Game over (%s): %s", reason, summary)
        self.broadcast({"type": "game_over", "reason": reason, **summary})
        if callable(self.done_cb):
            self.done_cb(self, [])


class QuizServer:
    def __init__(self, host: str, port: int, data_file: str, logger: logging.Logger) -> None:
        self.host = host
        self.port = port
        self.logger = logger
        self.wm = WordManager(data_file)
        self.lock = threading.Lock()
        self.waiting: Optional[ClientConn] = None
        self.room: Optional[MatchRoom] = None

    def start(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(16)
        self.logger.info("Server listening on %s:%d", self.host, self.port)
        try:
            while True:
                conn, addr = srv.accept()
                threading.Thread(target=self._handle_client, args=(conn, addr), daemon=True).start()
        except KeyboardInterrupt:
            self.logger.info("Server stopped")
        finally:
            srv.close()

    def _room_done(self, room: MatchRoom, remainers: Optional[List[ClientConn]] = None) -> None:
        with self.lock:
            if self.room is room:
                self.room = None
            if remainers:
                alive_remainers = [p for p in remainers if p.alive]
                if alive_remainers and self.waiting is None:
                    self.waiting = alive_remainers[0]
                    self.logger.info(
                        "%s returned to lobby waiting for next player",
                        self.waiting.name,
                    )

    def _handle_client(self, conn: socket.socket, addr) -> None:
        buf = bytearray()
        player: Optional[ClientConn] = None
        try:
            hello = recv_json(conn, buf)
            if hello.get("type") != "join":
                send_json(conn, {"type": "error", "message": "請先送出 join"})
                return

            name = str(hello.get("name", "")).strip() or f"P_{addr[1]}"

            with self.lock:
                if self.room is not None:
                    send_json(conn, {"type": "error", "message": "已有兩位玩家對戰中，請稍後再試。"})
                    return

                if self.waiting is None:
                    player = ClientConn(name, conn)
                    self.waiting = player
                    self.logger.info("%s joined lobby", name)
                    send_json(conn, {"type": "info", "message": f"歡迎 {name}，等待另一位玩家..."})
                else:
                    if self.waiting.name == name:
                        name = f"{name}_2"
                    player = ClientConn(name, conn)
                    p1, p2 = self.waiting, player
                    self.waiting = None
                    room = MatchRoom(p1, p2, self.wm, self.logger, self._room_done)
                    self.room = room
                    threading.Thread(target=room.run, daemon=True).start()

            while player.alive:
                msg = recv_json(conn, buf)
                mtype = msg.get("type")

                if mtype == "quit":
                    break

                if mtype == "answer":
                    with self.lock:
                        cur = self.room
                    if cur:
                        cur.guess(player.name, str(msg.get("text", "")))
                    else:
                        player.send({"type": "info", "message": "等待另一位玩家加入或對戰尚未開始。"})

                elif mtype == "add_word":
                    with self.lock:
                        cur = self.room
                    raw_cat = str(msg.get("category", "")).strip().lower()
                    target_cat = CAT_ALIASES.get(raw_cat) or (cur.category if cur else "weather")
                    res = self.wm.add_word(
                        str(msg.get("word", "")),
                        str(msg.get("meaning", "")),
                        category=target_cat,
                    )
                    self.logger.info("add_word by %s: %s", player.name, res["msg"])
                    player.send({"type": "info", "message": res["msg"]})

                elif mtype == "del_word":
                    with self.lock:
                        cur = self.room
                    raw_cat = str(msg.get("category", "")).strip().lower()
                    target_cat = CAT_ALIASES.get(raw_cat) or (cur.category if cur else "weather")
                    res = self.wm.remove_word(
                        str(msg.get("word", "")),
                        category=target_cat,
                    )
                    self.logger.info("del_word by %s: %s", player.name, res["msg"])
                    player.send({"type": "info", "message": res["msg"]})

                elif mtype == "stats":
                    top = self.wm.top_stats()
                    text = "、".join([f"{x['word']}({x['count']}次)" for x in top]) or "尚無紀錄"
                    player.send({"type": "info", "message": f"熱門單字統計：{text}"})

        except (EOFError, ConnectionResetError, OSError):
            pass
        finally:
            if player is not None:
                player.alive = False
                cur_room = None
                with self.lock:
                    if self.waiting is player:
                        self.waiting = None
                    cur_room = self.room
                if cur_room is not None:
                    cur_room.disconnect(player.name)
            try:
                conn.close()
            except OSError:
                pass


def ask_server_config() -> tuple[str, int]:
    host_in = input(f"請輸入伺服器監聽 IP [預設 {DEFAULT_HOST}]：").strip()
    port_in = input(f"請輸入伺服器 PORT [預設 {DEFAULT_PORT}]：").strip()
    host = host_in if host_in else DEFAULT_HOST
    try:
        port = int(port_in) if port_in else DEFAULT_PORT
    except ValueError:
        print(f"PORT 格式錯誤，改用預設 {DEFAULT_PORT}")
        port = DEFAULT_PORT
    return host, port


def main() -> None:
    host, port = ask_server_config()
    logger = init_logger(DEFAULT_LOG_FILE)
    QuizServer(host, port, DEFAULT_DATA_FILE, logger).start()


if __name__ == "__main__":
    main()
