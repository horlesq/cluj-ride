#!/bin/bash
# Like gpu.sh but in WebKit (Safari's engine, software drawing, so very slow): tools/webkit.sh "shot:name:x,z,heading,camera"
cd "$(dirname "$0")" && printf '%s\n' "$@" > .gpu-args; R=/home/horly/claude-work/repos
ssh horly-server "docker run --rm --init --ipc=host --name cluj-webkit-test -e BROWSER=webkit -e MEM=1 -e TOUCH=1 -e SIZE='${SIZE:-390x700}' -e QUERY='$QUERY' ${SITE:+-e SITE=$SITE} -v $R/cluj-ride:/w:ro -v $R/.tools/cluj-gpu:/out mcr.microsoft.com/playwright/python:v1.63.0-noble bash -c 'pip list 2>/dev/null | grep -qi ^playwright || pip install -q --break-system-packages playwright==1.63.0 2>/dev/null; mapfile -t A < /w/tools/.gpu-args; timeout 480 python3 /w/tools/gpu.py /w/dist /out \"\${A[@]}\"'" 2>&1 | grep -v PROXY_READY
