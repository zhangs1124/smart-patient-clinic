# -*- coding: utf-8-sig -*-
import urllib.request
import json

def test_api():
    base_url = "http://127.0.0.1:8000"
    
    # 1. 測試 Start Session
    print("[測試 1] 開始問診 Session...")
    req = urllib.request.Request(f"{base_url}/api/session/start", method="POST")
    try:
        with urllib.request.urlopen(req) as res:
            data = json.loads(res.read().decode('utf-8'))
            print("Start response:", data)
            session_id = data["session_id"]
    except Exception as e:
        print("Start session 失敗:", e)
        return
        
    # 2. 測試 Chat
    print("\n[測試 2] 發送問診對話...")
    payload = json.dumps({
        "session_id": session_id,
        "message": "你哪裡痛？"
    }).encode('utf-8')
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as res:
            data = json.loads(res.read().decode('utf-8'))
            print("Chat response reply:", data.get("reply"))
            print("Chat response analysis:", data.get("analysis"))
            print("Chat response suggestions:", data.get("suggestions"))
    except Exception as e:
        print("Chat 失敗:", e)
        return

    # 3. 測試 End Session
    print("\n[測試 3] 提交診斷並結束 Session...")
    payload = json.dumps({
        "session_id": session_id,
        "diagnose": "急性闌尾炎",
        "plan": "抽血 WBC、做超音波"
    }).encode('utf-8')
    req = urllib.request.Request(
        f"{base_url}/api/session/end",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as res:
            data = json.loads(res.read().decode('utf-8'))
            print("End response report score summary:")
            # 印出前幾行
            lines = data.get("report", "").split("\n")
            for line in lines[:10]:
                print(line)
    except Exception as e:
        print("End session 失敗:", e)
        return

    print("\n[測試結果] 所有 API 介面運作正常！")

if __name__ == "__main__":
    test_api()
