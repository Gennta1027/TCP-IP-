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
```mermaid
flowchart TD
    %% 樣式設定
    classDef client fill:#e1f5fe,stroke:#0288d1,stroke-width:2px,color:#01579b;
    classDef server fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#1b5e20;
    classDef match fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#e65100;
    classDef data fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px,color:#4a148c;
    classDef finish fill:#ffebee,stroke:#c62828,stroke-width:2px,color:#b71c1c;

    %% 系統啟動階段
    subgraph Init [1. 系統啟動與連線]
        S_Start([啟動伺服器 server.py<br>監聽 0.0.0.0:1060]):::server
        C1[Client 1 連線並傳送 join]:::client
        C2[Client 2 連線並傳送 join]:::client
        Lobby{伺服器大廳配對}:::server
    end

    S_Start --> C1 --> Lobby
    S_Start --> C2 --> Lobby

    %% 配對與對戰初始化
    subgraph Matchmaking [2. 配對與對戰初始化]
        Room[建立 MatchRoom 房間執行緒]:::match
        Load[WordManager 載入題庫 words.json]:::data
        Rule[廣播對戰開始: 總限時 210秒 / 每題 30秒]:::match
    end

    Lobby -- "滿 2 人" --> Room
    Room --> Load --> Rule

    %% 回合核心循環
    subgraph RoundLoop [3. 回合搶答循環 (單題限時 30 秒)]
        Pick[隨機抽選單字 (不重複)]:::data
        SendQ[廣播題目: 中文釋義 & 剩餘秒數]:::match
        Listen{等待玩家輸入 / 倒數計時}:::match
        
        CheckAns{玩家作答與正解比對?}:::match
        Correct[率先答對: 該員得 1 分<br>廣播正解與即時比數]:::match
        Wrong[答錯: 記錯題、提示繼續作答]:::client
        Timeout[30秒無人答對: 逾時不計分<br>公佈正解與即時比數]:::match
    end

    Rule --> Pick
    Pick --> SendQ --> Listen
    
    %% 作答分支
    Listen -- "收到作答" --> CheckAns
    CheckAns -- "答對 (不分大小寫)" --> Correct
    CheckAns -- "答錯" --> Wrong --> Listen
    Listen -- "超過 30 秒" --> Timeout

    %% 回合結束判定
    subgraph CheckPhase [4. 遊戲狀態與時間判定]
        NextRound{總時間未滿 210 秒<br>且雙方連線正常?}:::server
        EndReason[判定結束原因:<br>時間到 / 玩家斷線 / 題庫出完]:::finish
        GameOver[結算總分、判定勝負<br>編譯錯題本並廣播 game_over]:::finish
        End([對戰結束: 顯示得分與錯題回顧]):::finish
    end

    Correct --> NextRound
    Timeout --> NextRound

    NextRound -- "YES" --> Pick
    NextRound -- "NO" --> EndReason --> GameOver --> End

    %% 輔助指令 (非對戰流程)
    subgraph Commands [擴充指令 (隨時處理)]
        CmdAdd["/add 單字|中文<br>新增單字至 words.json"]:::data
        CmdStats["/stats<br>查詢熱門出題統計"]:::data
        CmdQuit["/quit<br>主動斷開連線退出"]:::client
    end

    C1 & C2 -.-> CmdAdd & CmdStats & CmdQuit```
