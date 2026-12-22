# -*- coding: utf-8 -*-
# ==============================================================================
#  PANEL VAI GLORY BOT V2 PRO — Terminal (Termux) Controller
#  Run:  python termux_cli.py            (full-screen menu: region -> bots -> clan -> dashboard)
#        python termux_cli.py --region BD --bots 4 --clan 3101807266
#  Keep this file in the same folder as br_engine.py and guest_generator.py.
# ==============================================================================
import argparse
import asyncio
import os
import shutil
import sys
import time
from collections import deque

import br_engine
from guest_generator import AccountGenerator, canonical_region

REGIONS = ["BD", "IND", "PK", "ID", "SG", "ME", "TH", "VN", "BR", "NA", "SAC", "EUROPE", "CIS", "LK", "TW"]
SHOW_KEYS = ("MATCH", "SQUAD", "SEARCH", "ONLINE", "CLAN", "BANNED", "RECONNECT", "TEAM", "GLORY", "LOGIN")

# ---------------------------------------------------------------- colours ---
USE_COLOR = bool((sys.stdout.isatty() or os.environ.get("FORCE_COLOR")) and not os.environ.get("NO_COLOR"))
RST = "\033[0m"
GOLD, ORANGE, RUBY, GREEN, CYAN, YELLOW, GREY, WHITE, PINK = 220, 208, 196, 46, 51, 226, 245, 255, 213
GRADIENT = [226, 220, 214, 208, 202, 196]


def c(text, fg=None, bold=False):
    if not USE_COLOR:
        return str(text)
    codes = (["1"] if bold else []) + ([f"38;5;{fg}"] if fg is not None else [])
    return f"\033[{';'.join(codes)}m{text}{RST}"


def clear():
    if USE_COLOR:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def width():
    return max(36, min(shutil.get_terminal_size((60, 40)).columns, 60))


_FONT = {
    "P": ["█████ ", "█   █ ", "█████ ", "█     ", "█     "],
    "A": [" ███  ", "█   █ ", "█████ ", "█   █ ", "█   █ "],
    "N": ["█   █ ", "██  █ ", "█ █ █ ", "█  ██ ", "█   █ "],
    "E": ["█████ ", "█     ", "████  ", "█     ", "█████ "],
    "L": ["█     ", "█     ", "█     ", "█     ", "█████ "],
    "V": ["█   █ ", "█   █ ", "█   █ ", " █ █  ", "  █   "],
    "I": ["█████ ", "  █   ", "  █   ", "  █   ", "█████ "],
    " ": ["   ", "   ", "   ", "   ", "   "],
}


def banner_lines():
    rows = ["".join(_FONT[ch][r] for ch in "PANEL VAI") for r in range(5)]
    out = []
    for i, row in enumerate(rows):
        out.append(" " + c(row, GRADIENT[i + 1], bold=True))
    out.append(" " + c("GLORY BOT V2 PRO", GOLD, bold=True) + "  " + c("\U0001F451", GOLD))
    out.append(" " + c("\u2501" * (width() - 2), ORANGE))
    return out


def show_banner():
    print("\n".join(banner_lines()))
    print()


STATUS_COLOR = (
    ("IN_MATCH", GREEN), ("MATCH", GREEN), ("SEARCH", CYAN), ("IN_TEAM", YELLOW), ("JOINING", YELLOW),
    ("ONLINE", GREEN), ("CONNECT", YELLOW), ("ERROR", RUBY), ("BAN", RUBY), ("OFFLINE", GREY), ("PAUSE", GREY),
)


def status_color(label):
    u = str(label).upper()
    for k, col in STATUS_COLOR:
        if k in u:
            return col
    return WHITE


def log_color(text, level):
    u = str(text).upper()
    if level == "error" or "BANNED" in u or "FAILED" in u:
        return RUBY
    if "MATCH FOUND" in u or "GLORY" in u or "COMPLETE" in u:
        return GREEN
    if "MATCH" in u:
        return GREEN
    if "SEARCH" in u:
        return CYAN
    if "TEAM" in u or "SQUAD" in u or level == "warning":
        return YELLOW
    if "ONLINE" in u or "CLAN" in u:
        return PINK
    return WHITE


