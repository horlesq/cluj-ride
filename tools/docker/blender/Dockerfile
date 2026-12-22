# Blender (headless) for building the game's models: tools/blender/*.py
FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils libx11-6 libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libgl1 libegl1 libsm6 libice6 libgomp1 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL https://download.blender.org/release/Blender4.5/blender-4.5.18-linux-x64.tar.xz | tar -xJ -C /opt && ln -s /opt/blender-4.5.18-linux-x64/blender /usr/local/bin/blender
RUN /opt/blender-4.5.18-linux-x64/4.5/python/bin/python3.11 -m pip install -q pillow scipy
ENTRYPOINT ["blender", "-b", "--python-exit-code", "1"]
