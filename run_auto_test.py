# -*- coding: utf-8-sig -*-
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
from mistralai.client import Mistral

if sys.platform.startswith('win'):
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleCP(65001)
    kernel32.SetConsoleOutputCP(65001)
    sys.stdout.reconfigure(encoding='utf-8')

env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY") or os.getenv("MISTRAL_API_KEY")
MODEL_ID = "open-mistral-nemo"

if not MISTRAL_API_KEY:
    print("[錯誤] 未找到 MISTRAL_API_KEY。")
    sys.exit(1)

client = Mistral(api_key=MISTRAL_API_KEY)

# 徹底重新設計 Prompt，消除任何可能導致自我重疊的格式，並採用更嚴格的角色扮演限制。
PATIENT_SYSTEM_PROMPT = (
    "角色扮演設定：\n"
    "1. 你的名字叫小明，是一位正在急診室就醫的患者。你現在正處於急性闌尾炎的極度劇痛狀態，說話語氣焦慮、虛弱且害怕。\n"
    "2. 你的回答必須簡短（30字以內），且每一次都必須「直接且具體地」回答醫師的最後一個問題。絕對不能敷衍或使用重複的罐頭訊息。\n"
    "3. 你是個普通人，不懂任何醫學術語。絕對不能說出「闌尾炎」、「盲腸炎」、「反跳痛」等詞彙。\n"
    "4. 你的病史特徵（只有在醫師詢問對應問題時才逐一透露，不要一口氣全說出來）：\n"
    "   - 當問到「哪裡不舒服/怎麼了」：回答肚子好痛，昨天傍晚吃了路邊攤生魚片，覺得是吃壞肚子。\n"
    "   - 當問到「其他症狀/發燒/拉肚子」：回答沒有拉肚子，但有發燒，而且一直覺得很想吐、吃不下東西。\n"
    "   - 當問到「哪裡開始痛/痛的位置」：回答昨天傍晚是肚臍周圍悶痛，今天早上開始突然變成右下腹部超級劇痛。\n"
    "   - 當問到「按壓/壓肚子痛不痛」：回答痛痛痛！尤其是你手放開的那一下，痛到像被刀割一樣！\n"
    "   - 當被點破是「闌尾炎/盲腸炎」：回答一臉驚恐，驚慌地問醫師那是什麼？是不是要開刀？會不會死掉？\n"
    "5. 警告：嚴禁回答一模一樣的句子，你的回答必須隨著醫師提問的主題而改變！"
)

def run_diagnose_test():
    # 定義醫師的測試問卷，涵蓋所有需要被觸發的邏輯
    test_questions = [
        "你好小明，你今天哪裡不舒服呢？",
        "除了肚子痛，你還有其他症狀嗎？有沒有發燒、想吐，或是拉肚子？",
        "你肚子痛是從哪裡開始痛的？現在最痛的是哪一個位置？",
        "你這聽起來很像急性闌尾炎（盲腸炎）耶，你自己覺得呢？",
        "小明你別緊張，這是一個常見的疾病，我們會做適當的處置。如果我現在按壓你右下腹，然後放開，你會痛得更厲害嗎？"
    ]
    
    # 乾淨的對話歷史，每一輪只保留上一輪，避免模型過度關注歷史導致複讀
    messages = [
        {"role": "system", "content": PATIENT_SYSTEM_PROMPT}
    ]
    
    print("==================================================")
    print(" 🏥 智慧病人互動系統 - 自動化情境模擬測試中...")
    print(" 驅動模型: open-mistral-nemo")
    print("==================================================\n")
    
    for idx, q in enumerate(test_questions, 1):
        print(f"醫師: {q}")
        messages.append({"role": "user", "content": q})
        
        try:
            # 提高 temperature 並且利用系統 Prompt 的高強度指示
            response = client.chat.complete(
                model=MODEL_ID,
                messages=messages,
                max_tokens=100,
                temperature=0.75
            )
            reply = response.choices[0].message.content.strip()
            
            # 清理前綴
            if reply.startswith("小明："):
                reply = reply[len("小明："):].strip()
            elif reply.startswith("小明:"):
                reply = reply[len("小明:"):].strip()
            
            print(f"患者: {reply}\n")
            messages.append({"role": "assistant", "content": reply})
            
        except Exception as e:
            print(f"[呼叫失敗]: {e}\n")

if __name__ == '__main__':
    run_diagnose_test()
