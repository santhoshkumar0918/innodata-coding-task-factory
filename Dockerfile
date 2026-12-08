# syntax=docker/dockerfile:1
#
# Task Factory image: the `factory` CLI, Harbor 0.25.0 and the Docker client.
#
# The factory builds and runs one Docker container per task (through Harbor), so this image needs
# access to a Docker daemon. It does not run one itself. Mount the host's socket, and mount the
# working directory at the SAME absolute path so the bind mounts Harbor creates resolve on the host:
#
#   docker build -t task-factory .
#   docker run --rm -it \
#     -v /var/run/docker.sock:/var/run/docker.sock \
#     -v "$PWD":"$PWD" -w "$PWD" --env-file .env \
#     task-factory tui --out runs/submission_5
#
# See README ("Run in Docker, Codespaces or the browser") for the full set of commands.
FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUTF8=1

# git (worktrees, novelty fetch), bash, and the Docker client + compose + buildx that Harbor shells out to.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git bash less \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc \
    && chmod a+r /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian bookworm stable" \
        > /etc/apt/sources.list.d/docker.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends docker-ce-cli docker-compose-plugin docker-buildx-plugin \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/factory

# Dependencies first (cached until requirements.lock changes), then the package.
COPY requirements.lock ./
RUN pip install -r requirements.lock

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-deps .

COPY scripts /opt/factory/scripts
RUN chmod +x /opt/factory/scripts/*.sh

ENTRYPOINT ["factory"]
CMD ["--help"]
