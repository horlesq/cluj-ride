#!/bin/bash
# Runs fac_seg.py on the server's GPU: tools/fac_seg.sh [limit]
. "$(dirname "${BASH_SOURCE[0]}")/host.env"
ssh $GPU_HOST "docker run --rm --name cluj-facseg --gpus all -e OWL=${OWL:-1} -e WALLS=${WALLS:-/w/raw/mly} -v $REPOS/cluj-ride:/w -e HF_HOME=/w/raw/hf pytorch/pytorch:2.4.1-cuda12.4-cudnn9-runtime bash -c 'pip install -q transformers==4.46.3 scipy pillow 2>&1 | tail -1; python /w/tools/fac_seg.py $*'" 2>&1 | grep -v PROXY_READY