# ------------------------------------------------------------------ state ---
class CLIState(br_engine._StubState):
    """Collects bot status + engine log lines so the dashboard can draw them."""

    def __init__(self):
        super().__init__()
        self.alias, self.nick, self.status, self.done, self.live = {}, {}, {}, {}, {}
        self.logs = deque(maxlen=300)
        self.verbose = False

    def _k(self, uid):
        u = str(uid)
        return self.alias.get(u, u)

    def register_account(self, uid=None, nickname="", auth_uid=None, **k):
        key = str(uid)
        if auth_uid:
            self.alias[str(auth_uid)] = key
            for d in (self.status, self.done, self.live):
                if str(auth_uid) in d and key not in d:
                    d[key] = d.pop(str(auth_uid))
            if str(auth_uid) in self.nick and key not in self.nick:
                self.nick[key] = self.nick.pop(str(auth_uid))
        if nickname:
            self.nick[key] = str(nickname)
        self.status.setdefault(key, "CONNECTING")
        self.done.setdefault(key, 0)

    def update_status(self, uid, label=None, count=None, *a, **k):
        key = self._k(uid)
        if label:
            self.status[key] = str(label)
        if isinstance(count, int):
            self.live[key] = count
        self.done.setdefault(key, 0)

    def increment_match(self, uid, *a, **k):
        key = self._k(uid)
        self.done[key] = self.done.get(key, 0) + 1

    def log(self, text, level="info", *a, **k):
        t = str(text)
        if self.verbose or level in ("error", "warning") or any(x in t.upper() for x in SHOW_KEYS):
            self.logs.append((time.strftime("%H:%M:%S"), t, level))


# ------------------------------------------------------------------ menus ---
def ask(prompt, default=None):
    try:
        v = input(prompt).strip()
    except EOFError:
        v = ""
    return v or (default if default is not None else "")


def pick_region(arg):
    if arg:
        return canonical_region(arg)
    clear()
    show_banner()
    print(" " + c("SELECT REGION", GOLD, bold=True))
    print(" " + c("\u2500" * (width() - 2), GREY))
    pal = [51, 45, 39, 46, 82, 118, 154, 190, 226, 220, 214, 208, 202, 213, 207]
    cols = 3
    for i, r in enumerate(REGIONS):
        cell = c(f"{i + 1:>2}", GOLD, bold=True) + c(")", GREY) + " " + c(f"{r:<7}", pal[i % len(pal)], bold=True)
        print(" " + cell, end="" if (i + 1) % cols else "\n")
    if len(REGIONS) % cols:
        print()
    print()
    v = ask(" " + c("\u27a4 Region number or code ", CYAN, bold=True) + c("[BD]", GREY) + ": ", "BD")
    if v.isdigit() and 1 <= int(v) <= len(REGIONS):
        return REGIONS[int(v) - 1]
    return canonical_region(v)


def step_screen(region, bots=None):
    clear()
    show_banner()
    print(" " + c("\u2713 Region : ", GREEN, bold=True) + c(region, GOLD, bold=True))
    if bots is not None:
        print(" " + c("\u2713 Bots   : ", GREEN, bold=True) + c(bots, GOLD, bold=True))
    print()


# -------------------------------------------------------------- dashboard ---
def _fmt_up(sec):
    sec = int(sec)
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h}h {m:02d}m" if h else f"{m}m {sec % 60:02d}s"


def render(state, t0, region, clan):
    W = width()
    rows = shutil.get_terminal_size((60, 40)).lines
    live_total = sum(br_engine._match_counters.values())
    done_total = sum(state.done.values())
    out = list(banner_lines())
    out.append(" " + c("\u25cf LIVE ", GREEN, bold=True) + c(live_total, GREEN, bold=True)
               + c("  \u2713 DONE ", CYAN, bold=True) + c(done_total, CYAN, bold=True)
               + c("  \u2605 GLORY ", GOLD, bold=True) + c(br_engine.GLORY_COUNT, GOLD, bold=True))
    out.append(" " + c("REGION ", GREY) + c(region, WHITE, bold=True)
               + c("  CLAN ", GREY) + c(clan or "-", WHITE, bold=True)
               + c("  UP ", GREY) + c(_fmt_up(time.time() - t0), WHITE, bold=True))
    out.append(" " + c("\u2550" * (W - 2), ORANGE))
    sw = max(10, W - 34)
    for key in sorted(state.status):
        nm = state.nick.get(key, key)[:12]
        st = state.status.get(key, "?")
        col = status_color(st)
        out.append(" " + c(f"{nm:<12}", WHITE, bold=True) + " " + c("\u25cf", col) + " "
                   + c(f"{st[:sw]:<{sw}}", col, bold=True) + c(" L", GREY)
                   + c(f"{state.live.get(key, 0):<2}", GREEN, bold=True) + c(" D", GREY)
                   + c(state.done.get(key, 0), CYAN, bold=True))
    out.append(" " + c("\u2550" * (W - 2), ORANGE))
    out.append(" " + c("LIVE LOG", GOLD, bold=True))
    room = max(4, rows - len(out) - 2)
    for ts, text, level in list(state.logs)[-room:]:
        line = f"{ts} {text}"[: W - 2]
        out.append(" " + c(line, log_color(text, level)))
    return out


