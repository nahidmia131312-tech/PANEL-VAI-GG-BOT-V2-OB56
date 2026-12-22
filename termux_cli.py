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
    print("\nSelect region:")
    for i, r in enumerate(REGIONS, 1):
        print(f"  {i:>2}) {r}")
    v = ask("Region number or code [BD]: ", "BD")
    if v.isdigit() and 1 <= int(v) <= len(REGIONS):
        return REGIONS[int(v) - 1]
    return canonical_region(v)


async def dashboard(state, interval=15.0):
    t0 = time.time()
    while True:
        await asyncio.sleep(interval)
        live_total = sum(br_engine._match_counters.values())
        print("\n" + "=" * 60)
        print(f" PANEL VAI • {int((time.time() - t0) // 60)}m running • Live matches: {live_total} • Glory: {br_engine.GLORY_COUNT}")
        print("-" * 60)
        for key in sorted(state.status):
            nm = state.nick.get(key, key)
            print(f" {nm:<14} {state.status.get(key, '?'):<22} live {state.live.get(key, 0):<4} done {state.done.get(key, 0)}")
        print("=" * 60 + "\n", flush=True)


async def amain(args):
    verbose = args.verbose
    _orig_pb = br_engine._pb

    def _pb(tag, t, color=br_engine.Colors.WHITE):
        if verbose or tag.strip() in ("✗", "!") or any(k in str(t) for k in SHOW_KEYS):
            _orig_pb(tag, t, color)

    br_engine._pb = _pb

    print("=" * 60)
    print("  PANEL VAI GLORY BOT V2 PRO — Terminal Mode")
    print("=" * 60)
    region = pick_region(args.region)
    bots = args.bots or int(ask("How many bots (1-4) [4]: ", "4") or 4)
    bots = max(1, min(4, bots))
    clan = args.clan if args.clan is not None else ask("Guild / Clan ID (empty = skip): ")
    clan = str(clan).strip()
    if clan and not clan.isdigit():
        print("Clan ID must be numbers only.")
        return

    state = CLIState()
    br_engine.set_bot_state(state)

    print(f"\n[GEN] Creating {bots} bots for {region} ...")
    loop = asyncio.get_running_loop()
    accounts = await loop.run_in_executor(
        None,
        lambda: AccountGenerator.generate_batch(
            count=bots, region=region, prefix="PANEL_VAI", active_mode=True,
            callback=lambda m: print("[GEN]", m, flush=True),
        ),
    )
    if not accounts:
        print("[ERR] No bot could be created. Try again later.")
        return
    print(f"[GEN] {len(accounts)}/{bots} bots ready. Starting...\n")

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
