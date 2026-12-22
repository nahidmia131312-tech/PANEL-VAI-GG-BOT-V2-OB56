# -*- coding: utf-8 -*-
# ==============================================================================
#  PANEL VAI GLORY BOT V2 PRO — Terminal (Termux) Controller
#  Run:  python termux_cli.py            (asks region / bots / clan)
#        python termux_cli.py --region BD --bots 4 --clan 3101807266
#  Keep this file in the same folder as br_engine.py and guest_generator.py.
# ==============================================================================
import argparse
import asyncio
import sys
import time

import br_engine
from guest_generator import AccountGenerator, canonical_region

REGIONS = ["BD", "IND", "PK", "ID", "SG", "ME", "TH", "VN", "BR", "NA", "SAC", "EUROPE", "CIS", "LK", "TW"]
SHOW_KEYS = ("MATCH", "SQUAD", "SEARCH", "ONLINE", "CLAN", "BANNED", "RECONNECT", "TEAM", "GLORY")

# ---------------------------------------------------------------- colours ---
import os
USE_COLOR = (sys.stdout.isatty() or os.environ.get("FORCE_COLOR")) and not os.environ.get("NO_COLOR")
RST = "\033[0m"


def c(text, fg=None, bold=False, bg=None):
    """Wrap text in 256-colour ANSI (plain text when colour is off)."""
    if not USE_COLOR:
        return str(text)
    codes = []
    if bold:
        codes.append("1")
    if fg is not None:
        codes.append(f"38;5;{fg}")
    if bg is not None:
        codes.append(f"48;5;{bg}")
    return f"\033[{';'.join(codes)}m{text}{RST}"


GOLD, ORANGE, RUBY, GREEN, CYAN, YELLOW, GREY, WHITE, PINK = 220, 208, 196, 46, 51, 226, 245, 255, 213
GRADIENT = [226, 220, 214, 208, 202, 196]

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


def banner():
    rows = ["".join(_FONT[ch][r] for ch in "PANEL VAI") for r in range(5)]
    out = [""]
    for i, row in enumerate(rows):
        out.append("  " + c(row, GRADIENT[i + 1], bold=True))
    out.append("  " + c("GLORY BOT V2 PRO", GOLD, bold=True) + "  " + c("\U0001F451", GOLD))
    out.append("  " + c("\u2501" * 44, ORANGE))
    out.append("")
    return "\n".join(out)


def box_line(width=62, ch="\u2550", color=ORANGE):
    return c(ch * width, color)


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


class CLIState(br_engine._StubState):
    """Collects bot status so the terminal can show a live table."""

    def __init__(self):
        super().__init__()
        self.alias = {}
        self.nick = {}
        self.status = {}
        self.done = {}
        self.live = {}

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


def ask(prompt, default=None):
    try:
        v = input(prompt).strip()
    except EOFError:
        v = ""
    return v or (default if default is not None else "")


def pick_region(arg):
    if arg:
        return canonical_region(arg)
    print(c("  SELECT REGION", GOLD, bold=True))
    print("  " + c("\u2500" * 44, GREY))
    pal = [51, 45, 39, 46, 82, 118, 154, 190, 226, 220, 214, 208, 202, 213, 207]
    cols = 3
    for i, r in enumerate(REGIONS):
        cell = c(f"{i + 1:>2}", GOLD, bold=True) + c(")", GREY) + " " + c(f"{r:<7}", pal[i % len(pal)], bold=True)
        print("  " + cell, end="" if (i + 1) % cols else "\n")
    if len(REGIONS) % cols:
        print()
    print()
    v = ask(c("  \u27a4 Region number or code ", CYAN, bold=True) + c("[BD]", GREY) + ": ", "BD")
    if v.isdigit() and 1 <= int(v) <= len(REGIONS):
        return REGIONS[int(v) - 1]
    return canonical_region(v)


def _fmt_up(sec):
    sec = int(sec)
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h}h {m:02d}m" if h else f"{m}m {sec % 60:02d}s"


