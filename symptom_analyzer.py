# -*- coding: utf-8-sig -*-
"""symptom_analyzer.py

提供 `analyze_patient_reply` 函式，將患者的文字回覆解析為結構化的症狀資訊。
使用同一個 Mistral API（或您自行切換的醫療模型），系統 Prompt 嚴格要求只回傳 JSON，
若缺少資訊則使用 `null`/`false`，並在需要時加入紅旗 (red_flags) 以提醒緊急處置。
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv
from mistralai.client import Mistral

# 載入環境變數（API key）
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)
MISTRAL_API_KEY = os.getenv('MISTRAL_API_KEY') or os.getenv('MISTRAL_API_KEY')
MODEL_ID = "open-mistral-nemo"

client = Mistral(api_key=MISTRAL_API_KEY)

# 系統提示：只輸出 JSON，避免任何文字描述
SYSTEM_PROMPT = (
    "You are a medical assistant. Extract the patient's symptoms from the given text. "
    "Return ONLY a JSON object with the following fields: "
    "pain_location (string or null), pain_score (int 0-10 or null), fever (bool), "
    "vomiting (string description or null), appetite (string description or null), "
    "dyspnea (bool), red_flags (list of strings). "
    "If a field is not mentioned, set it to null (or false for booleans, empty list for red_flags). "
    "Do NOT include any explanation text, only the JSON."
)

def analyze_patient_reply(reply: str) -> dict:
    """將單一患者回覆解析為結構化的症狀資訊。

    Parameters
    ----------
    reply: str
        患者的文字回覆。

    Returns
    -------
    dict
        包含上述欄位的 JSON 物件（已轉為 Python dict）。
    """
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": reply}
    ]
    try:
        response = client.chat.complete(
            model=MODEL_ID,
            messages=messages,
            max_tokens=200,
            temperature=0.0  # 盡量讓模型只輸出固定格式
        )
        raw = response.choices[0].message.content.strip()
        # 嘗試解析 JSON，若失敗回傳空 dict
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            # 若模型回傳非 JSON，回傳空 dict 以避免程式崩潰
            return {}
    except Exception as e:
        # API 呼叫失敗時回傳空 dict，呼叫端自行處理
        return {}

def generate_tutor_suggestion(symptom_dict: dict) -> list:
    """
    依照症狀分析結果產生多則導師建議的問診文字。
    回傳 list，每個元素已包含「[導師建議]」前綴。
    """
    suggestions = []

    # 安全取得欄位
    location = symptom_dict.get('pain_location') or ''
    score = symptom_dict.get('pain_score') or 0
    fever = symptom_dict.get('fever')
    vomiting = symptom_dict.get('vomiting')
    appetite = symptom_dict.get('appetite')
    dyspnea = symptom_dict.get('dyspnea')
    red_flags = symptom_dict.get('red_flags') or []
    # 新增欄位（若模型未回傳則為 None）
    cold = symptom_dict.get('cold')
    sweating = symptom_dict.get('sweating')
    nausea = symptom_dict.get('nausea')

    # 痛點相關建議
    if '右下腹' in location:
        suggestions.append("[導師建議] 請問您是否有發燒或嘔吐的情況？")
    elif '腹部' in location:
        suggestions.append("[導師建議] 請問疼痛是否伴隨食慾下降或噁心？")
    else:
        suggestions.append("[導師建議] 請問疼痛的具體部位與性質？")

    # 疼痛分數高的提示
    if isinstance(score, (int, float)) and score >= 8:
        suggestions.append("[導師建議] 疼痛是否已持續超過兩小時？")

    # 其他症狀建議
    if fever:
        suggestions.append("[導師建議] 您最近是否有持續發燒？")
    if vomiting:
        suggestions.append("[導師建議] 嘔吐的頻率與內容為何？")
    if appetite is False or appetite is None:
        suggestions.append("[導師建議] 食慾是否明顯下降或無法進食？")
    if dyspnea:
        suggestions.append("[導師建議] 呼吸困難的程度與情境為何？")
    if cold:
        suggestions.append("[導師建議] 您感到寒冷的時間長度與伴隨症狀為何？")
    if sweating:
        suggestions.append("[導師建議] 您的冒冷汗是否伴隨顫抖或心跳加速？")
    if nausea:
        suggestions.append("[導師建議] 您的噁心感是否持續或有嘔吐前兆？")

    # 紅旗提醒
    for flag in red_flags:
        suggestions.append(f"[導師建議] 紅旗警示：{flag}")

    # 若無建議則提供一般追問
    if not suggestions:
        suggestions.append("[導師建議] 除了疼痛外，還有其他不適嗎？")

    return suggestions

if __name__ == "__main__":
    # 簡單測試用例
    sample = "醫生...我肚子好痛...右下腹...痛到10分...發燒...吐酸水...沒有食慾...呼吸有點困難"
    print(analyze_patient_reply(sample))
