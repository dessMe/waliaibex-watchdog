# Multi-stage build for the Go fetcher. First stage compiles a static
# binary. Second stage ships only that binary in a minimal image.

# --- Stage 1: build ---
FROM golang:1.22-alpine AS build

# Work inside /src.
WORKDIR /src

# Copy the module files first and download dependencies. This layer
# caches so subsequent builds skip the download.
COPY go/fetcher/go.mod ./
RUN go mod download

# Copy the source.
COPY go/fetcher/ ./

# Build a static binary. CGO disabled so the binary has no libc
# dependency and can run in an empty scratch-like image.
RUN CGO_ENABLED=0 go build -o /fetcher-server .

# --- Stage 2: runtime ---
FROM alpine:3.20

# Copy the static binary.
COPY --from=build /fetcher-server /usr/local/bin/fetcher-server

# The service listens on 7090.
EXPOSE 7090

# Run it.
CMD ["fetcher-server"]
