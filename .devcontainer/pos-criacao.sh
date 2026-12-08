#!/usr/bin/env bash
# Instala uv e o pacote `entrega` (modo editável) no Python do contêiner.
set -euo pipefail
python -m pip install --quiet --upgrade pip uv
if [ -f pyproject.toml ]; then
  python -m uv pip install --system --quiet -e .
else
  # Núcleo ainda sem pyproject: expõe a pasta do projeto ao Python.
  python -m uv pip install --system --quiet pyyaml pandas
  python -c "import site,os; open(os.path.join(site.getsitepackages()[0],'entrega_dev.pth'),'w').write(os.getcwd()+'\n')"
fi
python -c "import entrega.avaliador; print('entrega pronto: python -m entrega.avaliador --help')"
