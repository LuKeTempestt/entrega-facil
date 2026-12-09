# Histórico de versões (CHANGELOG)

Mudanças relevantes de cada versão do **Entrega Fácil**, em linguagem direta para professores e alunos.

## 0.1.2 (2026-12-09)

- **Entrega pelo Microsoft Teams, aluno por aluno:** o aluno roda `entrega empacotar` e anexa o `.zip` na tarefa; o professor baixa o `.zip` daquele aluno e roda 1 comando (ou arrasta o arquivo sobre o `avaliar.cmd`, ou sobe no Colab). Guias e lançadores reescritos para esse fluxo; o guia do professor ficou cerca de 23% mais curto.
- **Lançadores mais amigáveis:** `avaliar.cmd` e `avaliar.sh` aceitam arrastar o `.zip`, não fecham a janela antes de você ler o resultado e abrem o `relatorio.html` ao final.
- **`!pip install` do notebook fica dentro da entrega:** instalações feitas pelo código do aluno vão para o ambiente daquela entrega, nunca para o Python do professor.
- **Mais links de base aceitos:** Google Sheets (link de edição vira CSV), Hugging Face (link `/blob/`), competições do Kaggle (com conta) e orientações para Zenodo.
- **Redes de universidade com proxy ou antivírus que inspeciona HTTPS:** os downloads usam os certificados do sistema operacional e, se falharem, a mensagem diz que o problema é de certificado/proxy.
- **Uma entrega com problema não derruba as outras:** qualquer erro ao obter a entrega (por exemplo, pasta privada do Drive) vira `entrega_inacessivel` no relatório e a avaliação continua.
- **Downloads grandes e lentos:** limite de 2 GiB por arquivo, 60 s sem receber dados e 1 h no total (ajustáveis por `ENTREGA_DOWNLOAD_MAX_BYTES`, `ENTREGA_DOWNLOAD_IDLE_TIMEOUT` e `ENTREGA_DOWNLOAD_TIMEOUT`). Os limites do `.zip` também são ajustáveis (`ENTREGA_ZIP_MAX_BYTES`, `ENTREGA_ZIP_MAX_ARQUIVOS`) e a mensagem explica o que costuma inflar o arquivo.
- **Execução mais robusta:** logs gravados aos poucos (até 200 KB por saída) e, ao estourar o tempo, todos os processos da entrega são encerrados.
- **`entrega check` mais útil para o aluno:** avisa sobre `!pip`, `%pip`, `conda`, `google.colab` e caminhos absolutos (sugerindo `dados.carregar`).
- **`.zip` do aluno mais limpo:** `entrega empacotar` não inclui o notebook executado (`*.executado.ipynb`).
- **Aviso de segurança:** sem `--docker`, o avaliador lembra que o código dos alunos roda com as permissões da sua conta.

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
