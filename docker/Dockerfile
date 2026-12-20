FROM debian:13-slim

LABEL org.opencontainers.image.title="FFmpeg Waveform Generator"
LABEL org.opencontainers.image.description="Generate waveform images and videos from audio files with FFmpeg"
LABEL org.opencontainers.image.licenses="MIT"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        ffmpeg \
        jq \
        libfile-mimeinfo-perl \
        passwd \
        util-linux \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --create-home --shell /bin/bash app

WORKDIR /app
COPY --chown=app:app src/ /app/src/

RUN mkdir /work \
    && chown app:app /work

USER app
WORKDIR /work

ENTRYPOINT ["/app/src/generate_waveform.sh"]
