"""SilverPalace 咖啡工坊，適用中文 16:9 介面。F8 停止。"""

import ctypes as c
import os
import re
import time
from ctypes import wintypes as w

import cv2
import numpy as np
from PIL import ImageGrab

from .paths import DATA, RESOURCES
from .recog import imwrite

u = c.windll.user32
u.SetProcessDPIAware()
cv2.setNumThreads(2)

# Top-left corner (1920x1080 client px) where each coffee_ui/<name>.png sits on screen.
# "mark" and "arrow" move, so they are searched for instead.
XY = {
    "daily": (87, 101), "start": (1616, 910), "claim": (1161, 973), "cost": (1155, 920), "exit": (665, 970),
    "again": (1160, 970), "beans": (1433, 143), "mix": (1433, 141), "next": (1645, 970), "reset": (890, 390),
    "failed": (886, 178), "redo": (460, 948), "heat": (1670, 997), "paused": (130, 965), "foam": (1660, 840),
    "redo4": (593, 948), "peak": (1264, 216), "peakstart": (1583, 917), "two": (1750, 300), "done": (890, 178),
    "rating": (905, 474), "endrun": (893, 396), "claim3": (1248, 970), "refill": (480, 270),
}  # fmt: skip


def load_ui():
    """BGR templates cut from 1920x1080 screenshots. Read from bytes: cv2.imread fails on non-ASCII paths."""
    ui = {}
    for name in (*XY, "mark", "arrow"):
        ui[name] = cv2.imdecode(np.fromfile(RESOURCES / "coffee_ui" / f"{name}.png", np.uint8), cv2.IMREAD_COLOR)
        if ui[name] is None:
            raise SystemExit(f"模板缺失：coffee_ui/{name}.png，請重新下載安裝")
    return ui


UI = load_ui()


def log(*args):
    msg = re.sub(r"(?i)UID\s*[:：]?\s*\d+", "UID:****", " ".join(map(str, args)))  # never log the account UID
    try:
        print(msg, flush=True)
    except (UnicodeError, OSError, ValueError):  # console code page (e.g. cp950) may lack a character
        pass
    with open(DATA / "coffee.log", "a", encoding="utf8") as f:
        print(time.strftime("%H:%M:%S"), msg, file=f)


STOP = DATA / "stop.flag"  # the GUI creates this file to stop the script
RUNNING = DATA / "running.flag"  # exists while the script runs, so the GUI can show its state


def check_stop():
    if STOP.exists():
        raise SystemExit("已停止（介面上點了停止）")
    if u.GetAsyncKeyState(0x77) & 0x8001:
        raise SystemExit("已停止，按下 F8")


def check():
    check_stop()
    if u.GetForegroundWindow() != h or u.IsIconic(h):
        raise SystemExit("已停止，遊戲失去焦點")


def screen():
    check()
    p = w.POINT()
    u.ClientToScreen(h, c.byref(p))
    x, y = p.x, p.y
    r = w.RECT()
    u.GetClientRect(h, c.byref(r))
    W, H = r.right, r.bottom
    if abs(W / H - 16 / 9) > 0.01:
        raise SystemExit("請使用 16:9 遊戲視窗")
    a = np.asarray(ImageGrab.grab((x, y, x + W, y + H), all_screens=True))
    check()
    return cv2.resize(cv2.cvtColor(a, cv2.COLOR_RGB2BGR), (1920, 1080))


def click(x, y):
    check()
    r = w.RECT()
    u.GetClientRect(h, c.byref(r))
    p = w.POINT(round(x * r.right / 1920), round(y * r.bottom / 1080))
    u.ClientToScreen(h, c.byref(p))
    u.SetCursorPos(p.x, p.y)
    time.sleep(0.065)
    q = w.POINT()
    u.GetCursorPos(c.byref(q))
    check()
    if abs(p.x - q.x) > 5 or abs(p.y - q.y) > 5 or u.WindowFromPoint(q) != h:
        raise SystemExit("滑鼠移動或視窗被遮擋，已停止")
    u.mouse_event(2, 0, 0, 0, 0)
    time.sleep(0.045)
    u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(0.08)


