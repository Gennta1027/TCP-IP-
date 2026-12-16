# 專題名稱：猜字競技場

## 作者:   
- 張弼鈞 - 11403002A  
- 謝旻翰 - 11403047A  
- 陳識凱 - 11403142A

## 專題簡介:  
本專題「猜字競技場（QuizArena）」是一套雙人即時連線英文單字搶答競技遊戲。  系統採用 Client-Server 主從式架構，支援本機（127.0.0.1）與區域網路（0.0.0.0）跨電腦連線，當兩位玩家先後連線進入伺服器大廳並完成配對後，系統會自動開啟對戰房間，從題庫隨機抽選單字並發送中文釋義給雙方，玩家需在限時內輸入正確的英文單字進行搶答，最終依據總得分判定勝負並提供個人錯題。

## 功能特色:  
- 即時 1v1 搶答機制：  
	- 玩家連線進入伺服器大廳後自動進行雙人配對開局，每回合率先輸入正確英文單字（不分大小寫）的玩家搶下 1 分，答錯則可在該回合時間內重複嘗試作答。  
- 雙重限時與逾時控制：
  - 對戰設有整場總限時（程式設定 TOTAL_SEC = 210 秒，開局提示訊息為 3 分鐘）與單題作答限時（程式設定 ROUND_SEC = 30 秒，提示訊息為 15 秒），若單題逾時無人答對則不計分並公佈正解，隨即進入下一題。  
- 隨機不重複出題：
  - 伺服器透過 WordManager 從 data/words.json 題庫中隨機抽題，並記錄該場已出過的單字以避免短期重複，直到題庫全數出完後才會重新循環。  
- 動態擴充題庫與熱門統計：
  - 玩家在終端機輸入 /add 單字|中文 可即時新增題目並寫入 words.json 持久化保存；輸入 /stats 可查詢系統累計出題次數最多的前 5 名熱門單字。  
- 完整對戰結算與錯題本：
  - 對戰結束（時間到或任一方斷線）時，系統自動結算雙方分數、判定優勝者或平手，並條列顯示每位玩家在該場答錯或逾時的單字、中文釋義與錯誤作答內容。  
  
## 系統架構  
- 專案目錄與模組職責  
		- QuizArena/server/server.py：伺服器核心程式，包含三個主要類別：  
		- QuizServer：負責建立 TCP 監聽（SOCK_STREAM）、管理大廳等待席位（waiting）與目前對戰房間（room），並為每位連入的玩家建立獨立處理執行緒。  
		- MatchRoom：負責單場 1v1 對戰的狀態管理，包含單調時鐘計時（time.monotonic()）、回合同步事件（threading.Event）、搶答競爭鎖定（threading.Lock）、斷線偵測與賽後結算。  
- ClientConn：封裝玩家名稱與 Socket 連線，透過獨立的 send_lock 確保多執行緒同時發送封包時不會產生資料交錯。  
		- QuizArena/server/protocol.py：定義應用層通訊協定與封包收發函式 send_json() 及 recv_json()。  
		- QuizArena/server/word_manager.py：包含 WordManager（執行緒安全的題庫載入、新增存檔、不重複隨機抽題與出題次數統計）與 MatchResult（即時計分、錯題去重記錄與勝負結算摘要）。  
		- QuizArena/client/client.py：玩家端程式，採雙執行緒架構，主執行緒負責讀取鍵盤輸入並解析指令，背景執行緒 listener 持續監聽並顯示伺服器推播的訊息。  
		- QuizArena/data/words.json：JSON 格式的單字題庫檔，內建 algorithm、cost、finish、variable、internet 等 10 組初始單字與中文釋義。
