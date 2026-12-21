#!/usr/bin/env python3
"""问千问派活入口:电脑轮询指挥台,喊「问千问,控制手机 打开计算器算12加34」就自动跑。
用法: uv run --no-project phone-agent-poller.py
首次运行问 Siri 桥接令牌(指挥台令牌说明里那串),存本机 ~/.siri-bridge-token.txt。
"""
import json, pathlib, subprocess, sys, time, urllib.request

BASE = "https://maka-command-center.pages.dev"
TOKEN_FILE = pathlib.Path.home() / ".siri-bridge-token.txt"
HERE = pathlib.Path(__file__).resolve().parent

def get_token():
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    t = input("粘贴 Siri 桥接令牌(只存本机): ").strip()
    TOKEN_FILE.write_text(t)
    return t

def call(token, path, body=None):
    req = urllib.request.Request(BASE + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"content-type": "application/json", "authorization": "Bearer " + token,
                 "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

def main():
    token = get_token()
    print("正在等问千问派活:喊「问千问,控制手机 …」。关窗口停。")
    while True:
        try:
            out = call(token, "/v1/phone-tasks")
            task = out.get("task")
            if task:
                print("收到:", task["task"], flush=True)
                r = subprocess.run([sys.executable, str(HERE / "phone-agent.py"), task["task"]],
                                   capture_output=True, text=True)
                tail = (r.stdout or "")[-800:]
                print(tail, flush=True)
                msg = tail.strip().splitlines()[-1] if tail.strip() else "没结果"
                call(token, "/v1/phone-tasks/result",
                     {"id": task["id"], "ok": "完成:" in tail, "msg": msg})
        except Exception as e:
            print("轮询出错,5秒后重试:", str(e)[:200], flush=True)
            time.sleep(5)
            continue
        time.sleep(3)

if __name__ == "__main__":
    main()
