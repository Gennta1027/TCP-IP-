#!/usr/bin/env python3
"""1v1 單字搶答客戶端（支援賽前選種類、新增/刪除指定種類單字、安全退出）"""

# ==========================================
# 【可在此直接修改預設伺服器 IP 與 PORT】
# DEFAULT_SERVER_IP = "127.0.0.1"  # 跨電腦連線時可改成伺服器 IP，或執行時直接輸入
# DEFAULT_PORT = 1060              # 預設埠號 1060
# ==========================================
DEFAULT_SERVER_IP = "127.0.0.1"
DEFAULT_PORT = 1060

import msvcrt
import socket
import threading
import time
from typing import List

from server.protocol import recv_json, send_json


def show_gameover(msg: dict) -> None:
    print("\n" + "=" * 45)
    print(f"對戰結束：{msg.get('reason', '')}")
    if msg.get("is_tie"):
        print("結果：平手！")
    else:
        print(f"優勝者：{msg.get('winner')}")

    print("\n得分：", msg.get("scores", {}))
    wrong_map = msg.get("wrong", {})
    for player, items in wrong_map.items():
        print(f"\n【{player} 的錯題】")
        if not items:
            print("  無錯題")
        for i, item in enumerate(items, 1):
            print(f"  {i}. {item['word']}（{item['meaning']}）— 你的作答：{item['guess']}")
    print("=" * 45 + "\n")


class ConsoleBox:
    """避免伺服器推播與使用者打字互相干擾，並在切題時重繪提示"""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.buf: List[str] = []
        self.prompt = "輸入 > "

    def print_msg(self, text: str, clear_typing: bool = False) -> None:
        with self.lock:
            if clear_typing:
                self.buf.clear()
            print("\r" + " " * 95 + "\r", end="")
            print(text)
            print(f"{self.prompt}{''.join(self.buf)}", end="", flush=True)

    def refresh_input(self) -> None:
        with self.lock:
            print("\r" + " " * 95 + "\r", end="")
            print(f"{self.prompt}{''.join(self.buf)}", end="", flush=True)


def listener(sock: socket.socket, stop: threading.Event, box: ConsoleBox) -> None:
    recv_buf = bytearray()
    try:
        while not stop.is_set():
            msg = recv_json(sock, recv_buf)
            mtype = msg.get("type")

            if mtype == "info":
                box.print_msg(f"\n[提示] {msg.get('message', '')}")
            elif mtype == "choose_category":
                box.print_msg(f"\n{msg.get('message', '')}", clear_typing=True)
            elif mtype == "question":
                box.print_msg(
                    f"\n--- 第 {msg['round']} 題 [{msg.get('category', '')}]"
                    f"（本題 {msg['round_sec']} 秒｜總剩餘 {msg['total_left']} 秒）---\n"
                    f"中文提示：{msg['meaning']}",
                    clear_typing=True,
                )
            elif mtype == "win":
                box.print_msg(
                    f"\n[答對] '{msg['winner']}' 搶下 1 分！正解：{msg['answer']}（{msg['meaning']}）\n"
                    f"比數：{msg['scores']}｜總剩餘 {msg['total_left']} 秒",
                    clear_typing=True,
                )
            elif mtype == "timeout":
                box.print_msg(
                    f"\n[超時] 15 秒無人答對（不計分），正解：{msg['answer']}（{msg['meaning']}）\n"
                    f"比數：{msg['scores']}｜總剩餘 {msg['total_left']} 秒",
                    clear_typing=True,
                )
            elif mtype == "game_over":
                with box.lock:
                    box.buf.clear()
                    print("\r" + " " * 95 + "\r", end="")
                    show_gameover(msg)
                    print(f"{box.prompt}", end="", flush=True)
            elif mtype == "error":
                box.print_msg(f"\n[錯誤] {msg.get('message', '')}", clear_typing=True)
                stop.set()
                break
    except (EOFError, ConnectionResetError, OSError):
        if not stop.is_set():
            box.print_msg("\n已與伺服器中斷連線。", clear_typing=True)
    finally:
        stop.set()


def ask_connect_info() -> tuple[str, int, str]:
    ip_in = input(f"請輸入伺服器 IP [預設 {DEFAULT_SERVER_IP}]：").strip()
    port_in = input(f"請輸入伺服器 PORT [預設 {DEFAULT_PORT}]：").strip()
    name_in = input("請輸入你的暱稱 [預設 Player]：").strip()

    host = ip_in if ip_in else DEFAULT_SERVER_IP
    try:
        port = int(port_in) if port_in else DEFAULT_PORT
    except ValueError:
        print(f"PORT 格式錯誤，改用預設 {DEFAULT_PORT}")
        port = DEFAULT_PORT
    name = name_in if name_in else "Player"
    return host, port, name


def main() -> None:
    host, port, name = ask_connect_info()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    stop = threading.Event()
    box = ConsoleBox()

    try:
        sock.connect((host, port))
    except OSError as e:
        print(f"連線失敗：{e}")
        return

    send_json(sock, {"type": "join", "name": name})
    threading.Thread(target=listener, args=(sock, stop, box), daemon=True).start()

    box.print_msg(
        "已連線！直接打字搶答 | '/add 單字|中文|[1/2/3]' 新增 | '/del 單字|[1/2/3]' 刪除 | '/stats' 統計 | '/quit' 離開"
    )

    try:
        while not stop.is_set():
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch == "\x03":
                    break
                if ch in ("\r", "\n"):
                    with box.lock:
                        line = "".join(box.buf).strip()
                        box.buf.clear()
                        print("\r" + " " * 95 + "\r", end="")
                        print(f"{box.prompt}", end="", flush=True)

                    if not line:
                        continue
                    if line.lower() == "/quit":
                        try:
                            send_json(sock, {"type": "quit"})
                        except OSError:
                            pass
                        stop.set()
                        break
                    if line.lower() == "/stats":
                        send_json(sock, {"type": "stats"})
                        continue
                    if line.startswith("/add "):
                        parts = [x.strip() for x in line[5:].split("|", 2)]
                        if len(parts) >= 2 and parts[0] and parts[1]:
                            payload = {
                                "type": "add_word",
                                "word": parts[0],
                                "meaning": parts[1],
                            }
                            if len(parts) == 3 and parts[2]:
                                payload["category"] = parts[2]
                            send_json(sock, payload)
                        else:
                            box.print_msg(
                                "[提示] 用法：/add 單字|中文釋義|[1(天氣)/2(生物)/3(電子產品)]"
                            )
                        continue
                    if line.startswith("/del "):
                        parts = [x.strip() for x in line[5:].split("|", 1)]
                        word = parts[0] if parts else ""
                        if word:
                            payload = {
                                "type": "del_word",
                                "word": word,
                            }
                            if len(parts) == 2 and parts[1]:
                                payload["category"] = parts[1]
                            send_json(sock, payload)
                        else:
                            box.print_msg(
                                "[提示] 用法：/del 單字|[1(天氣)/2(生物)/3(電子產品)]"
                            )
                        continue

                    send_json(sock, {"type": "answer", "text": line})
                elif ch == "\b":
                    with box.lock:
                        if box.buf:
                            box.buf.pop()
                    box.refresh_input()
                elif ch in ("\x00", "\xe0"):
                    if msvcrt.kbhit():
                        msvcrt.getwch()
                else:
                    if ch.isprintable():
                        with box.lock:
                            box.buf.append(ch)
                        box.refresh_input()
            else:
                time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        sock.close()
        print("\n連線已關閉。")


if __name__ == "__main__":
    main()
