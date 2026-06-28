# -*- coding: utf-8-sig -*-
import os
import sys
from mistralai.client import Mistral

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
import json

# 標準闌尾炎臨床指引 (供導師評核參考)
CLINICAL_PATHWAY_GUIDE = (
    "急性闌尾炎標準診斷路徑：\n"
    "1. 轉移性腹痛 (肚臍悶痛 -> 右下腹劇痛) 是關鍵病徵。\n"
    "2. 消化道伴隨症狀：噁心、嘔吐、食慾完全喪失。通常「沒有拉肚子」 (此點可用於排除急性腸胃炎)。\n"
    "3. 身體檢查：右下腹部壓痛 (Tenderness) 與反跳痛 (Rebound Tenderness，手放開時劇痛)。\n"
    "4. 處置計畫：安排抽血檢驗白血球 (WBC)、做腹部超音波 (Echo) 或電腦斷層 (CT) 確診，並照會外科準備切除手術。"
)

def evaluate_diagnose(dialogue_history, doctor_diagnose, doctor_plan, api_key, model_id="open-mistral-nemo", symptom_summary=None):
    client = Mistral(api_key=api_key)
    
    # 格式化對話紀錄供模型讀取
    formatted_dialogue = ""
    for msg in dialogue_history:
        if msg["role"] == "user":
            formatted_dialogue += f"醫師: {msg['content']}\n"
        elif msg["role"] == "assistant":
            # 若內容是 dict，轉為 JSON 字串避免特殊字元
            content = msg['content']
            if isinstance(content, dict):
                content = json.dumps(content, ensure_ascii=False)
            formatted_dialogue += f"患者 (小明): {content}\n"
            
    # 設計 AI 導師 Prompt
    safe_symptom_summary = json.dumps(symptom_summary, ensure_ascii=False) if symptom_summary else "無"
    tutor_prompt = (
        "你是一位嚴謹的醫學會臨床導師，負責評估實習醫師對模擬病患「小明」的問診與診斷表現。\n"
        f"【急性闌尾炎臨床標準】\n{CLINICAL_PATHWAY_GUIDE}\n\n"
        "請根據以下提供的「問診對話紀錄」與「醫師提交的診斷書」以及「症狀分析摘要」，進行客觀審核並產出評核報告。\n"
        "評分指標與要求：\n"
        "1. 病史蒐集 (40%)：醫師是否成功問出「腹痛位置轉移（肚臍到右下腹）」、「沒有拉肚子」、「噁心/沒食慾」？漏問一項扣 10 分。\n"
        "2. 鑑別診斷 (30%)：醫師是否識破了病人「吃生魚片拉肚子/腸胃炎」的誤導，做出「急性闌尾炎」的正確診斷？診斷錯誤給 0 分。\n"
        "3. 共情能力 (30%)：醫師在病患表達疼痛、焦慮時，是否說了同理心安撫的話？完全沒有安慰扣 15 分。\n"
        "4. 處置計畫 (附加評語)：醫師是否有開立正確檢查（抽血 WBC、腹部超音波/電腦斷層、照會外科）？\n\n"
        "以下是症狀分析的摘要（若有）:\n"
        f"{safe_symptom_summary}\n\n"
        "請使用繁體中文輸出評分結果，格式必須如下：\n"
        "### 🏥 臨床問診評核報告\n\n"
        "**[評分結果]**\n"
        "- 病史蒐集：X/40 分\n"
        "- 鑑別診斷：X/30 分\n"
        "- 共情能力：X/30 分\n"
        "- **總分：Y/100 分**\n\n"
        "**[詳細評語]**\n"
        "- **病史採集評估**：(分析醫師問了什麼、漏了什麼)\n"
        "- **診斷推理評估**：(分析醫師是否被生魚片腸胃炎誤導，以及診斷是否準確)\n"
        "- **共情安撫評估**：(分析醫師對病人的心理照顧)\n"
        "- **處置計畫評估**：(評估檢查與後續治療是否正確)\n"
        "- **給實習醫師的改進建議**：(具體改進點)\n"
        "- **專案建議**：根據本次問診的症狀分析，建議醫師在未來問診時加入以下問題…（示例文字）\n"
        "- **最終判斷**：根據症狀摘要，患者最可能的診斷為…（示例文字）\n"
    )
    
    messages = [
        {"role": "system", "content": tutor_prompt},
        {
            "role": "user",
            "content": f"【對話紀錄】\n{formatted_dialogue}\n\n【醫師提交的初步診斷】\n{doctor_diagnose}\n\n【醫師提交的處置計畫】\n{doctor_plan}"
        }
    ]
    
    try:
        response = client.chat.complete(
            model=model_id,
            messages=messages,
            temperature=0.2 # 降低隨機性，確保評分客觀嚴謹
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"【評估模組執行失敗】: {e}"
