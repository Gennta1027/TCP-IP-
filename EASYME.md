# 專題名稱：猜字競技場

## 作者:   
- 張弼鈞 - 11403002A  
- 謝旻翰 - 11403047A  
- 陳識凱 - 11403142A

## 專題簡介:  
本專題為基於 Python TCP Socket 開發的雙人即時連線英文單字搶答遊戲，預設通訊埠為 1060。兩位玩家連線配對後，系統由題庫隨機發送中文釋義，率先輸入正確英文單字者得 1 分，最終依總分判定勝負並提供錯題回顧。   
## 功能特色:  
- 1v1 即時搶答：
	- 大廳自動雙人配對開局，答題不分大小寫，答錯可於該回合內重複嘗試。
- 雙重限時機制：
	- 具備單題限時與整場總限時，單題逾時無人答對則公佈正解並換題
- 隨機不重複出題：
	- 由 words.json 隨機抽題，單場內避免重複出題
- 即時互動指令：
	- 支援 /add 單字|中文 擴充題庫、/stats 查看前 5 名熱門單字、/quit 離開對戰
- 賽後錯題結算：
	- 對戰結束自動統計得分、判定勝負並條列雙方錯題與錯誤作答內容
  
## 系統架構  
### 專案目錄與模組職責  
```mermaid
flowchart TD
    %% 樣式設定
    classDef client fill:#e1f5fe,stroke:#0288d1,stroke-width:2px,color:#01579b;
    classDef server fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#1b5e20;
    classDef match fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#e65100;
    classDef data fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px,color:#4a148c;
    classDef finish fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#b71c1c;

    %% 系統啟動階段
    subgraph Init ["1. 系統啟動與連線"]
        S_Start(["啟動伺服器 server.py<br>監聽 0.0.0.0:1060"]):::server
        C1["Client 1 連線並傳送 join"]:::client
        C2["Client 2 連線並傳送 join"]:::client
        Lobby{"伺服器大廳配對"}:::server
    end

    S_Start --> C1 --> Lobby
    S_Start --> C2 --> Lobby

    %% 配對與對戰初始化
    subgraph Matchmaking ["2. 配對與對戰初始化"]
        Room["建立 MatchRoom 房間執行緒"]:::match
        Load["WordManager 載入題庫 words.json"]:::data
        Rule["廣播對戰開始: 總限時 210 秒 / 每題 30 秒"]:::match
    end

    Lobby -- "滿 2 人" --> Room
    Room --> Load --> Rule

    %% 回合核心循環
    subgraph RoundLoop ["3. 回合搶答循環 (單題限時 30 秒)"]
        Pick["隨機抽選單字"]:::data
        SendQ["廣播題目: 中文釋義 & 剩餘秒數"]:::match
        Listen{"等待玩家輸入 / 倒數計時"}:::match

        CheckAns{"玩家作答與正解比對?"}:::match
        Correct["率先答對: 該員得 1 分<br>廣播正解與即時比數"]:::match
        Wrong["答錯: 記錯題、提示繼續作答"]:::client
        Timeout["30 秒無人答對: 逾時不計分<br>公佈正解與即時比數"]:::match
    end

    Rule --> Pick
    Pick --> SendQ --> Listen

    %% 作答分支
    Listen -- "收到作答" --> CheckAns
    CheckAns -- "答對" --> Correct
    CheckAns -- "答錯" --> Wrong --> Listen
    Listen -- "超過 30 秒" --> Timeout

    %% 回合結束判定
    subgraph CheckPhase ["4. 遊戲狀態與時間判定"]
        NextRound{"總時間未滿 210 秒<br>且雙方連線正常?"}:::server
        EndReason["判定結束原因:<br>時間到 / 玩家斷線"]:::finish
        GameOver["結算總分、判定勝負<br>編譯錯題本並廣播 game_over"]:::finish
        End(["對戰結束: 顯示得分與錯題回顧"]):::finish
    end

    Correct --> NextRound
    Timeout --> NextRound

    NextRound -- "YES" --> Pick
    NextRound -- "NO" --> EndReason --> GameOver --> End

    %% 輔助指令 (非對戰流程)
    subgraph Commands ["擴充指令 (隨時處理)"]
        CmdAdd["/add 單字|中文<br>新增單字至 words.json"]:::data
        CmdStats["/stats<br>查詢熱門出題統計"]:::data
        CmdQuit["/quit<br>主動斷開連線退出"]:::client
    end

    C1 & C2 -.-> CmdAdd & CmdStats & CmdQuit
```

## 協定設計  
### 訊息格式與黏包處理	  
在 TCP 傳輸層之上採用 UTF-8 編碼的 JSON + 換行符（\n） 作為訊息邊界，並透過 recv_json() 的緩衝區切分資料，解決 TCP 黏包與半包問題。  
### 範例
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
  
## 安裝與執行  
需求  
- Python 3.7+  
	
## 測試結果:  
[放入測試截圖與數據]  

未來改進方向  
- 支援多房間並行對戰
- 統一前後端計時參數顯示
- 擴充題庫難度分級與字母提示
- 圖形化使用者介面（GUI）

參考資料  
- Foundations of Python Network Programming  
- [其他參考]
