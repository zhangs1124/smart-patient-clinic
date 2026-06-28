import os
import sys
import json
from pathlib import Path
from dotenv import load_dotenv
import urllib.request
import urllib.error
import ssl
import http.client
import socket

if sys.platform.startswith('win'):
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleCP(65001)
    kernel32.SetConsoleOutputCP(65001)
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdin.reconfigure(encoding='utf-8')

env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

HF_API_TOKEN = os.getenv('HF_API_TOKEN')
MODEL_ID = 'Qwen/Qwen2.5-7B-Instruct'

print(f"[系統訊息] 正在連線至 Hugging Face Inference API，使用模型: {MODEL_ID} ...")

if not HF_API_TOKEN:
    print("[錯誤] 未在 .env 檔案中找到 HF_API_TOKEN。")
    sys.exit(1)

API_HOST = "api-inference.huggingface.co"

def resolve_ip_via_doh(domain):
    try:
        doh_url = f"https://cloudflare-dns.com/dns-query?name={domain}&type=A"
        req = urllib.request.Request(doh_url, headers={"Accept": "application/dns-json"})
        with urllib.request.urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode('utf-8'))
            answers = data.get("Answer", [])
            for ans in answers:
                if ans.get("type") == 1:
                    return ans.get("data")
    except Exception as e:
        print(f"[DNS 診斷] DNS-over-HTTPS 解析失敗: {e}")
    return "108.138.246.33"

RESOLVED_IP = resolve_ip_via_doh(API_HOST)
print(f"[DNS 診斷] 已成功將 {API_HOST} 解析為 IP: {RESOLVED_IP}")

PATIENT_SYSTEM_PROMPT = (
    "你是一位患有急性闌尾炎的患者，只描述主觀感受與症狀，避免使用醫學專業術語。"
    "根據醫師的提問提供相應答案，若醫師問及檢驗數值，回覆符合闌尾炎的典型值（如白血球 5-10x10^9/L）。"
)

# 直接透過 socket 劫持的猴子補丁 (Monkey Patch)，這是最無痛、相容性最高的 DNS 劫持方法！
# 當 urllib/huggingface_hub/requests 想要查詢 api-inference.huggingface.co 時，直接回傳我們解析出的 IP
orig_getaddrinfo = socket.getaddrinfo

def custom_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if host == API_HOST:
        # 直接返還我們用 DoH 解析出的 IP 位址，不經由系統 DNS
        return orig_getaddrinfo(RESOLVED_IP, port, family, type, proto, flags)
    return orig_getaddrinfo(host, port, family, type, proto, flags)

# 套用 DNS 劫持
socket.getaddrinfo = custom_getaddrinfo

def test_api():
    test_question = "我今天肚子好痛，是哪裡在痛？"
    print(f"\n[測試問診] 醫師: {test_question}")
    
    prompt = f"<|im_start|>system\n{PATIENT_SYSTEM_PROMPT}<|im_end|>\n<|im_start|>user\n醫師：{test_question}<|im_end|>\n<|im_start|>assistant\n患者："
    
    url = f"https://{API_HOST}/models/{MODEL_ID}"
    data = {
        "inputs": prompt,
        "parameters": {
            "max_new_tokens": 150,
            "temperature": 0.7,
            "return_full_text": False
        }
    }
    
    headers = {
        "Authorization": f"Bearer {HF_API_TOKEN}",
        "Content-Type": "application/json"
    }
    
    try:
        req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers=headers)
        # 此時 urllib 將正常且安全地進行 HTTPS 憑證校驗 (SNI與主機名符合)，因為它請求的是原始域名
        with urllib.request.urlopen(req) as response:
            res_body = response.read().decode('utf-8')
            res_json = json.loads(res_body)
            if isinstance(res_json, list) and len(res_json) > 0:
                reply = res_json[0].get('generated_text', '')
            else:
                reply = res_json.get('generated_text', str(res_json))
            
            if reply.lower().startswith('患者：'):
                reply = reply[len('患者：'):].strip()
            print(f"[智慧病人回覆] 患者: {reply}\n")
    except urllib.error.HTTPError as e:
        print(f"[呼叫失敗] HTTP 錯誤: {e.code} - {e.reason}")
        print(e.read().decode('utf-8'))
    except Exception as e:
        print(f"[呼叫失敗] 發生錯誤: {e}")

if __name__ == '__main__':
    test_api()
