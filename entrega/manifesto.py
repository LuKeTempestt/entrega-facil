"""Leitura e validação do contrato entrega.yaml."""

import re
from pathlib import Path, PureWindowsPath

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
    field_validator,
    model_validator,
)

from entrega.erros import ErroManifesto

NOME_MANIFESTO = "entrega.yaml"


def variavel_dados(nome: str) -> str:
    return "ENTREGA_DADOS_" + nome.upper().replace("-", "_")


def caminho_relativo(valor: str) -> str:
    normalizado = valor.replace(chr(92), "/")
    if (
        not valor.strip()
        or PureWindowsPath(valor).drive
        or normalizado.startswith("/")
        or ".." in normalizado.split("/")
    ):
        raise ErroManifesto(f"Use um caminho relativo à entrega, sem '..': {valor!r}.")
    return normalizado


def caminho_interno(raiz: Path, valor: str) -> Path:
    caminho = (raiz / caminho_relativo(valor)).resolve()
    if not caminho.is_relative_to(raiz.resolve()):
        raise ErroManifesto(f"O caminho {valor!r} aponta para fora da entrega.")
    return caminho


class Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class Aluno(Modelo):
    nome: str
    matricula: str


class Fonte(Modelo):
    kaggle: str | None = None
    url: str | None = None
    caminho: str | None = None

    @model_validator(mode="after")
    def validar_fonte(self) -> "Fonte":
        valores = [
            valor
            for valor in (self.kaggle, self.url, self.caminho)
            if valor is not None
        ]
        if len(valores) != 1 or not valores[0]:
            raise ErroManifesto(
                "Cada fonte deve declarar exatamente um valor: kaggle, url ou caminho."
            )
        if self.caminho is not None:
            caminho_relativo(self.caminho)
        if self.url is not None and not self.url.startswith(("https://", "http://")):
            raise ErroManifesto("A fonte url deve começar com https:// ou http://.")
        return self


class Base(Modelo):
    nome: str
    fontes: tuple[Fonte, ...]
    arquivo: str | None = None
    sha256: str | None = None

    @model_validator(mode="after")
    def validar_base(self) -> "Base":
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", self.nome):
            raise ErroManifesto(
                f"Nome de base inválido: {self.nome!r}. Use letras ASCII, números, hífen ou sublinhado."
            )
        if not self.fontes:
            raise ErroManifesto(f"Declare pelo menos uma fonte para {self.nome!r}.")
        if self.arquivo is not None:
            caminho_relativo(self.arquivo)
        if self.sha256 is not None and not re.fullmatch(
            r"[a-fA-F0-9]{64}", self.sha256
        ):
            raise ErroManifesto(
                f"O sha256 de {self.nome!r} deve ter 64 caracteres hexadecimais."
            )
        return self


class Manifesto(Modelo):
    aluno: Aluno
    atividade: str
    python: str
    entrada: str
    dependencias: str
    dados: tuple[Base, ...]
    saidas: tuple[str, ...] = ()

    @field_validator("python")
    @classmethod
    def validar_python(cls, valor: str) -> str:
        if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", valor) or tuple(
            map(int, valor.split(".")[:2])
        ) < (3, 11):
            raise ErroManifesto(
                'Informe python como uma versão a partir de "3.11", entre aspas.'
            )
        return valor

    @model_validator(mode="after")
    def validar_projeto(self) -> "Manifesto":
        caminho_relativo(self.entrada)
        caminho_relativo(self.dependencias)
        if Path(self.entrada).suffix.lower() not in {".py", ".ipynb"}:
            raise ErroManifesto("A entrada deve terminar em .py ou .ipynb.")
        for saida in self.saidas:
            caminho_relativo(saida)
        nomes = [variavel_dados(base.nome) for base in self.dados]
        if len(set(nomes)) != len(nomes):
            raise ErroManifesto(
                "Os nomes das bases devem gerar variáveis de ambiente distintas."
            )
        return self


def localizar(inicio: Path | None = None) -> Path:
    raiz = (inicio or Path.cwd()).resolve()
    if raiz.is_file():
        raiz = raiz.parent
    for pasta in (raiz, *raiz.parents):
        manifesto = pasta / NOME_MANIFESTO
        if manifesto.is_file():
            return manifesto
    raise ErroManifesto(
        f"Não encontrei {NOME_MANIFESTO} a partir de {raiz}. Rode entrega init na raiz."
    )


def ler(caminho: Path | None = None) -> Manifesto:
    origem = caminho or localizar()
    if origem.is_dir():
        origem /= NOME_MANIFESTO
    try:
        return Manifesto.model_validate(
            yaml.safe_load(origem.read_text(encoding="utf-8-sig"))
        )
    except (OSError, UnicodeError, yaml.YAMLError) as erro:
        raise ErroManifesto(f"Não foi possível ler {origem}: {erro}") from erro
    except ValidationError as erro:
        problemas = []
        for item in erro.errors():
            campo = ".".join(map(str, item["loc"])) or "manifesto"
            motivo = {
                "missing": "campo obrigatório",
                "extra_forbidden": "campo desconhecido",
                "string_type": "informe um texto (entre aspas quando for número)",
                "tuple_type": "informe uma lista",
                "model_type": "informe um mapa de campos YAML",
            }.get(item["type"], "valor inválido")
            problemas.append(f"{campo}: {motivo}")
        raise ErroManifesto(
            f"Manifesto inválido em {origem}: " + "; ".join(problemas)
        ) from erro
    except ErroManifesto as erro:
        raise ErroManifesto(f"Manifesto inválido em {origem}: {erro}") from erro
