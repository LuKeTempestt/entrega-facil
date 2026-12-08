"""Análise do impacto de IA e redes sociais no sono, saúde mental e notas.

Entrega-modelo usando o contrato do pacote `entrega`:
- Carrega a base declarada em `entrega.yaml` via `dados.carregar("estudantes")`.
- Não usa caminhos absolutos.
- Salva gráficos e tabelas de resumo em `resultados/`.
"""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib

if not os.environ.get("MPLBACKEND"):
    matplotlib.use("Agg")  # garante execução sem interface gráfica (CLI, Docker, Colab)

import matplotlib.pyplot as plt
import pandas as pd

from entrega import dados

COLUNAS_OBRIGATORIAS = [
    "Daily_Social_Media_Hours",
    "Daily_AI_Tool_Usage_Hours",
    "Sleep_Hours",
    "Mental_Health_Score",
    "Social_Isolation_Score",
    "Burnout_Level",
    "Academic_Performance_Score",
    "Academic_Failure_Risk",
]

ORDEM_BURNOUT = ["Low", "Moderate", "High", "Severe"]
ROTULOS_BURNOUT = {
    "Low": "Baixo",
    "Moderate": "Moderado",
    "High": "Alto",
    "Severe": "Severo",
}


def validar_colunas(df: pd.DataFrame) -> None:
    faltando = [c for c in COLUNAS_OBRIGATORIAS if c not in df.columns]
    if faltando:
        raise ValueError(
            "A base carregada não possui todas as colunas esperadas: "
            + ", ".join(faltando)
        )


def calcular_correlacoes(df: pd.DataFrame) -> pd.DataFrame:
    alvos = {
        "Sleep_Hours": "Horas de sono",
        "Mental_Health_Score": "Saúde mental",
        "Academic_Performance_Score": "Nota acadêmica",
        "Social_Isolation_Score": "Isolamento social",
        "Academic_Failure_Risk": "Risco de reprovação",
    }
    matriz = df[
        ["Daily_Social_Media_Hours", "Daily_AI_Tool_Usage_Hours", *alvos.keys()]
    ].corr()
    tabela = pd.DataFrame(
        {
            "Indicador": [alvos[c] for c in alvos],
            "Redes sociais (r)": [
                matriz.loc["Daily_Social_Media_Hours", c] for c in alvos
            ],
            "Ferramentas de IA (r)": [
                matriz.loc["Daily_AI_Tool_Usage_Hours", c] for c in alvos
            ],
        }
    )
    return tabela


def resumir_por_burnout(df: pd.DataFrame) -> pd.DataFrame:
    presentes = [n for n in ORDEM_BURNOUT if n in set(df["Burnout_Level"].dropna())]
    resumo = (
        df.groupby("Burnout_Level", observed=False)
        .agg(
            estudantes=("Burnout_Level", "size"),
            redes_sociais_h=("Daily_Social_Media_Hours", "mean"),
            ferramentas_ia_h=("Daily_AI_Tool_Usage_Hours", "mean"),
            sono_h=("Sleep_Hours", "mean"),
            saude_mental=("Mental_Health_Score", "mean"),
            nota_academica=("Academic_Performance_Score", "mean"),
            risco_reprovacao_pct=("Academic_Failure_Risk", lambda s: s.mean() * 100),
        )
        .reindex(presentes)
    )
    return resumo


