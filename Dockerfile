# Base image includes Playwright's system dependencies and a matching
# Chromium browser.
FROM mcr.microsoft.com/playwright/python:v1.44.0-jammy

# Set the working directory inside the container.
WORKDIR /app

# Python should not write .pyc files and should not buffer stdout.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Copy the project definition and install the package plus its deps.
COPY pyproject.toml ./
RUN pip install --no-cache-dir -e . \
 && playwright install chromium

# Copy the rest of the source tree.
COPY agentcore ./agentcore
COPY scripts ./scripts
COPY tests ./tests
COPY scope.json ./
COPY README.md ./

# Create the runtime state directories and a non-root user.
RUN useradd -m agent \
 && mkdir -p /app/logs /app/checkpoints /app/reports /app/workspace \
 && chown -R agent /app
USER agent

# Default command: run the mock server smoke test workflow manually
# with `docker compose run agent python -m scripts.run "..."`.
CMD ["python", "-m", "scripts.run"]
