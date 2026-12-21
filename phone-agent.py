#!/usr/bin/env python3
"""iPhone 真控制回路:截图 -> DeepSeek 看图决策 -> 点按/滑动/打字 -> 再截图确认。
用法: python phone-agent.py "打开计算器算 12 加 34"
钥匙: 首次运行会问一次 DeepSeek API Key,存在本机用户目录 .deepseek-key.txt,不上传不打印。
护栏: 付款/发送/删除/转账类动作先停下等人在电脑前确认;最多 30 步。
"""
import base64, json, os, pathlib, subprocess, sys, time, urllib.request

KEY_FILE = pathlib.Path.home() / ".deepseek-key.txt"
SHOT = pathlib.Path.home() / "phone-agent-screen.png"
DANGER = ["付款", "支付", "转账", "发送", "删除", "确认购买", "下单", "提现", "pay", "send", "delete"]

def get_key():
    k = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if k:
        return k
    if KEY_FILE.exists():
        return KEY_FILE.read_text().strip()
    k = input("粘贴 DeepSeek API Key(只存本机,以后不用再填): ").strip()
    KEY_FILE.write_text(k)
    return k

def run(cmd):
    print(">", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout[-500:], r.stderr[-500:])
        raise SystemExit("命令失败,停下。手机插线解锁了吗?开发者映像挂了吗(重启过手机要先跑 pymobiledevice3 mounter auto-mount)")
    return r.stdout

def screenshot():
    run(["pymobiledevice3", "developer", "dvt", "screenshot", str(SHOT)])
    return base64.b64encode(SHOT.read_bytes()).decode()

def ask_brain(key, task, history, img_b64):
    prompt = f"""你在控制一台 iPhone 完成任务:「{task}」
已做步骤: {json.dumps(history, ensure_ascii=False)}
看当前截图,决定下一步。只输出一个 JSON,不要解释:
- 点按: {{"action":"tap","x":0-1000,"y":0-1000,"why":"点什么"}}
- 连点一串已知位置的键(如计算器按键序列): {{"action":"taps","points":[[x,y],[x,y]],"why":"依次点什么"}}。界面布局已看清、后续按键位置确定时优先用连点,不要一个数字走一步。
- 滑动: {{"action":"drag","x1":0,"y1":0,"x2":0,"y2":0,"why":"为什么滑"}}
- 打英文/数字/拼音: {{"action":"type","text":"nihao","why":"打什么"}}(中文打拼音,下一步用 tap 点候选词或 type 一个空格选字)
- 等待: {{"action":"wait","why":"等什么"}}
- 完成: {{"action":"done","why":"结果是什么"}}
- 做不了: {{"action":"fail","why":"卡在哪"}}
坐标是 0-1000 归一化,原点左上。先确认上一步生效了再走下一步;画面没变就换个点法,不要原地重复超过两次。"""
    body = {"model": "deepseek-flash", "thinking": {"type": "disabled"},
            "messages": [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64," + img_b64}}]}]}
    req = urllib.request.Request("https://api.deepseek.com/chat/completions",
        data=json.dumps(body).encode(),
        headers={"content-type": "application/json", "authorization": "Bearer " + key})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.loads(r.read())
    text = out["choices"][0]["message"]["content"]
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])

def act(a):
    kind = a.get("action")
    if kind == "tap":
        run(["pymobiledevice3", "developer", "core-device", "hid", "tap",
             str(a["x"] / 1000), str(a["y"] / 1000)])
    elif kind == "taps":
        for x, y in a["points"]:
            run(["pymobiledevice3", "developer", "core-device", "hid", "tap",
                 str(x / 1000), str(y / 1000)])
            time.sleep(0.4)
    elif kind == "drag":
        run(["pymobiledevice3", "developer", "core-device", "hid", "drag",
             str(a["x1"] / 1000), str(a["y1"] / 1000), str(a["x2"] / 1000), str(a["y2"] / 1000)])
    elif kind == "type":
        run(["pymobiledevice3", "developer", "core-device", "universal-hid-service", "type", a["text"]])
    elif kind == "wait":
        time.sleep(3)

def main():
    if len(sys.argv) < 2:
        print('用法: python phone-agent.py "要办的事"')
        return
    task = sys.argv[1]
    key = get_key()
    history = []
    for step in range(1, 31):
        img = screenshot()
        a = ask_brain(key, task, history, img)
        print(f"第{step}步:", json.dumps(a, ensure_ascii=False))
        if a.get("action") == "done":
            print("完成:", a.get("why"))
            return
        if a.get("action") == "fail":
            print("做不了:", a.get("why"))
            return
        why = str(a.get("why", ""))
        if any(w in why for w in DANGER):
            ok = input(f"这一步涉及「{why}」,确认执行吗?输入 y 继续: ").strip().lower()
            if ok != "y":
                print("已停下,没有执行。")
                return
        act(a)
        history.append(a)
        time.sleep(1.5)
    print("走了 30 步还没完,停下。最后截图在", SHOT)

if __name__ == "__main__":
    main()
