# -*- coding: utf-8 -*-
"""Helpers compartilhados dos testes de QA (OpenCode, pasta tests/).

Contrato (CONSOLIDADO.md, seção 4):
- manifesto `entrega.yaml` na raiz da entrega
- API do aluno: `from entrega import dados` -> `dados.carregar(nome)` (DataFrame)
  e `dados.caminho(nome)` (Path local)
- fontes tentadas em ordem até uma funcionar: kaggle / url / caminho
- override `ENTREGA_DADOS_<NOME>` (maiúsculo) tem prioridade sobre o manifesto
- cache em `~/.cache/entrega/<sha>` (sem caminho absoluto do aluno)
- formatos detectados: csv/tsv/xlsx/json/parquet/zip; `arquivo:` é glob dentro de zip/pasta
- `sha256:` opcional valida integridade
"""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import yaml

PROJETO = Path(__file__).resolve().parents[1]

CSV_UTF8 = "nome;idade;cidade\nAna;21;São Paulo\nJoão;20;Belém\n".encode("utf-8")
CSV_LATIN1 = "nome;idade\nJoão;20\nAna;21\n".encode("latin-1")
CSV_VIRGULA = "nome,idade\nAna,21\nBruno,30\n".encode("utf-8")
CSV_TSV = "nome\tidade\nAna\t21\n".encode("utf-8")


def manifesto(fontes, arquivo="*.csv", sha256=None, nome="estudantes"):
    """Manifesto mínimo dentro do contrato."""
    return {
        "aluno": {"nome": "Aluno Teste", "matricula": "2026001"},
        "atividade": "Atividade exemplo",
        "python": "3.11",
        "entrada": "main.py",
        "dependencias": "requirements.txt",
        "dados": [{"nome": nome, "fontes": fontes, "arquivo": arquivo, "sha256": sha256}],
        "saidas": ["resultados/"],
    }


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def criar_zip(caminho: Path, membros: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, conteudo in membros.items():
            z.writestr(nome, conteudo)
    return caminho


def parece_ptbr(texto: str) -> bool:
    """Heurística: mensagem de erro em pt-BR (acentos ou vocabulário pt), não inglês cru."""
    t = texto.lower()
    if any(p in t for p in ("não", "arquivo", "dados", "entrega", "falha", "erro",
                            "manifesto", "esperado", "formato", "fonte", "cache", "integridade")):
        return True
    return any(ord(c) > 127 for c in texto)  # vogal acentuada


def para_yaml(man: dict) -> str:
    return yaml.safe_dump(man, allow_unicode=True, sort_keys=False)
