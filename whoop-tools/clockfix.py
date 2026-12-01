#!/usr/bin/env python3
"""Set the strap's RTC with the 5-byte SET_CLOCK payload and verify with GET_CLOCK.

On a strap whose clock reset (reads ~1971) the firmware logs "RTC timestamp ... is invalid;
not saving data to flash" and records nothing while you're away. SET_CLOCK needs exactly
[u32 LE unix][0x01] (per github.com/AStrasler/whoop4-ble); the old 9-byte zero-padded
payload is silently ignored. GET_CLOCK only answers inside a drain, so we start one.

Run with the daemon stopped:  .venv/bin/python clockfix.py [address]
"""
import asyncio, struct, sys, time
import whoop


def clock_from(body: bytes):
    # GET_CLOCK reply body (after parse_response drops the status): [u32 LE rtc][u16 subsec][...]
    return struct.unpack_from("<I", body, 0)[0] if len(body) >= 4 else None


async def get_clock(w):
    r = await w.request(whoop.C_GET_CLOCK, b"\x00", timeout=3.0)
    if r is None:
        return None, None
    return clock_from(r["body"]), r["body"].hex(" ")


async def main():
    addr = sys.argv[1] if len(sys.argv) > 1 else await whoop.find()
    if not addr:
        sys.exit("strap not found")
    async with whoop.Whoop(addr) as w:
        w.verbose = False
        await w.init()
        await asyncio.sleep(1.0)
        # start a drain: it opens the command context GET_CLOCK needs
        await w.send(whoop.cmd(whoop.C_SEND_HIST, b"\x00"))
        await asyncio.sleep(1.5)
        before, raw = await get_clock(w)
        print(f"before: rtc={before} raw=[{raw}]")
        await w.set_time()
        await asyncio.sleep(1.0)
        after, raw = await get_clock(w)
        now = int(time.time())
        print(f"after:  rtc={after} raw=[{raw}]  host={now}")
        await w.send(whoop.cmd(whoop.C_ABORT_HIST))
        await asyncio.sleep(0.5)
        if after and abs(after - now) < 120:
            print("CLOCK OK")
        else:
            print("CLOCK NOT SET")


if __name__ == "__main__":
    asyncio.run(main())
