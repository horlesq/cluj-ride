#!/bin/bash
# Runs tools/exp.py in the Playwright container on horly-server. Args: name=js ...
OUT=/home/horly/claude-work/repos/.tools/cluj-shots
printf '%s\n' "$@" > /home/ubuntu/work/repos/cluj-ride/tools/.exp-args
ssh horly-server "docker run --rm --init --ipc=host -v /home/horly/claude-work/repos/cluj-ride:/w -v $OUT:/out mcr.microsoft.com/playwright/python:v1.63.0-noble bash -c 'pip install --break-system-packages -q playwright==1.63.0 2>/dev/null; mapfile -t A < /w/tools/.exp-args; python3 /w/tools/exp.py /w/dist /out \"\${A[@]}\"'" 2>&1 | grep -v -e deprecated -e PROXY_READY
