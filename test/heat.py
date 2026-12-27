"""How warm the graphics card gets while Qwen4 writes without a stop.   python3 test/heat.py [seconds]"""
import json
import os
import sys
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from workshop import model

SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
model.ready()
got = [0]


def write():
    body = {"messages": [{"role": "user", "content": "Write a long TypeScript program for a garage with bookings, cars and invoices."}], "max_tokens": 16000, "stream": True, "ignore_eos": True, "chat_template_kwargs": {"enable_thinking": False}}
    with urllib.request.urlopen(urllib.request.Request(f"http://{model.SETTINGS['address']}/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=600) as r:
        for line in r:
            got[0] += line.startswith(b"data: {")


threading.Thread(target=write, daemon=True).start()
began, warm, before, rests = time.time(), [], 0, 0
while time.time() - began < SECONDS:
    time.sleep(1)
    warm.append(model.heat())
    rests += got[0] == before
    before = got[0]
    if len(warm) % 5 == 0:
        print(f"{len(warm):>4} s  {warm[-1]} degrees  {got[0]} tokens")
print(f"hottest {max(warm)} degrees, {got[0] / SECONDS:.0f} tokens a second, stood still {rests} of {SECONDS} s")
