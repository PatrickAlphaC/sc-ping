# Base debian build (latest).
FROM mcr.microsoft.com/vscode/devcontainers/base:debian

# System deps: Java (for signal-cli) + basic tools.
RUN apt-get update && apt-get install -y \
    tar \
    default-jre-headless \
    && apt-get autoremove -y && apt-get clean -y

# Set the default shell to zsh.
ENV SHELL=/usr/bin/zsh
SHELL ["/usr/bin/zsh", "-c"]

# Dropping privileges.
USER vscode

# Install uv and add to PATH.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
ENV PATH="/home/vscode/.local/bin:$PATH"

# Install signal-cli (architecture-aware).
ENV SIGNAL_CLI_VERSION=0.14.1
RUN ARCH=$(dpkg --print-architecture) && \
    case $ARCH in \
      amd64) ARCH_TYPE=x86-64 ;; \
      arm64) ARCH_TYPE=aarch64 ;; \
      *) echo "Unsupported architecture: $ARCH" && exit 1 ;; \
    esac && \
    curl -L "https://github.com/AsamK/signal-cli/releases/download/v${SIGNAL_CLI_VERSION}/signal-cli-${SIGNAL_CLI_VERSION}-Linux-${ARCH_TYPE}.tar.gz" \
      -o /tmp/signal-cli.tar.gz && \
    sudo tar xf /tmp/signal-cli.tar.gz -C /opt && \
    sudo ln -s /opt/signal-cli-${SIGNAL_CLI_VERSION}/bin/signal-cli /usr/local/bin/signal-cli && \
    rm /tmp/signal-cli.tar.gz

# Copy project into container (non-mounted).
COPY --chown=vscode:vscode . /workspace
WORKDIR /workspace

# Clean up.
RUN sudo apt-get autoremove -y && sudo apt-get clean -y
