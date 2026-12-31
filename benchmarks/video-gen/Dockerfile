# ComfyUI for the Radeon cards (RDNA 4, gfx1201). Run get-wheels.sh first, then:
#   docker build -t comfyui:rocm10.2 --build-context wheels=/mnt/fast/comfyui/wheels .
# PyTorch's own ROCm must be 10.1 or newer: 10.0 makes noise or black frames on these cards.
FROM python:3.12-slim-trixie
ARG COMFY=v0.50.0
RUN apt-get update && apt-get install -y --no-install-recommends git ffmpeg libgl1 libglib2.0-0 libdrm2 libdrm-amdgpu1 libnuma1 libelf1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv
# pip, not uv: uv refuses rocm-sdk-core for its "amdclang++" command. --no-deps leaves out the other GPU families.
RUN --mount=type=bind,from=wheels,target=/wheels pip install --no-cache-dir --no-deps /wheels/*.whl
# There is no ROCm build of torchvision; since 0.29 one build works with any torch from 2.14 on, so take the CPU one.
RUN uv pip install --system --no-cache --no-deps --index-url https://download.pytorch.org/whl/cpu torchvision==0.29.1+cpu
RUN git clone --depth 1 --branch $COMFY https://github.com/Comfy-Org/ComfyUI /opt/ComfyUI
COPY no-rocm-meta.txt /tmp/
RUN uv pip install --system --no-cache --override /tmp/no-rocm-meta.txt -r /opt/ComfyUI/requirements.txt filelock typing-extensions setuptools sympy networkx jinja2 fsspec
WORKDIR /opt/ComfyUI
ENTRYPOINT ["python", "main.py"]