async def dashboard(state, interval=15.0):
    t0 = time.time()
    while True:
        await asyncio.sleep(interval)
        live_total = sum(br_engine._match_counters.values())
        done_total = sum(state.done.values())
        glory = br_engine.GLORY_COUNT
        W = 62
        print("\n" + box_line(W))
        print(" " + c("\U0001F451 PANEL VAI", GOLD, bold=True)
              + c("  \u2502 ", GREY) + c("UPTIME ", GREY) + c(_fmt_up(time.time() - t0), WHITE, bold=True)
              + c("  \u2502 ", GREY) + c("BOTS ", GREY) + c(len(state.status), WHITE, bold=True))
        print(" " + c("\u25cf LIVE ", GREEN, bold=True) + c(live_total, GREEN, bold=True)
              + c("   \u2713 COMPLETED ", CYAN, bold=True) + c(done_total, CYAN, bold=True)
              + c("   \u2605 GLORY ", GOLD, bold=True) + c(glory, GOLD, bold=True))
        print(c("\u2500" * W, GREY))
        for key in sorted(state.status):
            nm = state.nick.get(key, key)
            st = state.status.get(key, "?")
            col = status_color(st)
            print(" " + c(f"{nm:<14}", WHITE, bold=True) + " " + c("\u25cf ", col) + c(f"{st[:22]:<22}", col, bold=True)
                  + c(" live ", GREY) + c(f"{state.live.get(key, 0):<3}", GREEN, bold=True)
                  + c(" done ", GREY) + c(state.done.get(key, 0), CYAN, bold=True))
        print(box_line(W) + "\n", flush=True)


async def amain(args):
    verbose = args.verbose
    _orig_pb = br_engine._pb

    def _pb(tag, t, color=br_engine.Colors.WHITE):
        if verbose or tag.strip() in ("✗", "!") or any(k in str(t) for k in SHOW_KEYS):
            _orig_pb(tag, t, color)

    br_engine._pb = _pb

    print(banner())
    region = pick_region(args.region)
    bots = args.bots or int(ask(c("  \u27a4 How many bots (1-4) ", CYAN, bold=True) + c("[4]", GREY) + ": ", "4") or 4)
    bots = max(1, min(4, bots))
    clan = args.clan if args.clan is not None else ask(c("  \u27a4 Guild / Clan ID ", CYAN, bold=True) + c("(empty = skip)", GREY) + ": ")
    clan = str(clan).strip()
    if clan and not clan.isdigit():
        print(c("Clan ID must be numbers only.", RUBY, bold=True))
        return

    state = CLIState()
    br_engine.set_bot_state(state)

    print("\n" + c(f"[GEN] Creating {bots} bots for {region} ...", YELLOW, bold=True))
    loop = asyncio.get_running_loop()
    accounts = await loop.run_in_executor(
        None,
        lambda: AccountGenerator.generate_batch(
            count=bots, region=region, prefix="PANEL_VAI", active_mode=True,
            callback=lambda m: print(c("[GEN] " + str(m), GREY), flush=True),
        ),
    )
    if not accounts:
        print(c("[ERR] No bot could be created. Try again later.", RUBY, bold=True))
        return
    print(c(f"[GEN] {len(accounts)}/{bots} bots ready. Starting...", GREEN, bold=True) + "\n")

    gid = f"cli_{int(time.time())}"
    br_engine.set_group_expected_bots(gid, len(accounts))
    tasks = []
    for a in accounts:
        uid = str(a["uid"])
        state.nick[uid] = str(a.get("name") or uid)
        tasks.append(asyncio.create_task(br_engine.account_loop_guest(
            uid, a["password"], region_override=region, clan_override=clan or None, group_id=gid)))
    tasks.append(asyncio.create_task(dashboard(state)))
    try:
        await asyncio.gather(*tasks)
    except asyncio.CancelledError:
        pass
    finally:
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
        print("\nStopped.")


if __name__ == "__main__":
    main()