def match(a, k):
    x, y = XY[k]
    t = UI[k]
    H, W = t.shape[:2]
    return cv2.matchTemplate(a[y - 5 : y + H + 5, x - 10 : x + W + 10], t, 5).max()


def levels(a):
    out = []
    for i in range(7):
        y = round(270 + 106.67 * i)
        if a[y - 38 : y + 6, 280:337].mean() < 155:
            break
        out.append(int(sum((a[y - 12 : y + 12, x - 13 : x + 13, 1] < 100).sum() > 90 for x in (97, 132, 168))))
    return out


def tile(j):
    return 1505 + 145 * (j % 3), 268 + 226 * (j // 3)


def scores(a, step):
    # 訂單圖示是當前選項的縮小版，按位置逐個對比，防止把相似顏色當成同一種材料。
    result = []
    for j in range(6 + step):
        x, y = tile(j)
        t = cv2.resize(a[y - 53 : y + 53, x - 51 : x + 51], (77, 80), interpolation=cv2.INTER_AREA)[5:-5, 5:-5]
        r = cv2.matchTemplate(a[210:330, 146:567], t, 5)
        result.append([round(float(r[:, max(0, i * 101 + 2) : i * 101 + 40].max()), 3) for i in range(4)])
    return np.array(result).T


def order(a, step):
    s = scores(a, step)
    if not step:
        j = s[0, :3].argmax()
        if s[0, j] < 0.69:
            return None
        items = [int(j)]
        v = s[1:, 3:]
        k = np.unravel_index(v.argmax(), v.shape)
        if v[k] > 0.71:
            items.append(int(k[1] + 3))
        return items
    items = []
    for row in s[1:]:
        j = int(row.argmax())
        if row[j] > 0.71:
            items.append(j)
    return items


def selected(a, step):
    out = []
    for j in range(6 + step):
        x, y = tile(j)
        x += 44
        y -= 43
        if (a[y - 8 : y + 8, x - 8 : x + 8, 1] > 145).sum() > 30:
            out.append(j)
    return out


def save(a, name="state"):
    imwrite(str(DATA / (name + ".jpg")), cv2.resize(a, (960, 540)))


def heat(a):
    # 找到精確火候文字位置，提前約一幀釋放空格。
    r = cv2.matchTemplate(a[275:805, 1320:1460], UI["mark"], 5)
    _, val, _, loc = cv2.minMaxLoc(r)
    if val < 0.62:
        return
    goal = 289 + loc[1]
    start = time.monotonic()
    check()
    u.keybd_event(32, 57, 0, 0)
    try:
        while time.monotonic() - start < 2.8:
            a = screen()
            dt = time.monotonic() - start

            if (a[goal + 18 : goal + 27, 1268:1288, 2] > 140).mean() > 0.55:
                break
    finally:
        u.keybd_event(32, 57, 2, 0)
    log("控制火候", goal, round(dt, 2))
    time.sleep(0.32)
    b = screen()
    line = np.where((b[280:795, 1270:1286, 1] > 135).mean(axis=1) > 0.65)[0]
    if len(line):
        log("火候偏差", int(line[0]) + 280 - goal)
    time.sleep(1.53)


def foam(a):
    # 跟蹤金色區域和箭頭，結合移動速度補償按鍵延遲。
    start = time.monotonic()
    prev = None
    while time.monotonic() - start < 4 and match(a, "foam") > 0.56:
        bar = a[280:790, 1280:1291]
        bright = (bar[:, :, 2].mean(1) > 206) & (bar[:, :, 1].mean(1) > 155) & (bar[:, :, 0].mean(1) < 195)
        pos = np.where(bright)[0]
        m = cv2.matchTemplate(a[240:830, 1205:1270], UI["arrow"], 5)
        _, v, _, loc = cv2.minMaxLoc(m)
        if 20 < len(pos) < 100 and v > 0.51:
            y = loc[1] + 266
            goal = 280 + np.median(pos)
            speed = 0 if prev is None else np.clip(y - prev, -26, 26)
            prev = y
            if abs(y + speed * 0.8 - goal) < 18:
                check()
                u.keybd_event(32, 57, 0, 0)
                time.sleep(0.055)
                u.keybd_event(32, 57, 2, 0)
                log("牛奶打發", y, goal)
                time.sleep(0.82)
                return
        a = screen()


def run(args=()):
    """args: () daily, ("peak",), ("fast",) or one level number "1".."7"."""
    global h
    args = list(args)
    h = 0  # skip a File Explorer window on a folder named SilverPalace (same title as the game)
    for title in ("SilverPalace  ", "SilverPalace"):
        k = 0
        while not h:
            k = u.FindWindowExW(None, k, None, title)
            if not k:
                break
            cls = c.create_unicode_buffer(64)
            u.GetClassNameW(k, cls, 64)
            if cls.value not in ("CabinetWClass", "ExploreWClass"):
                h = k
    if not h:
        raise SystemExit("沒有找到 SilverPalace 視窗")
    if u.IsIconic(h):
        u.ShowWindow(h, 9)
    u.SetForegroundWindow(h)
    # Windows 可能拒絕把別的程序視窗切到前台：模擬按一下 Alt 再試，最多等 15 秒（期間也可以手動點一下遊戲）
    for i in range(60):
        check_stop()
        if u.GetForegroundWindow() == h:
            break
        if i == 4:
            log("等待遊戲視窗到前台，可以點一下遊戲視窗")
        u.keybd_event(0x12, 0, 0, 0)
        u.SetForegroundWindow(h)
        u.keybd_event(0x12, 0, 2, 0)
        time.sleep(0.25)
    time.sleep(0.8)
    log("開始，F8 停止")
    peak = args[:1] == ["peak"]
    # 速刷：反覆打日常營業最後一關「理論與實踐」，做完前 5 杯就退出經營，拿 1 星領獎（每局 20 體力）
    fast = args == ["fast"]
    FAST_CUPS, FAST_LEVEL = 5, 6
    cups = 0  # 本局已做完的杯數
    quitting = False  # 速刷：5 杯已做完，正在退出經營
    quits, quit_at = 0, 0.0
    ending = False  # 速刷：已確認結束經營，等結算頁
    fast_runs = 0
    target = None
    last = time.monotonic()
    claimed = set()
    reset = 0
    stage = "menu"
    retries = 0
    clicks = 0
    planned = {}
    if len(args) == 1 and args[0].isdigit() and 1 <= int(args[0]) <= 7:
        target = int(args[0]) - 1
        stage = "play"
    rounds = 0  # 峰值營業：已開局數
    claims = 0  # 循環模式：確認領獎次數
    finished = 0  # 峰值營業：出現「營業完成」的局數
    fails = 0  # 峰值營業：連續失敗局數
    started = claim_at = 0.0
    ops = 0
    while True:
        ops += 1
        if ops > 3500:  # 每局重新計數，峰值營業可以一直循環
            raise SystemExit("操作已達上限")
        time.sleep(0.055)
        a = screen()
        if time.monotonic() - last > 28:
            save(a, "peak_state" if peak else "state")
            raise SystemExit(
                f"等待介面超時，已停止（峰值營業已完成 {finished} 局，領獎 {claims} 次）"
                if peak
                else "等待介面超時，已停止"
            )
        if match(a, "refill") > 0.8:
            # 「空閒行程補充」：體力不夠了。只點取消，絕不補充
            time.sleep(0.4)
            a = screen()
            if match(a, "refill") > 0.8:
                save(a, "peak_state" if peak else "state")
                click(788, 763)
                summary = f"峰值營業完成 {finished} 局，" if peak else ""
                if fast or peak:
                    summary += f"共領獎 {claims} 次"
                raise SystemExit("體力不足（彈出空閒行程補充，已點取消），已停止。" + summary)
        if peak:
            on_menu = match(a, "peak") > 0.85 and match(a, "peakstart") > 0.85
            if match(a, "done") > 0.8 and match(a, "rating") > 0.8:
                # 「營業完成」：顯示經營評分，點擊空白處繼續
                time.sleep(0.6)
                a = screen()
                if match(a, "done") < 0.8:
                    continue
                if stage != "after":
                    finished += 1
                    save(a, "peak_done")
                    log("營業完成，第", rounds, "局")
                click(960, 860)
                stage = "after"
                planned.clear()
                last = time.monotonic()
                time.sleep(1.5)
                continue
            if stage == "after" and on_menu:
                log("已回到峰值營業頁面")
                stage = "menu"
                continue
            if stage == "after" and match(a, "daily") > 0.79:
                # 結算後遊戲回到「日常營業」標籤，切回峰值營業
                click(422, 124)
                last = time.monotonic()
                time.sleep(1.5)
                continue
            if stage == "menu":
                if not on_menu:
                    if not rounds and (match(a, "beans") > 0.78 or match(a, "mix") > 0.78):
                        rounds, stage, target = 1, "play", 7  # 從對局中間接著跑
                        started = last = time.monotonic()
                        continue
                    if not rounds and match(a, "claim3") > 0.75:
                        rounds, stage, target = 1, "after", 7  # 從領獎頁接著跑
                        continue
                    if not rounds:
                        raise SystemExit("請開啟峰值營業頁面後再啟動")
                    continue  # 剛退出結算，等回到峰值營業頁面
                time.sleep(0.6)
                a = screen()
                if not (match(a, "peak") > 0.85 and match(a, "peakstart") > 0.85):
                    continue
                # 僅核對開局頁截圖特徵，不能據此推斷領獎頁的寶箱單價。
                if match(a, "two") < 0.9:
                    save(a, "peak_state")
                    raise SystemExit(f"峰值營業開局介面與模板不符，已停止。共完成 {finished} 局，領獎 {claims} 次")
                rounds += 1
                log("峰值營業，第", rounds, "局")
                click(1645, 940)
                target = 7
                stage = "play"
                ops = 0
                started = last = time.monotonic()
                time.sleep(3)
                continue
            if on_menu and stage == "play":
                if time.monotonic() - started > 6:
                    save(a, "peak_state")
                    raise SystemExit(
                        f"點了開始仍停在峰值營業頁面，可能資源不足，已停止，共完成 {finished} 局，領獎 {claims} 次"
                    )
                continue
            if (
                stage in ("play", "after")
                and (match(a, "failed") > 0.84 or match(a, "again") > 0.78)
                and match(a, "claim3") <= 0.75
            ):
                # 結算頁但沒有領取按鈕：失敗就退出重開，否則說明獎勵已領不了
                time.sleep(1.2)
                a = screen()
                if match(a, "claim3") > 0.75:
                    continue
                save(a, "peak_state")
                if match(a, "failed") > 0.84 and match(a, "exit") > 0.8 and fails < 2:
                    fails += 1
                    log("峰值營業失敗，退出後重開", fails)
                    click(705, 990)
                    stage = "menu"
                    planned.clear()
                    last = time.monotonic()
                    time.sleep(1.8)
                    continue
                raise SystemExit(f"結算頁沒有可領取的獎勵，已停止，共完成 {finished} 局，領獎 {claims} 次")
        if not peak and match(a, "daily") > 0.79:
            if stage == "play" and fast and quitting:
                raise SystemExit(f"退出後沒有領獎頁，已停止。共領獎 {claims} 次")
            if stage == "play":
                save(a)
                if fast:
                    raise SystemExit(f"點了開始仍在關卡列表，可能體力不足，已停止，速刷共 {fast_runs} 局")
                raise SystemExit("返回列表，未確認領獎")
            ls = levels(a)
            if not ls:
                continue
            if target is None:
                time.sleep(0.65)
                a = screen()
                ls = levels(a)
                if match(a, "daily") < 0.79 or not ls:
                    continue
                log("關卡星數", ls)
                save(a)
                if fast:
                    if len(ls) <= FAST_LEVEL:
                        raise SystemExit("「理論與實踐」還沒解鎖")
                    target = FAST_LEVEL
                    click(230, 248 + target * 106.67)
                    time.sleep(0.85)
                    continue
                if ls == [3] * 7:
                    return log("全部七關滿星")
                candidates = [i for i, v in enumerate(ls) if v == 0 and i not in claimed]
                if not candidates:
                    return log("無可繼續的未通關關卡，已停止")
                target = candidates[0]
                click(230, 248 + target * 106.67)
                time.sleep(0.85)
                continue
            if match(a, "start") > 0.78 and len(ls) > target and (fast or ls[target] == 0):
                # 當前關卡外側的亮邊
                y = round(248 + 106.67 * target)
                if a[y - 20 : y + 20, 50:58, 1].max() < 230:
                    continue
                if fast:
                    fast_runs += 1
                    log("速刷「理論與實踐」，第", fast_runs, "局")
                else:
                    log("開始第", target + 1, "關")
                click(1666, 933)
                stage = "play"
                cups, quitting, quits, quit_at, ending = 0, False, 0, 0.0, False
                last = time.monotonic()
                time.sleep(2)
            continue
        if (
            not peak
            and stage == "play"
            and match(a, "failed") > 0.84
            and (not fast or match(a, "claim3") <= 0.75)
            and match(a, "again") > 0.84
        ):
            if retries >= 2:
                raise SystemExit("重試次數達到上限")
            retries += 1
            planned.clear()
            last = time.monotonic()
            if fast:
                cups, quitting, quits, quit_at, ending = 0, False, 0, 0.0, False
                ops = 0
            log("重新挑戰")
            click(1210, 990)
            time.sleep(2)
            continue
        if (fast or peak) and stage in ("play", "after") and match(a, "claim3") > 0.75:
            # 領獎頁：跳過並退出 / 重新挑戰 / 領取獎勵（速刷消耗 20；峰值營業按頁面當前選擇領取）
            time.sleep(0.6)
            a = screen()
            if match(a, "claim3") <= 0.75:
                continue
            save(a, "reward")
            r = a[925:952, 1332:1362].astype(int)
            if ((r[:, :, 2] > 150) & (r[:, :, 1] < 100)).sum() > 30:
                # 消耗數字變紅 = 體力不夠，點領取會彈補充視窗
                raise SystemExit(
                    f"體力不足，不再領取，已停止。共領獎 {claims} 次"
                    + (f"，峰值營業完成 {finished} 局" if peak else "")
                )
            log("領取獎勵，第", rounds if peak else fast_runs, "局")
            click(1298, 988)
            stage = "claim"
            claim_at = last = time.monotonic()
            time.sleep(1.5)
            continue
        if (fast or peak) and stage in ("play", "after") and match(a, "claim") > 0.75:
            save(a, "reward")
            raise SystemExit("無法核對該領獎頁的行程消耗，已停止，請手動確認")
        if (fast or peak) and stage == "claim" and match(a, "claim3") > 0.75:
            if time.monotonic() - claim_at > 5:
                save(a)
                raise SystemExit(f"領取獎勵沒有反應，可能體力不足，已停止。共領獎 {claims} 次")
            continue
        if (fast or peak) and stage == "claim" and match(a, "exit") > 0.8 and match(a, "again") > 0.78:
            time.sleep(0.45)
            a = screen()
            if match(a, "exit") < 0.8 or match(a, "again") < 0.78 or match(a, "claim3") > 0.75:
                continue
            save(a, "received")
            claims += 1
            fails = retries = ops = 0
            log(f"已領取，累計 {claims} 次")
            target = 7 if peak else FAST_LEVEL
            if peak:
                rounds += 1
                started = time.monotonic()
                log("重新挑戰，峰值營業第", rounds, "局")
            else:
                fast_runs += 1
                log("速刷：重新挑戰，第", fast_runs, "局")
            click(1213, 988)
            stage = "play"
            cups, quitting, quits, quit_at, ending = 0, False, 0, 0.0, False
            planned.clear()
            last = time.monotonic()
            time.sleep(2)
            continue
        if not (fast or peak) and stage == "play" and match(a, "claim") > 0.75 and match(a, "cost") > 0.72:
            time.sleep(0.85)
            a = screen()
            if match(a, "claim") < 0.75 or match(a, "cost") < 0.72:
                continue
            planned.clear()
            log("領取第", target + 1, "關獎勵")
            save(a, "reward")
            click(1205, 990)
            claimed.add(target)
            stage = "claim"
            time.sleep(1)
            last = time.monotonic()
            continue
        if not (fast or peak) and stage == "claim" and match(a, "exit") > 0.8 and match(a, "again") > 0.78:
            time.sleep(0.45)
            a = screen()
            if match(a, "exit") < 0.8 or match(a, "again") < 0.78:
                continue
            save(a, "received")
            log("已領取，退出結算")
            click(705, 990)
            target = None
            stage = "menu"
            time.sleep(1.8)
            last = time.monotonic()
            continue
        if stage != "play":
            continue
        if match(a, "reset") > 0.84:
            click(1135, 640)
            planned.clear()
            time.sleep(0.7)
            continue
        if quitting:
            # 速刷：按 Esc 暫停，點「退出經營」，「結束經營」框點確認，結算後照常領獎
            now = time.monotonic()
            if match(a, "endrun") > 0.8:
                log("速刷：確認結束經營")
                click(1131, 640)
                ending = True
                last = now
                time.sleep(1.5)
                continue
            if ending:
                continue  # 結束動畫，等結算頁
            if match(a, "paused") > 0.75:
                save(a, "fast_quit")
                log("速刷：點擊退出經營")
                click(191, 985)
                quit_at = last = now
                time.sleep(1.2)
                continue
            if now - quit_at > 2.5:
                if quits >= 4:
                    save(a)
                    raise SystemExit("速刷：沒找到「退出經營」，已停止")
                quits += 1
                log("速刷：已做", cups, "杯，按 Esc 暫停")
                check()
                u.keybd_event(0x1B, 1, 0, 0)
                time.sleep(0.06)
                u.keybd_event(0x1B, 1, 2, 0)
                quit_at = now
            continue
        step = 0 if match(a, "beans") > 0.78 else 1 if match(a, "mix") > 0.78 else -1
        if step < 0:
            if match(a, "heat") > 0.75:
                heat(a)
            elif match(a, "foam") > 0.69:
                foam(a)
            continue
        if fast and cups >= FAST_CUPS:
            # 第 6 杯的點單介面出現，說明前 5 杯（含火候/奶泡）都已做完
            quitting = True
            continue
        if step not in planned:
            v = order(a, step)
            if v is not None:
                planned[step] = v
        items = planned.get(step)
        if items is None:
            continue
        got = selected(a, step)
        if any(j not in items for j in got):
            if reset >= 3:
                save(a)
                raise SystemExit("連續重置，已停止")
            log("重置", step, got, items)
            click(
                (611 if match(a, "redo4") > 0.68 else 479 if match(a, "redo") > 0.68 else 347),
                967,
            )
            reset += 1
            time.sleep(0.36)
            continue
        missing = [j for j in items if j not in got]
        if missing:
            clicks += 1
            if clicks > 9:
                save(a)
                raise SystemExit("無法確認選擇，已停止")
            log("選擇", step, items, got)
            click(*tile(missing[0]))
            r = w.RECT()
            u.GetClientRect(h, c.byref(r))
            p = w.POINT(round(0.7 * r.right), round(0.78 * r.bottom))
            u.ClientToScreen(h, c.byref(p))
            check()
            u.SetCursorPos(p.x, p.y)
            time.sleep(0.115)
            continue
        if match(a, "next") > 0.68 and a[976:1000, 1650:1720, 1].max() > 195:
            clicks = 0
            log("下一步", step, items)
            click(1610, 988)
            if step == 1:
                cups += 1
            planned.clear()
            reset = 0
            last = time.monotonic()
            time.sleep(0.36 if not step else (0.44 if target >= 4 else 1.5))


def main(args=()):
    STOP.unlink(missing_ok=True)
    RUNNING.write_text(str(os.getpid()))
    try:
        run(args)
    except SystemExit as e:
        log(e)
    except Exception:
        import traceback

        log(traceback.format_exc())
    finally:
        RUNNING.unlink(missing_ok=True)


if __name__ == "__main__":
    import sys

    main(sys.argv[1:])
