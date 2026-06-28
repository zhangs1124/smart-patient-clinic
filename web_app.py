# -*- coding: utf-8-sig -*-
import os
import sys
import uuid
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

# 載入環境與專案元件
from tutor_agent import evaluate_diagnose
from symptom_analyzer import analyze_patient_reply, generate_tutor_suggestion
from mistralai.client import Mistral

# 強制設定標準輸出/輸入編碼為 utf-8/utf-8-sig
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if hasattr(sys.stdin, 'reconfigure'):
    sys.stdin.reconfigure(encoding='utf-8-sig')

# 載入環境變數
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY") or os.getenv("MISTRAL_API_KEY")
MODEL_ID = "open-mistral-nemo"

if not MISTRAL_API_KEY:
    print("[錯誤] 未找到 MISTRAL_API_KEY，請確認環境變數已設定。")
    sys.exit(1)

client = Mistral(api_key=MISTRAL_API_KEY)

# 載入劇本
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

# 建議日誌目錄
SUGGESTION_LOG_DIR = Path(__file__).parent / "suggestion_logs"
SUGGESTION_LOG_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="🏥 智慧病人互動系統 API", version="1.0.0")

# 允許 CORS 跨網域存取
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 在記憶體中保存問診 Session
sessions: Dict[str, Dict[str, Any]] = {}

class ChatRequest(BaseModel):
    session_id: str
    message: str
    history: Optional[List[Dict[str, str]]] = None

class EndSessionRequest(BaseModel):
    session_id: str
    diagnose: str
    plan: str

@app.post("/api/session/start")
def start_session():
    """初始化並啟動一個問診會話"""
    session_id = uuid.uuid4().hex
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_log_path = SUGGESTION_LOG_DIR / f"session_{timestamp}_{session_id[:8]}.log"
    
    # 建立日誌標頭
    try:
        with open(session_log_path, "w", encoding="utf-8-sig") as f:
            f.write("==================================================\n")
            f.write(f"🏥 智慧病人問診 Session 開始: {datetime.now().isoformat()}\n")
            f.write("==================================================\n\n")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"無法建立日誌檔案: {e}")

    # 儲存 Session 資訊
    sessions[session_id] = {
        "dialogue_history": [],
        "api_messages": [
            {"role": "system", "content": PATIENT_SYSTEM_PROMPT}
        ],
        "session_log_path": session_log_path,
        "analyses": [],
        "created_at": datetime.now()
    }
    
    return {"session_id": session_id, "status": "started"}

