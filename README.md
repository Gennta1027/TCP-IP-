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
  - 對戰設有整場總限時（程式設定 TOTAL_SEC = 180 秒，開局提示訊息為 3 分鐘）與單題作答限時（程式設定 ROUND_SEC = 15 秒），若單題逾時無人答對則不計分並公佈正解，隨即進入下一題。  
- 隨機不重複出題：
  - 伺服器透過 WordManager 從 data/words.json 題庫中隨機抽題，並記錄該場已出過的單字以避免短期重複，直到題庫全數出完後才會重新循環。  
- 動態擴充題庫與熱門統計：
  - 玩家在終端機輸入 '/add 單字|中文|[1、2、3]' 可即時新增題目並寫入 words.json 指定的題庫內持久化保存；輸入 '/stats' 可查詢系統累計出題次數最多的前 5 名熱門單字；輸入 '/del 單字|中文|[1、2、3]' 可即時刪除 words.json 指定的題庫內的單字
- 完整對戰結算與錯題本：
  - 對戰結束（時間到或任一方斷線）時，系統自動結算雙方分數、判定優勝者或平手，並條列顯示每位玩家在該場答錯或逾時的單字、中文釋義與錯誤作答內容。
- 若玩家即時離開和等候：
  - 當其中一位玩家在遊戲途中退出或關閉終端機，留下來的玩家回到大廳等待，等待新玩家加入後才建立 MatchRoom 並進入賽前選單字種類；若只有一位玩家在大廳等候時退出，伺服器會直接清空 self.waiting 並關閉連線。
  
## 系統架構  
- 專案目錄與模組職責  
	- QuizArena/server/server.py為伺服器核心程式，包含三個主要類別：  
	- QuizServer：  
   		負責建立 TCP 監聽（SOCK_STREAM）、管理大廳等待席位（waiting）與目前對戰房間（room），並為每位連入的玩家建立獨立處理執行緒。  
	- MatchRoom：  
   		負責單場 1v1 對戰的狀態管理，包含單調時鐘計時（time.monotonic()）、回合同步事件（threading.Event）、搶答競爭鎖定（threading.Lock）、斷線偵測與賽後結算。  
	- ClientConn：  
   		封裝玩家名稱與 Socket 連線，透過獨立的 send_lock 確保多執行緒同時發送封包時不會產生資料交錯。  
- QuizArena/server/protocol.py：  
  		定義應用層通訊協定與封包收發函式 send_json() 及 recv_json()。  
- QuizArena/server/word_manager.py：  
  		包含 WordManager（執行緒安全的題庫載入、新增存檔、不重複隨機抽題與出題次數統計）與 MatchResult（即時計分、錯題去重記錄與勝負結算摘要）。  
- QuizArena/client/client.py：  
  		玩家端程式，採雙執行緒架構，主執行緒負責讀取鍵盤輸入並解析指令，背景執行緒 listener 持續監聽並顯示伺服器推播的訊息。  
- QuizArena/data/words.json：  
  		JSON 格式的單字題庫檔，內建 algorithm、cost、finish、variable、internet 等 10 組初始單字與中文釋義。
## 系統運作流程圖  
<img width="2688" height="1512" alt="流程圖" src="https://github.com/user-attachments/assets/d30cb740-c478-4b0d-b795-de48649f5850" />

## 通訊協定設計  
傳輸與邊界：  
使用 TCP Socket 確保可靠傳輸；每筆訊息為 UTF-8 編碼的 JSON 物件並以 \n 結尾，接收端以緩衝區切分完整行後解析  
主要訊息類型（type）：  
Client → Server：join（加入大廳）、answer（選類或搶答）、add_word（新增單字）、del_word（刪除單字）、stats（查統計）、quit（退出）  
Server → Client：choose_category（提示選類）、question（推送題目與剩餘時間）、win（有人答對）、timeout（單題逾時）、game_over（結算與錯題）、info / error（提示或錯誤訊息）  
  
## 安裝與執行  
需求  
	- Python 3.7+  
	
## 測試結果:  
玩家連線成功  
<img width="834" height="269" alt="連線成功與選定單字種類" src="https://github.com/user-attachments/assets/7a24be53-b8ab-4fec-8618-5f0914b1653d" />  
  
搶答成功  
<img width="457" height="94" alt="搶答成功" src="https://github.com/user-attachments/assets/2257a68b-f642-4b5d-952d-6be3a7ba464c" />  
  
搶答失敗  
<img width="464" height="137" alt="搶答失敗" src="https://github.com/user-attachments/assets/79d5a2c9-c4eb-4176-847d-3485c18d80b2" />  
  
雙方玩家未答題成功  
<img width="427" height="134" alt="答錯與超時" src="https://github.com/user-attachments/assets/8a799287-cd73-4175-8a04-e1e62f56743b" />  
  
斷線與重新連結  
<img width="589" height="127" alt="斷線與新玩家連線成功" src="https://github.com/user-attachments/assets/95a48906-fe8d-4f78-9893-215c6255c9e0" />  
  
對戰結果  
<img width="463" height="259" alt="對戰結果" src="https://github.com/user-attachments/assets/eca73a14-27b7-4eda-808a-87a22458ea4a" />  

玩家增加單字  
<img width="816" height="657" alt="TCPIP add功能" src="https://github.com/user-attachments/assets/3a4d78b8-3e66-4e35-bf12-9153b2a7127e" />  

玩家刪除單字  
<img width="883" height="643" alt="TCPIP delete功能" src="https://github.com/user-attachments/assets/bba76ddf-d436-4338-ae5b-43287a66285d" />  
  
玩家查詢出現最多次的單字  
<img width="705" height="40" alt="TCPIP stats功能" src="https://github.com/user-attachments/assets/65062bb8-dde1-489d-843c-23268c42cff9" />  
## 未來改進方向  
- 支援多房間並行對戰
- 支援重複對戰
- 統一前後端計時參數顯示
- 擴充題庫難度分級與字母提示
- 圖形化使用者介面（GUI）

## 參考資料  
- Foundations of Python Network Programming  
- [其他參考]