def salvar_grafico_correlacoes(correlacoes: pd.DataFrame, destino: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    y = range(len(correlacoes))
    altura = 0.36

    ax.barh(
        [i + altura / 2 for i in y],
        correlacoes["Redes sociais (r)"],
        height=altura,
        label="Redes sociais (h/dia)",
        color="#d95f02",
    )
    ax.barh(
        [i - altura / 2 for i in y],
        correlacoes["Ferramentas de IA (r)"],
        height=altura,
        label="Ferramentas de IA (h/dia)",
        color="#1b9e77",
    )

    ax.axvline(0, color="#444444", linewidth=0.9)
    ax.set_yticks(list(y))
    ax.set_yticklabels(correlacoes["Indicador"])
    ax.invert_yaxis()
    ax.set_xlim(-0.55, 0.55)
    ax.set_xlabel("Correlação de Pearson (r)")
    ax.set_title("Correlação do uso diário de redes sociais e IA com saúde e notas")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    ax.legend(loc="upper right")

    for i, row in correlacoes.iterrows():
        for valor, desloc in [
            (row["Redes sociais (r)"], altura / 2),
            (row["Ferramentas de IA (r)"], -altura / 2),
        ]:
            alinhamento = "left" if valor >= 0 else "right"
            offset = 0.015 if valor >= 0 else -0.015
            ax.text(
                valor + offset,
                i + desloc,
                f"{valor:+.2f}",
                va="center",
                ha=alinhamento,
                fontsize=8.5,
            )

    fig.tight_layout()
    fig.savefig(destino, dpi=150)
    plt.close(fig)


def salvar_grafico_burnout(resumo: pd.DataFrame, destino: Path) -> None:
    rotulos = [ROTULOS_BURNOUT.get(n, n) for n in resumo.index]
    cores = ["#2b8cbe", "#7bccc4", "#fdbb84", "#e34a33"][: len(rotulos)]

    fig, axes = plt.subplots(2, 2, figsize=(10.5, 7.2))
    paineis = [
        ("redes_sociais_h", "Redes sociais (h/dia)", "Horas/dia"),
        ("sono_h", "Sono diário (h/dia)", "Horas/dia"),
        ("saude_mental", "Saúde mental (0–100)", "Pontuação"),
        ("nota_academica", "Desempenho acadêmico (0–100)", "Nota média"),
    ]

    for ax, (col, titulo, ylabel) in zip(axes.flat, paineis):
        valores = resumo[col].tolist()
        barras = ax.bar(rotulos, valores, color=cores, edgecolor="#333333", linewidth=0.6)
        ax.set_title(titulo)
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", linestyle="--", alpha=0.35)
        ax.set_ylim(0, max(valores) * 1.18)
        for barra, v in zip(barras, valores):
            ax.text(
                barra.get_x() + barra.get_width() / 2,
                v + max(valores) * 0.025,
                f"{v:.2f}",
                ha="center",
                va="bottom",
                fontsize=9,
            )

    fig.suptitle(
        "Médias por nível de burnout: uso de redes sociais, sono, saúde mental e notas",
        fontsize=12,
        fontweight="bold",
    )
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(destino, dpi=150)
    plt.close(fig)


def salvar_grafico_faixas_uso(df: pd.DataFrame, destino: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6), sharey=True)

    configs = [
        (
            "Daily_Social_Media_Hours",
            [0, 2, 4, 6, 8, 24],
            ["0–2h", "2–4h", "4–6h", "6–8h", "8h+"],
            "Faixa diária de redes sociais",
        ),
        (
            "Daily_AI_Tool_Usage_Hours",
            [0, 1, 2, 3, 4, 24],
            ["0–1h", "1–2h", "2–3h", "3–4h", "4h+"],
            "Faixa diária de ferramentas de IA",
        ),
    ]

    for ax, (col, bins, labels, titulo) in zip(axes, configs):
        faixas = pd.cut(df[col], bins=bins, labels=labels, include_lowest=True)
        agrupado = df.groupby(faixas, observed=False)[
            ["Academic_Performance_Score", "Mental_Health_Score"]
        ].mean()

        ax.plot(
            agrupado.index.astype(str),
            agrupado["Academic_Performance_Score"],
            marker="o",
            linewidth=2.2,
            color="#2b8cbe",
            label="Nota acadêmica",
        )
        ax.plot(
            agrupado.index.astype(str),
            agrupado["Mental_Health_Score"],
            marker="s",
            linewidth=2.2,
            color="#d95f02",
            label="Saúde mental",
        )
        ax.set_title(titulo)
        ax.set_xlabel("Uso diário")
        ax.grid(True, linestyle="--", alpha=0.35)
        ax.legend(loc="lower left")

    axes[0].set_ylabel("Pontuação média (0–100)")
    fig.suptitle(
        "Notas acadêmicas e saúde mental conforme a faixa de uso diário",
        fontsize=12,
        fontweight="bold",
    )
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(destino, dpi=150)
    plt.close(fig)


def main() -> None:
    df = dados.carregar("estudantes")
    validar_colunas(df)

    pasta_saida = Path("resultados")
    pasta_saida.mkdir(parents=True, exist_ok=True)

    correlacoes = calcular_correlacoes(df)
    resumo_burnout = resumir_por_burnout(df)

    salvar_grafico_correlacoes(correlacoes, pasta_saida / "correlacoes_ia_redes_saude.png")
    salvar_grafico_burnout(resumo_burnout, pasta_saida / "burnout_sono_saude_notas.png")
    salvar_grafico_faixas_uso(df, pasta_saida / "redes_ia_vs_notas_sono.png")

    resumo_burnout.round(2).to_csv(pasta_saida / "resumo_burnout.csv", encoding="utf-8")
    correlacoes.round(3).to_csv(
        pasta_saida / "correlacoes.csv", index=False, encoding="utf-8"
    )

    n_linhas, n_colunas = df.shape
    n_nulos = int(df.isna().sum().sum())
    risco_pct = df["Academic_Failure_Risk"].mean() * 100

    linhas_resumo = [
        "=== Resumo da análise (estudantes) ===",
        f"Linhas: {n_linhas} | Colunas: {n_colunas} | Valores nulos: {n_nulos}",
        f"Média redes sociais: {df['Daily_Social_Media_Hours'].mean():.2f} h/dia",
        f"Média ferramentas de IA: {df['Daily_AI_Tool_Usage_Hours'].mean():.2f} h/dia",
        f"Média sono: {df['Sleep_Hours'].mean():.2f} h/dia",
        f"Média saúde mental: {df['Mental_Health_Score'].mean():.2f}/100",
        f"Média nota acadêmica: {df['Academic_Performance_Score'].mean():.2f}/100",
        f"Taxa de risco de reprovação: {risco_pct:.1f}%",
        "",
        "Correlações (Pearson):",
        correlacoes.round(3).to_string(index=False),
        "",
        "Médias por nível de burnout:",
        resumo_burnout.round(2).to_string(),
    ]
    texto_resumo = "\n".join(linhas_resumo) + "\n"
    (pasta_saida / "resumo.txt").write_text(texto_resumo, encoding="utf-8")
    print(texto_resumo)
    print(f"Arquivos salvos em: {pasta_saida}/")


if __name__ == "__main__":
    main()
