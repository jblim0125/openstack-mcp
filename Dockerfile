FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# HACK: 사내 OpenStack Keystone 이 사설 CA 로 TLS 를 발급한다면
# 아래 두 줄 주석을 풀고 ca-bundle.pem 을 같은 디렉토리에 두세요.
# COPY ca-bundle.pem /usr/local/share/ca-certificates/internal-ca.crt
# RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
#  && update-ca-certificates && rm -rf /var/lib/apt/lists/*

# 로컬 src/ (host/port 패치 포함) 를 직접 install — PyPI 의존 없음
# setuptools-scm 가 git 으로 버전을 추정하려 하므로, 컨테이너에 git 을 안 깔고
# PRETEND_VERSION 으로 우회한다 (pyproject.toml: name=python-openstackmcp-server).
COPY src/ /tmp/openstack-mcp-src/
RUN SETUPTOOLS_SCM_PRETEND_VERSION_FOR_PYTHON_OPENSTACKMCP_SERVER=1.0.0 \
    pip install --no-cache-dir /tmp/openstack-mcp-src/ \
 && rm -rf /tmp/openstack-mcp-src

RUN useradd --create-home --shell /bin/bash mcp
USER mcp
WORKDIR /home/mcp

ENV OS_CLIENT_CONFIG_FILE=/cfg/clouds.yaml
EXPOSE 8080

# 트랜스포트는 ConfigMap 의 TRANSPORT 환경변수로 결정 (stdio/sse/streamable-http)
ENTRYPOINT ["python-openstackmcp-server"]
