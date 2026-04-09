#!/usr/bin/env python3
import os
import sys
import time

FLAG = "/tmp/demo_supervisor_service.ok"

if not os.path.exists(FLAG):
    print("demo_supervisor_service: missing flag file, exiting with status 1", file=sys.stderr, flush=True)
    sys.exit(1)

print("demo_supervisor_service: running", flush=True)
while True:
    print("demo_supervisor_service heartbeat", flush=True)
    time.sleep(5)
