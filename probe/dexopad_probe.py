"""DexoPad BLE probe. Usage: dexopad_probe.py scan | info | demo | amwifi [--chip ID]

scan and info send no input to the host. demo moves the mouse in a small
square and types one word. amwifi reads WIFICFG (read-only) and toggles the
auto-move feature on for a few seconds, then off again. Never sends TEST
(reboots into firmware update) and never sends WIFICFG with a colon (that is
the write form).
"""
import argparse, asyncio, hashlib, sys
from bleak import BleakClient, BleakScanner

UUIDS = {
    "4e5be199-71bb-45c2-9116-2bf878d5bda6": "3045ce65-fc1e-4b85-aa21-0b90d0a5a776",
    "12345678-1234-1234-1234-1234567890ab": "abcd1234-5678-5678-5678-abcdefabcdef",
}


async def find(seconds=8.0):
    found = {}
    res = await BleakScanner.discover(timeout=seconds, return_adv=True, service_uuids=list(UUIDS))
    for dev, adv in res.values():
        svc = next((u for u in adv.service_uuids if u in UUIDS), None)
        if not svc:
            continue
        raw = adv.manufacturer_data.get(0xFFFF, b"")[:6].hex().upper()
        # The app shows the first 16 hex digits of SHA-256(chip id) as device id.
        shown = hashlib.sha256(raw.encode()).hexdigest()[:16].upper() if raw else "?"
        found[shown] = (dev, svc, adv.rssi)
    return found


class Dongle:
    def __init__(self, dev, svc):
        self.client, self.char = BleakClient(dev, timeout=15), UUIDS[svc]
        self.waiters, self.seq, self.other, self.tasks = {}, 0, [], set()

    async def __aenter__(self):
        await self.client.connect()
        try:
            await self.client.start_notify(self.char, self._notify)
        except BaseException:
            await self.client.disconnect()
            raise
        return self

    async def __aexit__(self, *exc):
        await self.client.disconnect()

    def _notify(self, _char, data):
        text = bytes(data).decode("utf8", "replace")
        if text.startswith("PING:"):
            task = asyncio.ensure_future(self.send("PONG:" + text[5:]))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
            return
        for prefix, fut in self.waiters.items():
            if text.startswith(prefix) and not fut.done():
                fut.set_result(text[len(prefix):])
                return
        self.other.append(text)

    async def send(self, text):
        await self.client.write_gatt_char(self.char, text.encode(), response=False)

    async def ask(self, cmd, timeout=3.0):
        self.seq += 1
        prefix = f"{cmd}:{self.seq:04X}:"
        fut = self.waiters[prefix] = asyncio.get_running_loop().create_future()
        try:
            await self.send(prefix[:-1])
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return None
        finally:
            del self.waiters[prefix]

    async def collect(self, seconds):
        """Gather unsolicited notifications for a while."""
        self.other.clear()
        await asyncio.sleep(seconds)
        return list(self.other)


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["scan", "info", "demo", "amwifi"])
    ap.add_argument("--chip", help="device id as shown by scan")
    args = ap.parse_args()
    found = await find()
    for shown, (_, svc, rssi) in found.items():
        print(f"found {shown} rssi={rssi} uuid={'new' if svc.startswith('4e5b') else 'legacy'}")
    if not found:
        sys.exit("no DexoPad found")
    if args.mode == "scan":
        return
    if args.chip is None and len(found) > 1:
        sys.exit("several dongles: choose one with --chip")
    if args.chip and args.chip not in found:
        sys.exit("that dongle was not found")
    dev, svc, _ = found[args.chip or next(iter(found))]
    async with Dongle(dev, svc) as d:
        version = await d.ask("V")
        print("version:", version)
        if version is None:
            sys.exit("no answer to V, stopping")
        if args.mode == "info":
            print("layout:", await d.ask("KBLGET"))
            print("queue:", await d.ask("Q"))
            wifi = await d.ask("WIFIGET")  # the SSID is private: flags only
            print("wifi:", wifi.split("SSID:")[0].rstrip(",") if wifi else wifi)
            await d.send("LED")
            await asyncio.sleep(1)
            print("led:", [t for t in d.other if t.startswith("LED,")])
        elif args.mode == "demo":
            for dx, dy in [(60, 0), (0, 60), (-60, 0), (0, -60)]:
                await d.send(f"M,{dx},{dy}")
                await asyncio.sleep(0.3)
            word = "dexotest"
            for i in range(0, len(word), 6):
                await d.send("U,ASCII," + ",".join(f"{ord(c):04X}" for c in word[i:i + 6]))
                await asyncio.sleep(0.2)
            await asyncio.sleep(1)
            print("sent: mouse square and the word", word, "- queue:", await d.ask("Q"))
        elif args.mode == "amwifi":
            # WIFICFG query (read-only): send the bare word, never "WIFICFG:<...>"
            # which is the write form. The device isn't on Wi-Fi, so expect a
            # disconnected status.
            await d.send("WIFICFG")
            print("WIFICFG notifications:", await d.collect(1.5) or "(none)")
            # Auto-move: AM,1 makes the pointer jiggle (hardware anti-sleep).
            # Always turned back off with AM,0.
            print("enabling auto-move (AM,1) for 3 s - the pointer may jiggle")
            try:
                await d.send("AM,1")
                got = await d.collect(3.0)
                print("AM,1 notifications:", [t for t in got if t.startswith("AM")] or got[-3:] or "(none)")
            finally:
                await d.send("AM,0")
                got = await d.collect(1.5)
                print("AM,0 notifications:", [t for t in got if t.startswith("AM")] or got[-3:] or "(none)")


asyncio.run(main())
