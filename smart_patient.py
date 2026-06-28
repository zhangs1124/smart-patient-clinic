import uuid
import sys
from datetime import datetime
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stdin, 'reconfigure'):
    sys.stdin.reconfigure(encoding='utf-8-sig')
from pathlib import Path
import json, os
from tutor_agent import evaluate_diagnose
from symptom_analyzer import analyze_patient_reply, generate_tutor_suggestion
from mistralai.client import Mistral
from dotenv import load_dotenv

# 建議日誌目錄，確保 UTF-8-BOM 編碼
SUGGESTION_LOG_DIR = Path(__file__).parent / "suggestion_logs"
SUGGESTION_LOG_DIR.mkdir(parents=True, exist_ok=True)

def _write_session_suggestions(suggestions: set):
    """將本次對話產生的所有導師建議寫入唯一檔案，UTF-8-BOM。"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:8]
    log_path = SUGGESTION_LOG_DIR / f"suggestions_{timestamp}_{unique_id}.log"
    with open(log_path, "w", encoding="utf-8-sig") as f:
        for s in suggestions:
            f.write(s + "\n")
    print(f"[系統訊息] 已將本次建議寫入: {log_path}")

env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY") or os.getenv("MISTRAL_API_KEY")
MODEL_ID = "open-mistral-nemo"

if not MISTRAL_API_KEY:
    print("[錯誤] 未找到 MISTRAL_API_KEY，請確認環境變數已設定。")
    sys.exit(1)

client = Mistral(api_key=MISTRAL_API_KEY)

def load_scenario(filename):
    scenario_path = Path(__file__).parent / 'patient_scenarios' / filename
    try:
        with open(scenario_path, 'r', encoding='utf-8-sig') as f:
            return f.read()
    except Exception as e:
        print(f"[系統錯誤] 無法讀取劇本檔案 {filename}: {e}")
        sys.exit(1)

PATIENT_SYSTEM_PROMPT = (
    "【核心扮演警告：你只能扮演患者，絕對不能扮演醫師。】\n"
    "你是患者「小明」（Assistant），對面說話的是「醫師」（User）。你絕對不能反問醫生任何醫學檢查問題，也絕對不能稱呼醫生為小明。\n"
    "【重要防重複限制】：請務必認真且精確地回答醫師的每一個提問，並根據劇本中的病史事實（如疼痛持續時間、轉移部位、食慾、是否嘔吐等）進行如實回答。嚴禁連續回覆完全相同的內容，或在面對不同提問時使用完全相同的字句。\n\n"
    + load_scenario('xiaoming_appendicitis.md')
)


def chat_with_patient():
    print("==================================================")
    print("  🏥 智慧病人互動系統 - 專業級臨床問診測試開始 (輸入 'exit' 結束)")
    print("  角色：急性闌尾炎的研究生小明 (由 Mistral AI 驅動)")
    print("  劇本來源：patient_scenarios/xiaoming_appendicitis.md")
    print("==================================================\n")
    
    # 建立本次對話專屬的 session log 檔案 (UTF-8-BOM)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_id = uuid.uuid4().hex[:8]
    session_log_path = SUGGESTION_LOG_DIR / f"session_{timestamp}_{unique_id}.log"
    
    # 初始化日誌寫入
    with open(session_log_path, "w", encoding="utf-8-sig") as f:
        f.write("==================================================\n")
        f.write(f"🏥 智慧病人問診 Session 開始: {datetime.now().isoformat()}\n")
        f.write("==================================================\n\n")

    dialogue_history = []
    
    # 用於發送給 API 的訊息列表，初始化加入系統設定
    api_messages = [
        {"role": "system", "content": PATIENT_SYSTEM_PROMPT}
    ]
    
    while True:
        try:
            user_input = input("醫師: ")
        except KeyboardInterrupt:
            break
        except EOFError:
            # 當 stdin EOF（如管道輸入）時，結束對話
            break
        
        if user_input.strip().lower() in {'exit', 'quit'}:
            print("\n--------------------------------------------------")
            print("  📋 問診對話結束，請提交您的臨床診斷書：")
            print("--------------------------------------------------")
            doctor_diagnose = input("初步診斷 (例如: 急性闌尾炎): ")
            doctor_plan = input("處置計畫 (例如: 抽血檢查白血球、做超音波): ")
            
            print("\n[系統訊息] 正在將對話歷史與診斷書傳送給 AI 導師進行評核...")
            # 產生症狀分析摘要（若有）
            log_path = Path(__file__).parent / 'symptom_log.jsonl'
            symptom_summary = ''
            if log_path.exists():
                with open(log_path, 'r', encoding='utf-8-sig') as f:
                    lines = [json.loads(line) for line in f if line.strip()]
                # 簡單列點摘要
                parts = []
                for i, a in enumerate(lines, 1):
                    parts.append(f"第{i}次分析: 痛部位={a.get('pain_location','-')}, 疼痛分數={a.get('pain_score','-')}, 紅旗={', '.join(a.get('red_flags',[])) or '無'}")
                symptom_summary = "\n".join(parts)
            # 呼叫導師評分，傳入症狀摘要
            report = evaluate_diagnose(dialogue_history, doctor_diagnose, doctor_plan, MISTRAL_API_KEY, MODEL_ID, symptom_summary=symptom_summary)
            print("\n" + report + "\n")
            
            # 寫入最終評核報告到 Session Log 中
            with open(session_log_path, "a", encoding="utf-8-sig") as f:
                f.write("==================================================\n")
                f.write("📋 醫師提交診斷:\n")
                f.write(f"初步診斷: {doctor_diagnose}\n")
                f.write(f"處置計畫: {doctor_plan}\n\n")
                f.write("🏥 臨床問診評核報告:\n")
                f.write(f"{report}\n")
                f.write("==================================================\n")
            
            print(f"[系統訊息] 本次完整對話紀錄與導師建議已存入: {session_log_path}")
            break
            
        if not user_input.strip():
            continue
            
        # 歷史紀錄保存原始輸入
        dialogue_history.append({"role": "user", "content": user_input})
        
        # 發送給 API 時改用乾淨的標準格式，避免角色前綴導致模型產生復讀機行為
        api_messages.append({"role": "user", "content": user_input})
        
        # 寫入 Session Log
        with open(session_log_path, "a", encoding="utf-8-sig") as f:
            f.write(f"醫師: {user_input}\n")
            
        print("患者: ", end="", flush=True)
        
        try:
            response = client.chat.complete(
                model=MODEL_ID,
                messages=api_messages,
                max_tokens=100,
                temperature=0.6 # 稍微降低溫度，減少角色發散
            )
            reply = response.choices[0].message.content.strip()
            
            # 清理可能輸出的角色標籤前綴
            for prefix in ["[患者小明]:", "[患者小明]：", "[患者小明的回答]:", "[患者小明的回答]：", "小明:", "小明：", "患者:", "患者："]:
                if reply.startswith(prefix):
                    reply = reply[len(prefix):].strip()
                    
            print(reply)
            print()
            
            # 保存乾淨的回答到歷史紀錄
            dialogue_history.append({"role": "assistant", "content": reply})
            # 二次症狀分析
            analysis = analyze_patient_reply(reply)
            # 產生導師建議 (注意：generate_tutor_suggestion 回傳為 list)
            tutor_suggestions = generate_tutor_suggestion(analysis)
            print("[症狀分析] " + json.dumps(analysis, ensure_ascii=False))
            
            # 顯示與寫入所有產生的導師建議
            tutor_output_str = ""
            for sug in tutor_suggestions:
                print(sug)
                tutor_output_str += f"{sug}\n"
            
            # 寫入 Session Log (包含對話內容、分析結果與導師建議)
            with open(session_log_path, "a", encoding="utf-8-sig") as f:
                f.write(f"患者: {reply}\n")
                f.write(f"[症狀分析]: {json.dumps(analysis, ensure_ascii=False)}\n")
                f.write(f"{tutor_output_str}\n")
                
            # 寫入 symptom_log.jsonl（每行一筆 JSON），包含 tutor_suggestion 欄位
            log_path = Path(__file__).parent / 'symptom_log.jsonl'
            log_entry = analysis.copy()
            log_entry['tutor_suggestion'] = tutor_suggestions
            with open(log_path, 'a', encoding='utf-8-sig') as log_file:
                log_file.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
            # 將分析結果加入歷史（可供導師使用）
            dialogue_history.append({"role": "assistant_analysis", "content": analysis})
            
            # 加入乾淨的回答到 API 訊息，維持標準的對話模式
            api_messages.append({"role": "assistant", "content": reply})
            
        except Exception as e:
            print(f"\n[呼叫 Mistral API 失敗]: {e}")
            with open(session_log_path, "a", encoding="utf-8-sig") as f:
                f.write(f"[錯誤]: 呼叫 Mistral API 失敗: {e}\n\n")

if __name__ == '__main__':
    chat_with_patient()
