#!/usr/bin/env python3
"""1v1 單字搶答客戶端"""

# ==========================================
# 【可在此直接修改預設伺服器 IP 與 PORT】
# DEFAULT_SERVER_IP = "127.0.0.1"  # 跨電腦連線時可改成伺服器 IP，或執行時直接輸入
# DEFAULT_PORT = 1060              # 預設埠號 1060
# ==========================================
DEFAULT_SERVER_IP = "127.0.0.1"
DEFAULT_PORT = 1060

import socket
import threading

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


def listener(sock: socket.socket, stop: threading.Event) -> None:
    buf = bytearray()
    try:
        while not stop.is_set():
            msg = recv_json(sock, buf)
            mtype = msg.get("type")

            if mtype == "info":
                print(f"\n[提示] {msg.get('message', '')}")
            elif mtype == "question":
                print(
                    f"\n--- 第 {msg['round']} 題（本題 {msg['round_sec']} 秒｜總剩餘 {msg['total_left']} 秒）---"
                )
                print(f"中文提示：{msg['meaning']}")
                print("輸入單字按 Enter 搶答：")
            elif mtype == "win":
                print(
                    f"\n[答對] '{msg['winner']}' 搶下 1 分！正解：{msg['answer']}（{msg['meaning']}）"
                )
                print(f"比數：{msg['scores']}｜總剩餘 {msg['total_left']} 秒")
            elif mtype == "timeout":
                print(
                    f"\n[超時] 15 秒無人答對（不計分），正解：{msg['answer']}（{msg['meaning']}）"
                )
                print(f"比數：{msg['scores']}｜總剩餘 {msg['total_left']} 秒")
            elif mtype == "game_over":
                show_gameover(msg)
            elif mtype == "error":
                print(f"\n[錯誤] {msg.get('message', '')}")
                stop.set()
                break
    except (EOFError, ConnectionResetError, OSError):
        if not stop.is_set():
            print("\n已與伺服器中斷連線。")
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

    try:
        sock.connect((host, port))
    except OSError as e:
        print(f"連線失敗：{e}")
        return

    send_json(sock, {"type": "join", "name": name})
    threading.Thread(target=listener, args=(sock, stop), daemon=True).start()

    print("指令：直接打英文單字搶答 | '/add 單字|中文' 新增單字 | '/stats' 看統計 | '/quit' 離開")

    try:
        while not stop.is_set():
            line = input().strip()
            if stop.is_set() or not line:
                continue
            if line.lower() == "/quit":
                stop.set()
                break
            if line.lower() == "/stats":
                send_json(sock, {"type": "stats"})
                continue
            if line.startswith("/add "):
                parts = [x.strip() for x in line[5:].split("|", 1)]
                if len(parts) == 2 and parts[0] and parts[1]:
                    send_json(sock, {"type": "add_word", "word": parts[0], "meaning": parts[1]})
                else:
                    print("[提示] 用法：/add 單字|中文釋義")
                continue
            send_json(sock, {"type": "answer", "text": line})
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop.set()
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        sock.close()


if __name__ == "__main__":
    main()