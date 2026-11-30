FROM condaforge/miniforge3:24.11.3-2

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /app

# Single env at /app/env: the server imports the scripts (mxfold2, torch) in-process, and
# the job manager launches scripts with a bare "python" (resolved via PATH).
# Locally these were split across env/ (server, py3.10) and env_py37/ (mxfold2 + torch 1.9).
# fastmcp needs py>=3.10; mxfold2 declares torch<2 and numpy<2, so use torch 1.13.1 (py3.10).
# All tools default to gpu=-1 (CPU) and MXfold2 is light, so the CPU torch build is used.
RUN mamba create -y -p /app/env python=3.10 pip && mamba clean -afy
RUN /app/env/bin/pip install --no-cache-dir \
      torch==1.13.1 --index-url https://download.pytorch.org/whl/cpu
RUN /app/env/bin/pip install --no-cache-dir \
      fastmcp==2.14.1 "mcp<2" pydantic-settings loguru "numpy<2" pandas==2.2.3 tqdm click

# MXfold2 (pybind11 C++ extension, no libtorch linkage) from the pinned commit.
# Pretrained TrainSetAB.{conf,pth} ship inside the package (mxfold2/models).
ARG MXFOLD2_COMMIT=51b213676708bebd664f0c40873a46e09353e1ee
RUN apt-get update && apt-get install -y --no-install-recommends g++ \
    && for i in 1 2 3; do git clone https://github.com/mxfold/mxfold2 /tmp/mxfold2 && break || (rm -rf /tmp/mxfold2; sleep 5); done \
    && git -C /tmp/mxfold2 checkout ${MXFOLD2_COMMIT} \
    && /app/env/bin/pip install --no-cache-dir "pybind11<3" poetry-core setuptools wheel \
    && /app/env/bin/pip install --no-cache-dir --no-deps --no-build-isolation /tmp/mxfold2 \
    && rm -rf /tmp/mxfold2 \
    && apt-get purge -y g++ && apt-get autoremove -y && rm -rf /var/lib/apt/lists/* \
    && cd /tmp && /app/env/bin/python -c "import mxfold2.interface, mxfold2, os; print('mxfold2 ok', os.listdir(os.path.join(os.path.dirname(mxfold2.__file__), 'models')))"

COPY --chmod=a+rX src/ ./src/
COPY --chmod=a+rX scripts/ ./scripts/
COPY --chmod=a+rX configs/ ./configs/
COPY --chmod=a+rX examples/ ./examples/

RUN mkdir -p /app/jobs /app/results /app/tmp \
    && chmod a+rwx /app/jobs /app/results /app/tmp

ENV HOME=/tmp \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    NUMBA_CACHE_DIR=/tmp/numba_cache \
    TORCHINDUCTOR_CACHE_DIR=/tmp/torch_cache \
    PATH=/app/env/bin:$PATH
ENTRYPOINT []
CMD ["/app/env/bin/python", "src/server.py"]
