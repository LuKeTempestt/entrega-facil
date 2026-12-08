# Imagem de `entrega avaliar --docker`: roda código de aluno (não confiável)
# como usuário comum, sem rede na execução, com limites de CPU/memória
# (limites e --network none são aplicados no `docker run` pelo avaliador).
#
# Este arquivo é dado do pacote `entrega`. O avaliador monta um contexto
# temporário com este Dockerfile, o wheel do próprio pacote instalado
# (pasta wheel/) e as CAs extras da rede (pasta certs/), e então roda
# `docker build`. Não depende do checkout do repositório.
# Imagens base fixadas por digest (índice multiarquitetura): o mesmo build em qualquer máquina.
# Para atualizar: docker buildx imagetools inspect <imagem:tag> e troque o sha256.
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

COPY --from=ghcr.io/astral-sh/uv:0.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af /uv /uvx /usr/local/bin/

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 --shell /usr/sbin/nologin aluno \
 && mkdir -p /home/aluno/.cache/entrega /home/aluno/.cache/uv/python /work /venv /wheelhouse \
 && chown -R aluno:aluno /home/aluno /work /venv /wheelhouse \
 && chmod 0777 /home/aluno /home/aluno/.cache /home/aluno/.cache/entrega /home/aluno/.cache/uv /home/aluno/.cache/uv/python /work /venv /wheelhouse

# CAs extras (proxy/antivírus que intercepta HTTPS). Pasta pode estar vazia.
COPY certs/ /usr/local/share/ca-certificates/entrega/
RUN find /usr/local/share/ca-certificates/entrega -type f ! -name '*.crt' -delete \
 && update-ca-certificates >/dev/null

ENV HOME=/home/aluno \
    UV_CACHE_DIR=/home/aluno/.cache/uv \
    UV_PYTHON_INSTALL_DIR=/home/aluno/.cache/uv/python \
    UV_LINK_MODE=copy \
    UV_SYSTEM_CERTS=1 \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt \
    REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    PYTHONUTF8=1 \
    PYTHONIOENCODING=utf-8 \
    MPLBACKEND=Agg \
    MPLCONFIGDIR=/tmp/matplotlib

# O próprio pacote `entrega`, a partir do wheel (nunca do checkout).
COPY wheel/ /tmp/wheel/
RUN uv pip install --system --no-cache /tmp/wheel/*.whl \
 && rm -rf /tmp/wheel \
 && python -c "import entrega.avaliador._conteiner, entrega.executor"

USER aluno
WORKDIR /work
CMD ["python", "-m", "entrega.avaliador._conteiner"]