@app.post("/api/chat")
def chat(payload: ChatRequest):
    """處理醫生輸入並獲取病患回覆、症狀分析與導師建議"""
    session_id = payload.session_id
    message = payload.message.strip()
    
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="找不到指定的 Session ID，請重新開始問診。")
        
    session = sessions[session_id]
    
    # 構建 API 訊息列表，包含系統提示、可選的歷史對話與本次訊息
    base_messages = [{"role": "system", "content": PATIENT_SYSTEM_PROMPT}]
    history_msgs: List[Dict[str, str]] = payload.history or []
    # 驗證 history 結構與角色轉換
    mapped_history = []
    for hm in history_msgs:
        if not isinstance(hm, dict) or "role" not in hm or "content" not in hm:
            raise HTTPException(status_code=400, detail="history 必須是 {role, content} 的字典列表")
        # 轉換前端的角色名稱以符合 Mistral API 要求
        role = "user" if hm["role"] == "doctor" else "assistant"
        mapped_history.append({"role": role, "content": hm["content"]})
    api_messages = base_messages + mapped_history + [{"role": "user", "content": message}]
    session["api_messages"] = api_messages
    # 1. 記錄醫生的提問（對話歷史）
    session["dialogue_history"].append({"role": "user", "content": message})
    
    try:
        with open(session["session_log_path"], "a", encoding="utf-8-sig") as f:
            f.write(f"醫師: {message}\n")
    except Exception as e:
        print(f"[警告] 無法寫入對話到日誌: {e}")

    # 2. 呼叫 Mistral 獲取病患回覆
    try:
        try:
            with open(session["session_log_path"], "a", encoding="utf-8-sig") as f:
                f.write(f"[DEBUG API MESSAGES]: {json.dumps(session['api_messages'], ensure_ascii=False)}\n")
        except Exception as ex:
            print(f"[警告] 無法寫入偵錯日誌: {ex}")

        response = client.chat.complete(
            model=MODEL_ID,
            messages=session["api_messages"],
            max_tokens=100,
            temperature=0.6
        )
        reply = response.choices[0].message.content.strip()
        
        # 清理可能輸出的角色標籤前綴
        for prefix in ["[患者小明]:", "[患者小明]：", "[患者小明的回答]:", "[患者小明的回答]：", "小明:", "小明：", "患者:", "患者："]:
            if reply.startswith(prefix):
                reply = reply[len(prefix):].strip()
    except Exception as e:
        error_msg = f"呼叫 Mistral API 失敗: {e}"
        try:
            with open(session["session_log_path"], "a", encoding="utf-8-sig") as f:
                f.write(f"[錯誤]: {error_msg}\n\n")
        except:
            pass
        raise HTTPException(status_code=500, detail=error_msg)

    # 3. 記錄病患的回答
    session["dialogue_history"].append({"role": "assistant", "content": reply})
    session["api_messages"].append({"role": "assistant", "content": reply})

    # 4. 二次症狀分析與導師建議
    analysis = analyze_patient_reply(reply)
    session["analyses"].append(analysis)
    
    tutor_suggestions = generate_tutor_suggestion(analysis)
    
    # 5. 寫入日誌與 symptom_log.jsonl
    try:
        tutor_output_str = "\n".join(tutor_suggestions)
        with open(session["session_log_path"], "a", encoding="utf-8-sig") as f:
            f.write(f"患者: {reply}\n")
            f.write(f"[症狀分析]: {json.dumps(analysis, ensure_ascii=False)}\n")
            f.write(f"{tutor_output_str}\n\n")
            
        # 寫入 symptom_log.jsonl
        log_path = Path(__file__).parent / 'symptom_log.jsonl'
        log_entry = analysis.copy()
        log_entry['tutor_suggestion'] = tutor_suggestions
        log_entry['session_id'] = session_id
        log_entry['timestamp'] = datetime.now().isoformat()
        with open(log_path, 'a', encoding='utf-8-sig') as log_file:
            log_file.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"[警告] 寫入日誌或 JSONL 失敗: {e}")

    return {
        "reply": reply,
        "analysis": analysis,
        "suggestions": tutor_suggestions
    }

@app.post("/api/session/end")
def end_session(payload: EndSessionRequest):
    """提交診斷與處置計畫，生成導師評估報告並關閉 Session"""
    session_id = payload.session_id
    diagnose = payload.diagnose.strip()
    plan = payload.plan.strip()
    
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="找不到指定的 Session ID。")
        
    session = sessions[session_id]
    
    # 產生本次問診的症狀摘要
    parts = []
    for i, a in enumerate(session["analyses"], 1):
        parts.append(
            f"第{i}次分析: 痛部位={a.get('pain_location','-')}, "
            f"疼痛分數={a.get('pain_score','-')}, "
            f"紅旗={', '.join(a.get('red_flags',[])) or '無'}"
        )
    symptom_summary = "\n".join(parts)

    # 呼叫導師評核模組
    try:
        report = evaluate_diagnose(
            dialogue_history=session["dialogue_history"],
            doctor_diagnose=diagnose,
            doctor_plan=plan,
            api_key=MISTRAL_API_KEY,
            model_id=MODEL_ID,
            symptom_summary=symptom_summary
        )
    except Exception as e:
        report = f"【評估模組執行失敗】: {e}"

    # 記錄最終報告至 Session Log
    try:
        with open(session["session_log_path"], "a", encoding="utf-8-sig") as f:
            f.write("==================================================\n")
            f.write("📋 醫師提交診斷:\n")
            f.write(f"初步診斷: {diagnose}\n")
            f.write(f"處置計畫: {plan}\n\n")
            f.write("🏥 臨床問診評核報告:\n")
            f.write(f"{report}\n")
            f.write("==================================================\n")
    except Exception as e:
        print(f"[警告] 無法寫入最終報告至日誌: {e}")

    # 清除 Session 快取以節省記憶體
    del sessions[session_id]

    return {
        "report": report,
        "symptom_summary": symptom_summary
    }

# 掛載前端靜態檔案路徑
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
def redirect_to_index():
    return RedirectResponse(url="/static/index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("web_app:app", host="127.0.0.1", port=8000, reload=True)
