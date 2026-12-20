#!/bin/bash
# Start Saleae Logic 2 headless with the automation server on port 10430.
cd ~/logic2
pkill -x Logic.bin; pkill -x Xvfb; sleep 2
nohup xvfb-run -a -s "-screen 0 1280x800x24" ./Logic.AppImage --no-sandbox --ignore-gpu-blocklist --use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --automation --automationPort 10430 > logic.log 2>&1 &
for i in $(seq 1 10); do sleep 5; ss -ltn | grep -q 10430 && break; done
ss -ltn | grep 10430 || echo "port not open"
grep -v StagingBuffer logic.log | tail -5 | cut -c1-200
