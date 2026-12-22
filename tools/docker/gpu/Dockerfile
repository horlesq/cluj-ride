# Headless Chromium on a real NVIDIA GPU. The host has no GL libraries, so they are installed here;
# the driver version must match the host kernel module (nvidia-smi).
FROM mcr.microsoft.com/playwright/python:v1.63.0-noble
ARG DRV=580.196.07
RUN pip install --break-system-packages -q playwright==1.63.0
RUN apt-get update && (apt-get install -y --no-install-recommends "libnvidia-gl-580=${DRV}*" vulkan-tools ffmpeg || (apt-cache madison libnvidia-gl-580; exit 1)) && rm -rf /var/lib/apt/lists/*
