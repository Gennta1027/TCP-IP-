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
<img width="2688" height="1512" alt="Gemini_Generated_Image" src="https://github.com/user-attachments/assets/dbaaea14-fcdb-47d8-87a4-d6ef81ba25ae" />


## 協定設計  
### 訊息格式與黏包處理	  
在 TCP 傳輸層之上採用 UTF-8 編碼的 JSON + 換行符（\n） 作為訊息邊界，並透過 recv_json() 的緩衝區切分資料，解決 TCP 黏包與半包問題。  
### 範例
- 玩家加入（Client → Server）：  
  {  
  "type": "join", "name": "Player1"  
  }
- 發送題目（Server → Client）：  
  {  
  "type": "question", "round": 1, "meaning": "演算法", "round_sec": 30, "total_left": 210  
  }
- 提交搶答（Client → Server）：  
  {  
  "type": "answer", "text": "algorithm"  
  }
- 搶答得分（Server → Client）：  
  {  
  "type": "win", "winner": "Player1", "answer": "algorithm", "meaning": "演算法", "scores": {"Player1": 1, "Player2": 0}, "total_left": 198  
  }
- 新增題庫（Client → Server）：  
  {  
  "type": "add_word", "word": "socket", "meaning": "通訊端"  
  }
- 對戰結束（Server → Client）：  
  {  
  "type": "game_over", "reason": "3 分鐘時間到！", "winner": "Player1", "is_tie": false, "scores": {"Player1": 3, "Player2": 1}, "wrong": {...}  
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
