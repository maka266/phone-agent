#!/usr/bin/env python3
"""问千问派活入口:电脑轮询指挥台,喊「问千问,控制手机 打开计算器算12加34」就自动跑。
用法: uv run --no-project phone-agent-poller.py
首次运行问 Siri 桥接令牌(指挥台令牌说明里那串),存本机 ~/.siri-bridge-token.txt。
"""
import hashlib, json, os, pathlib, subprocess, sys, time, urllib.request

RAW = "https://raw.githubusercontent.com/maka266/phone-agent/master/"
def self_update():
    """启动和每次派活前查 GitHub 新版,有就自动覆盖;轮询脚本自己更新后重启自己。"""
    changed_self = False
    for name in ["phone-agent.py", "phone-agent-poller.py"]:
        try:
            req = urllib.request.Request(RAW + name, headers={"user-agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as r:
                new = r.read()
            cur = (HERE / name).read_bytes() if (HERE / name).exists() else b""
            if hashlib.sha256(new).digest() != hashlib.sha256(cur).digest() and b"phone-agent" in new:
                (HERE / name).write_bytes(new)
                print("已自动更新", name, flush=True)
                if name == "phone-agent-poller.py":
                    changed_self = True
        except Exception as e:
            print("查更新失败,用现有版本:", str(e)[:120], flush=True)
    if changed_self:
        os.execv(sys.executable, [sys.executable, str(HERE / "phone-agent-poller.py")])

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
    self_update()
    token = get_token()
    print("正在等问千问派活:喊「问千问,控制手机 …」。关窗口停。")
    while True:
        try:
            out = call(token, "/v1/phone-tasks")
            task = out.get("task")
            if task:
                print("收到:", task["task"], flush=True)
                self_update()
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
