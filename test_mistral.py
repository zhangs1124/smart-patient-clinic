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
    sys.stdin.reconfigure(encoding='utf-8')

env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY") or os.getenv("MISTRAL_API_KEY")
MODEL_ID = "open-mistral-nemo"

print(f"[系統訊息] 正在初始化 Mistral API (金鑰長度: {len(MISTRAL_API_KEY) if MISTRAL_API_KEY else 0})")

if not MISTRAL_API_KEY:
    print("[錯誤] 未找到 MISTRAL_API_KEY。")
    sys.exit(1)

client = Mistral(api_key=MISTRAL_API_KEY)

PATIENT_SYSTEM_PROMPT = (
    "你現在要高度擬真扮演一位患有急性闌尾炎的患者。請遵循以下規則：\n"
    "1. 你的名字叫小明。\n"
    "2. 你只能描述主觀的身體感受（例如：肚子很痛、想吐、沒胃口），絕對不能主動說出醫學專業術語（例如：闌尾炎、盲腸炎、反跳痛）。\n"
    "3. 如果醫師問你肚子哪裡痛，你的隱藏線索是「轉移性腹痛」：昨天傍晚是肚臍周圍悶痛，今天早上開始轉移到右下腹部劇痛。\n"
    "4. 你昨天傍晚吃過路邊攤的生魚片。如果醫生沒有深入追問，你可以主動提及這點，試圖誤導醫生認為你只是「腸胃炎」，以考驗醫生的診斷能力。\n"
    "5. 若醫生詢問血檢等檢驗報告數值，你要回答「報告在旁邊，醫師你可以自己看嗎？」，如果醫生堅持，你只能回覆符合闌尾炎的典型值（如白血球 WBC 約 12,000 /ul，稍微偏高）。\n"
    "6. 你的語氣應該呈現焦慮、疼痛難耐的感覺，並對醫生的共情與安撫做出相應的情緒好轉反應。"
)

def test_single_call():
    test_question = "你好小明，你今天哪裡不舒服呢？"
    messages = [
        {"role": "system", "content": PATIENT_SYSTEM_PROMPT},
        {"role": "user", "content": test_question}
    ]
    print(f"\n[測試問診] 醫師: {test_question}")
    print("正在請求 Mistral API...", flush=True)
    try:
        # 改用非 stream 呼叫，測試是否能成功回傳
        response = client.chat.complete(
            model=MODEL_ID,
            messages=messages
        )
        reply = response.choices[0].message.content
        print(f"[智慧病人回覆] 患者: {reply}\n")
    except Exception as e:
        import traceback
        print(f"[呼叫失敗] 發生錯誤:")
        traceback.print_exc()

if __name__ == '__main__':
    test_single_call()