async def dashboard(state, t0, region, clan):
    while True:
        frame = render(state, t0, region, clan)
        if USE_COLOR:
            sys.stdout.write("\033[H" + "".join(l + "\033[K\n" for l in frame) + "\033[J")
        else:
            sys.stdout.write("\n".join(frame) + "\n\n")
        sys.stdout.flush()
        await asyncio.sleep(1.0 if USE_COLOR else 15.0)


# ------------------------------------------------------------------- main ---
async def amain(args):
    region = pick_region(args.region)
    step_screen(region)
    bots = args.bots or int(ask(" " + c("\u27a4 How many bots (1-4) ", CYAN, bold=True) + c("[4]", GREY) + ": ", "4") or 4)
    bots = max(1, min(4, bots))
    step_screen(region, bots)
    clan = args.clan if args.clan is not None else ask(
        " " + c("\u27a4 Guild / Clan ID ", CYAN, bold=True) + c("(empty = skip)", GREY) + ": ")
    clan = str(clan).strip()
    if clan and not clan.isdigit():
        print(c(" Clan ID must be numbers only.", RUBY, bold=True))
        return

    state = CLIState()
    state.verbose = args.verbose
    br_engine.set_bot_state(state)
    br_engine._pb = lambda *a, **k: None  # engine text goes into the dashboard log panel instead

    step_screen(region, bots)
    print(" " + c(f"Creating {bots} bots for {region} ...", YELLOW, bold=True))
    loop = asyncio.get_running_loop()
    accounts = await loop.run_in_executor(
        None,
        lambda: AccountGenerator.generate_batch(
            count=bots, region=region, prefix="PANEL_VAI", active_mode=True,
            callback=lambda m: print(" " + c(str(m)[: width() - 3], GREY), flush=True),
        ),
    )
    if not accounts:
        print(c(" [ERR] No bot could be created. Try again later.", RUBY, bold=True))
        return
    print(" " + c(f"{len(accounts)}/{bots} bots ready. Starting...", GREEN, bold=True))
    await asyncio.sleep(1.2)

    gid = f"cli_{int(time.time())}"
    br_engine.set_group_expected_bots(gid, len(accounts))
    t0 = time.time()
    tasks = []
    for a in accounts:
        uid = str(a["uid"])
        state.nick[uid] = str(a.get("name") or uid)
        state.status[uid] = "CONNECTING"
        tasks.append(asyncio.create_task(br_engine.account_loop_guest(
            uid, a["password"], region_override=region, clan_override=clan or None, group_id=gid)))
    tasks.append(asyncio.create_task(dashboard(state, t0, region, clan)))
    clear()
    if USE_COLOR:
        sys.stdout.write("\033[?25l")  # hide cursor
    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        pass
    finally:
        if USE_COLOR:
            sys.stdout.write("\033[?25h")
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def main():
    p = argparse.ArgumentParser(description="PANEL VAI GLORY BOT V2 PRO — terminal controller")
    p.add_argument("--region", help="e.g. BD")
    p.add_argument("--bots", type=int, help="1-4")
    p.add_argument("--clan", help="guild/clan id (numbers)")
    p.add_argument("--verbose", action="store_true", help="show every engine log line")
    args = p.parse_args()
    try:
        asyncio.run(amain(args))
    except KeyboardInterrupt:
        if USE_COLOR:
            sys.stdout.write("\033[?25h")
        print("\n Stopped.")


if __name__ == "__main__":
    main()
