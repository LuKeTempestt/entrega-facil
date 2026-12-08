"""Erros apresentados ao usuário e ao avaliador."""


class ErroEntrega(Exception):
    """Erro esperado na preparação ou execução de uma entrega."""


class ErroManifesto(ErroEntrega):
    """Manifesto ausente ou inválido."""


class ErroFonte(ErroEntrega):
    """Uma fonte não pôde fornecer um arquivo utilizável."""


class BaseInacessivel(ErroFonte):
    """Nenhuma fonte configurada para a base funcionou."""


class ErroDependencia(ErroEntrega):
    """O ambiente ou uma dependência não pôde ser instalado."""


class ErroFormato(ErroEntrega):
    """Formato ausente, inválido ou não suportado."""
