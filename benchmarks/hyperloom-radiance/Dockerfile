# hyperloom-radiance: Radiance's own `build` stage (ROCm 10.1 dev, the VOPD-repeatable compiler, g++-14, FFmpeg,
# /src = the 2.9.0 tree, /build = its configured gfx1201 build) plus what Hyperloom needs to run in it.
#   cd ~/code/radiance && docker/build.sh --target build -t gfx1201 -j 6      # -> image radiance-build
#   docker build -t hyperloom-radiance ~/code/local-llm-benchmarks/benchmarks/hyperloom-radiance
# Hyperloom itself is installed at container start from the mounted repo into /opt/hl (see launch.sh).
FROM radiance-build
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      python3 python3-venv python3-pip git rsync curl ca-certificates procps util-linux bubblewrap \
 && rm -rf /var/lib/apt/lists/*
ENV GPU_MAX_ALLOC_PERCENT=100 GPU_MAX_HEAP_SIZE=100
WORKDIR /
