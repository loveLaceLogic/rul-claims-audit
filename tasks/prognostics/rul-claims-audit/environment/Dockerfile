FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
# Terminal agents such as Terminus-2 need tmux and asciinema. Installing them here
# means a trial does not depend on downloading them.
RUN apt-get update \
 && apt-get install -y --no-install-recommends tmux procps \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir --no-deps asciinema==2.4.0
WORKDIR /app
COPY data/ /app/data/
RUN mkdir -p /app/output
