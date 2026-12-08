# Live terminal dashboard for a Hugging Face Space (Docker SDK): serves `factory tui` over the web.
#
# Build context is assembled by scripts/build-space.sh (this file + start.sh + README.md + source + demo_run/).
# Read-only by design: the only program reachable from the browser is the dashboard, which only reads demo_run/.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUTF8=1 \
    LANG=C.UTF-8 \
    TERM=xterm-256color

# ttyd: static release binary, checksum-pinned (Debian stable has no package).
ARG TTYD_VERSION=1.7.7
ARG TTYD_SHA256_X86_64=8a217c968aba172e0dbf3f34447218dc015bc4d5e59bf51db2f2cd12b7be4f55
ARG TTYD_SHA256_AARCH64=b38acadd89d1d396a0f5649aa52c539edbad07f4bc7348b27b4f4b7219dd4165
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl bash \
    && rm -rf /var/lib/apt/lists/* \
    && arch="$(uname -m)" \
    && case "$arch" in \
         x86_64) sha="$TTYD_SHA256_X86_64" ;; \
         aarch64) sha="$TTYD_SHA256_AARCH64" ;; \
         *) echo "unsupported arch: $arch" >&2; exit 1 ;; \
       esac \
    && curl -fsSL -o /usr/local/bin/ttyd "https://github.com/tsl0922/ttyd/releases/download/${TTYD_VERSION}/ttyd.${arch}" \
    && echo "${sha}  /usr/local/bin/ttyd" | sha256sum -c - \
    && chmod +x /usr/local/bin/ttyd

# Spaces run the container as uid 1000.
RUN useradd -m -u 1000 user
WORKDIR /app

# The dashboard only needs these four third-party packages (Harbor and the LLM stack are not used to view a run);
# versions come from the project lockfile.
COPY requirements.lock pyproject.toml README.md ./
RUN pip install -c requirements.lock openai pydantic python-dotenv rich
COPY src ./src
RUN pip install --no-deps .

COPY --chown=user:user demo_run /app/demo_run
COPY --chown=user:user start.sh /app/start.sh
RUN chmod +x /app/start.sh

USER user
EXPOSE 7860
CMD ["ttyd", "--port", "7860", "--writable", "--max-clients", "30", \
     "-t", "fontSize=15", "-t", "titleFixed=Innodata Task Factory", \
     "bash", "/app/start.sh"]
