#!/bin/bash
# Like gpu.sh but in WebKit (Safari's engine, software drawing, so very slow): tools/webkit.sh "shot:name:x,z,heading,camera"
. "$(dirname "${BASH_SOURCE[0]}")/host.env"; exec 9>/tmp/cluj-webkit.lock; flock 9
cd "$(dirname "$0")" && printf '%s\n' "$@" > .gpu-args; R=$REPOS; N=$(basename "$(cd .. && pwd)"); O=cluj-gpu${N#cluj-ride}; mkdir -p ../../.tools/$O
ssh $GPU_HOST "docker run --rm --init --ipc=host --name cluj-webkit-test -e BROWSER=webkit -e MEM=1 -e TOUCH=1 -e SIZE='${SIZE:-390x700}' -e QUERY='$QUERY' ${SITE:+-e SITE=$SITE} -v $R/$N:/w:ro -v $R/.tools/$O:/out mcr.microsoft.com/playwright/python:v1.63.0-noble bash -c 'pip list 2>/dev/null | grep -qi ^playwright || pip install -q --break-system-packages playwright==1.63.0 2>/dev/null; mapfile -t A < /w/tools/.gpu-args; timeout 480 python3 /w/tools/gpu.py /w/${DIST:-dist} /out \"\${A[@]}\"'" 2>&1 | grep -v PROXY_READY