## 系統運作流程圖  
	
		+-------------------+         TCP Socket (Port 1060)         +-------------------+
		|   Client 1 (玩家)  | <====================================> |                   |
		|  - 主執行緒: 輸入   |        JSON + '\n' 雙向訊息串流         |    QuizServer     |
		|  - 背景執行緒: 監聽 |                                        |  - 大廳配對管理    |
		+-------------------+                                         |  - 指令分派處理    |
                                                      		     +---------+---------+
		+-------------------+         TCP Socket (Port 1060)                    | 配對成功開啟房間 
		|   Client 2 (玩家)  | <====================================>           v
		|  - 主執行緒: 輸入   |        JSON + '\n' 雙向訊息串流         +-------------------+
		|  - 背景執行緒: 監聽 |                                        |     MatchRoom     |
		+-------------------+                                         |  - 回合計時與搶答  |
                                                              	       |  - 廣播題目與結算  |
                                                          		       +---------+---------+
                                                                                 | 抽題 / 統計 / 存檔
                                                                  			     v
                                                             		  +-------------------+
                                                            		  |    WordManager    |
                                                           		      |  (data/words.json)|
                                                           		      +-------------------+
															 

協定設計  
	1. 訊息格式與黏包處理	  
	本系統在 TCP 傳輸層之上，採用 UTF-8 編碼的 JSON + 換行符（\n） 作為應用層訊息邊界（Newline-delimited JSON）。  
	由於 TCP 屬於位元組串流（Stream）協定，連續發送多筆資料時可能發生「黏包（多個 JSON 黏在一起）」或「半包（單一 JSON 被拆成多次 recv）」現象。為此，protocol.py 中的recv_json() 為每個連線維護一個 bytearray 緩衝區，持續讀取網路資料並尋找 \n 分隔符，每次僅切出一筆完整的 JSON 字串進行 json.loads() 解析，確保封包邊界精準無誤。  
	2. 訊息類型與 JSON 範例  
	Client → Server（客戶端請求）:   
		加入大廳 (join)：連線建立後送出玩家暱稱。  
		{  
		"type": "join", "name": "Player1"  
		}  
		提交搶答 (answer)：玩家直接輸入英文單字作答。  
		{  
		"type": "answer", "text": "algorithm"  
		}  
		新增單字 (add_word)：玩家輸入 /add 單字|中文 擴充題庫。  
		{  
		"type": "add_word", "word": "socket", "meaning": "通訊端"  
		}  
		查詢統計 (stats)：玩家輸入 /stats 查詢熱門單字出題次數。  
		{  
		"type": "stats"  
		}  
	Server → Client（伺服器回應與廣播）：  
		系統提示 (info)：通知大廳等待狀態、答錯提示或指令執行結果。  
		{  
		"type": "info", "message": "歡迎 Player1，等待另一位玩家..."  
		}  
		發送新題目 (question)：向房間內兩位玩家廣播當前回合數、中文釋義與剩餘秒數。  
		{  
		"type": "question", "round": 1, "meaning": "演算法", "round_sec": 30, "total_left": 210  
		}  
		搶答得分 (win)：廣播該回合答對者、正解與最新比數。  
		{  
		"type": "win", "winner": "Player1", "answer": "algorithm", "meaning": "演算法", "scores": {"Player1": 1, "Player2": 0}, "total_left": 198  
		}  
		回合逾時 (timeout)：單題限時內無人答對時公佈正解。  
		{  
		"type": "timeout", "answer": "algorithm", "meaning": "演算法", "scores": {"Player1": 0, "Player2": 0}, "total_left": 180  
		}  
		對戰結束 (game_over)：傳送結束原因、優勝者、最終比分與雙方錯題紀錄。  
		{  
		"type": "game_over", "reason": "3 分鐘時間到！", "winner": "Player1", "is_tie": false, "scores": {"Player1": 3, "Player2": 1}, "wrong": {"Player1": [], "Player2": [{"word": "algorithm", "meaning": "演算法", "guess": "(逾時)"}]}  
		}  
		錯誤通知 (error)：當協定握手失敗或房間已滿時通知客戶端並斷開連線。  
		{  
		"type": "error", "message": "已有兩位玩家對戰中，請稍後再試。"  
		}  
  
安裝與執行  
	需求  
	- Python 3.7+  
	
測試結果:  
[放入測試截圖與數據]  

未來改進方向  
- 支援多房間並行對戰
- 統一前後端計時參數顯示
- 擴充題庫難度分級與字母提示
- 圖形化使用者介面（GUI）

參考資料  
- Foundations of Python Network Programming  
- [其他參考]
