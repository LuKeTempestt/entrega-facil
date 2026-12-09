# Histórico de versões (CHANGELOG)

Mudanças relevantes de cada versão do **Entrega Fácil**, em linguagem direta para professores e alunos.

## 0.1.1 (2026-12-08)

- **Relatório legível no tema escuro do Google Colab:** o relatório HTML agora usa cores e fundo próprios, mantendo o texto legível mesmo quando aberto em páginas com tema escuro.
- **Frases no singular e no plural:** os resumos de entregas, testes e linhas de log agora concordam corretamente (por exemplo, *"A entrega rodou até o fim."* e *"1 linha"*).
- **Nome das entregas do GitHub com a subpasta:** links de subpasta ou arquivo no GitHub agora aparecem como `dono/repo/caminho` no relatório, facilitando diferenciar entregas hospedadas no mesmo repositório.
- **Acentos certos ao salvar a saída em arquivo:** todos os comandos da CLI gravam em UTF-8 mesmo quando você redireciona a saída para um arquivo no Windows.
- **Mesma imagem Docker em qualquer cópia:** o cálculo da tag `entrega-avaliador:<versão>-<hash>` ignora diferenças de quebra de linha (Windows/Linux) nos arquivos de texto, gerando a mesma imagem em qualquer computador.
- **`uv` encontrado mesmo fora do `PATH`:** o avaliador e o build da imagem Docker agora localizam o `uv` pela variável `UV`, pelo `PATH`, ao lado do Python ou na pasta de usuário, mostrando uma mensagem clara em português se ele não estiver instalado.
- **Testes automáticos no GitHub em Node 24:** as GitHub Actions do CI (`checkout`, `setup-python` e `setup-uv`) foram atualizadas para versões em Node 24.

## 0.1.0 (2026-12-08)

- Primeira versão pública do **Entrega Fácil**:
  - Manifesto `entrega.yaml` e API `dados.carregar()` / `dados.caminho()` com cache compartilhado e fallback de fontes (Kaggle, Google Drive, GitHub, URL direta e arquivo local).
  - Substituição de base sem editar o código do aluno (`--dados` e `ENTREGA_DADOS_<NOME>`).
  - CLI do aluno (`entrega init`, `entrega check`, `entrega run`, `entrega empacotar`) e avaliação em lote do professor (`entrega avaliar`) com relatório HTML anonimizado e `relatorio.csv` pronto para Excel em português.
  - Modo `--docker` com isolamento em 3 fases (`baixar`, `preparar`, `rodar`) e imagens por versão.
  - Execução em 1 comando sem Git (via `.zip` da tag), lançadores `professor/avaliar.cmd` e `professor/avaliar.sh`, notebook pronto no Google Colab (`modelos/colab/abrir_entrega.ipynb`), `.devcontainer/` e projeto-exemplo em `exemplos/ai-social-media/`.
