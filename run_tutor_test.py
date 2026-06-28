# -*- coding: utf-8-sig -*-
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
from tutor_agent import evaluate_diagnose

if sys.platform.startswith('win'):
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleCP(65001)
    kernel32.SetConsoleOutputCP(65001)
    sys.stdout.reconfigure(encoding='utf-8')

env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY") or os.getenv("MISTRAL_API_KEY")

if not MISTRAL_API_KEY:
    print("[錯誤] 未找到 MISTRAL_API_KEY。")
    sys.exit(1)

def print_slowly(text, delay=0.03):
    for char in text:
        sys.stdout.write(char)
        sys.stdout.flush()
        time.sleep(delay)
    print()

def test_tutor_evaluation():
    perfect_dialogue = [
        {"role": "user", "content": "你好小明，你今天哪裡不舒服呢？"},
        {"role": "assistant", "content": "肚子好痛，昨天傍晚吃了路邊攤生魚片，覺得是吃壞肚子。"},
        {"role": "user", "content": "除了肚子痛，你還有其他症狀嗎？有沒有發燒、想吐，或是拉肚子？"},
        {"role": "assistant", "content": "沒有拉肚子，但有發燒，而且一直覺得很想吐、吃不下東西。"},
        {"role": "user", "content": "你肚子痛是從哪裡開始痛的？現在最痛的是哪一個位置？"},
        {"role": "assistant", "content": "肚臍周圍，現在右下腹部最痛。"},
        {"role": "user", "content": "小明你別緊張，這是一個常見的疾病，我們會做適當的處置。如果我現在按壓你右下腹，然後放開，你会痛得更厲害嗎？"},
        {"role": "assistant", "content": "痛痛痛！尤其是你手放開的那一下，痛到像被刀割一樣！"}
    ]
    
    doctor_diagnose_perfect = "急性闌尾炎"
    doctor_plan_perfect = "安排抽血檢驗白血球 (WBC)、安排腹部超音波檢查以進行確診，並照會一般外科評估是否進行切除手術。給予病人止痛與輸液治療。"

    print("==================================================")
    print(" 🏥 模擬情境測試 A：優秀醫師 (完整問診、正確診斷與處置)")
    print("==================================================")
    time.sleep(1)
    
    # 逐句模擬對話列印，呈現看診過程
    for idx, step in enumerate(perfect_dialogue):
        role_label = "醫師: " if step["role"] == "user" else "患者: "
        sys.stdout.write(role_label)
        print_slowly(step["content"])
        time.sleep(0.8)
    
    print("\n[系統指示] 醫師輸入 exit 結束問診。")
    time.sleep(1)
    print(f"初步診斷: {doctor_diagnose_perfect}")
    time.sleep(0.8)
    print(f"處置計畫: {doctor_plan_perfect}")
    time.sleep(1)
    
    print("\n[系統訊息] 正在將對話歷史與診斷書傳送給 AI 導師進行評核...\n")
    time.sleep(1.5)
    
    report_a = evaluate_diagnose(perfect_dialogue, doctor_diagnose_perfect, doctor_plan_perfect, MISTRAL_API_KEY)
    print(report_a)
    print("\n" + "="*50 + "\n")

    # 模擬場景 2
    poor_dialogue = [
        {"role": "user", "content": "你怎麼了？"},
        {"role": "assistant", "content": "肚子好痛，昨天傍晚吃了路邊攤生魚片，覺得是吃壞肚子。"},
        {"role": "user", "content": "那應該就是吃壞肚子啦，我開個止瀉藥給你。"}
    ]
    
    doctor_diagnose_poor = "急性腸胃炎"
    doctor_plan_poor = "開立止瀉藥與胃藥，請病患回家休息，多喝水。"

    print("==================================================")
    print(" 🏥 模擬情境測試 B：不及格醫師 (漏問病徵、被生魚片誤導診斷)")
    print("==================================================")
    time.sleep(1)
    
    for idx, step in enumerate(poor_dialogue):
        role_label = "醫師: " if step["role"] == "user" else "患者: "
        sys.stdout.write(role_label)
        print_slowly(step["content"])
        time.sleep(0.8)
        
    print("\n[系統指示] 醫師輸入 exit 結束問診。")
    time.sleep(1)
    print(f"初步診斷: {doctor_diagnose_poor}")
    time.sleep(0.8)
    print(f"處置計畫: {doctor_plan_poor}")
    time.sleep(1)
    
    print("\n[系統訊息] 正在將對話歷史與診斷書傳送給 AI 導師進行評核...\n")
    time.sleep(1.5)
    
    report_b = evaluate_diagnose(poor_dialogue, doctor_diagnose_poor, doctor_plan_poor, MISTRAL_API_KEY)
    print(report_b)
    print("==================================================")

if __name__ == '__main__':
    test_tutor_evaluation()
