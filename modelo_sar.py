import argparse
import re
import unicodedata
from pathlib import Path

import matplotlib
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ARQUIVO_PADRAO = Path("dados_sar/dados_convertidos.csv")
JANELA_DIAS_PADRAO = 60
HORIZONTE_DIAS_PADRAO = 7
COLUNA_DATA = "Data da Medição"
COLUNA_ALVO = "Volume (%)"


def criar_argumentos():
    parser = argparse.ArgumentParser(
        description=(
            "Calcula a tendência recente e projeta o volume de um "
            "reservatório por mínimos quadrados ordinários."
        )
    )
    parser.add_argument(
        "--arquivo",
        type=Path,
        default=ARQUIVO_PADRAO,
        help=f"CSV produzido pelo SAR/ANA (padrão: {ARQUIVO_PADRAO})",
    )
    parser.add_argument(
        "--janela",
        type=int,
        default=JANELA_DIAS_PADRAO,
        help="Quantidade de dias recentes usada no ajuste (padrão: 60)",
    )
    parser.add_argument(
        "--horizonte",
        type=int,
        default=HORIZONTE_DIAS_PADRAO,
        help="Quantidade de dias projetada (padrão: 7)",
    )
    return parser.parse_args()


def validar_argumentos(janela, horizonte):
    if janela < 14:
        raise ValueError("A janela deve ter pelo menos 14 dias.")
    if horizonte < 1:
        raise ValueError("O horizonte deve ter pelo menos 1 dia.")


def carregar_dados(caminho):
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

    df = pd.read_csv(
        caminho,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
    )

    colunas_necessarias = {"Estado", "Nome", COLUNA_DATA, COLUNA_ALVO}
    ausentes = colunas_necessarias.difference(df.columns)
    if ausentes:
        raise ValueError(
            "Colunas ausentes no CSV: " + ", ".join(sorted(ausentes))
        )

    df[COLUNA_DATA] = pd.to_datetime(
        df[COLUNA_DATA],
        dayfirst=True,
        errors="coerce",
    )
    df[COLUNA_ALVO] = pd.to_numeric(df[COLUNA_ALVO], errors="coerce")
    df = (
        df.dropna(subset=[COLUNA_DATA, COLUNA_ALVO])
        .sort_values(COLUNA_DATA)
        .drop_duplicates(subset=[COLUNA_DATA], keep="last")
        .reset_index(drop=True)
    )

    if df.empty:
        raise ValueError("O CSV não contém medições válidas.")

    return df


def selecionar_janela(df, janela_dias):
    data_final = df[COLUNA_DATA].max()
    data_inicial = data_final - pd.DateOffset(days=int(janela_dias) - 1)
    janela = df.loc[df[COLUNA_DATA] >= data_inicial].copy()

    if len(janela) < 10:
        raise ValueError(
            "Há menos de 10 medições válidas na janela escolhida."
        )

    origem = janela[COLUNA_DATA].min()
    janela["dia"] = (janela[COLUNA_DATA] - origem).dt.days
    return janela


def avaliar_modelo(df):
    tamanho_teste = max(7, round(len(df) * 0.2))
    tamanho_teste = min(tamanho_teste, len(df) - 2)
    treino = df.iloc[:-tamanho_teste]
    teste = df.iloc[-tamanho_teste:]

    modelo = LinearRegression()
    modelo.fit(treino[["dia"]], treino[COLUNA_ALVO])
    previsao = modelo.predict(teste[["dia"]]).clip(0, 100)

    baseline = [treino[COLUNA_ALVO].iloc[-1]] * len(teste)
    mae_ols = mean_absolute_error(teste[COLUNA_ALVO], previsao)
    mae_baseline = mean_absolute_error(teste[COLUNA_ALVO], baseline)
    r2 = r2_score(teste[COLUNA_ALVO], previsao)

    return {
        "mae_ols": mae_ols,
        "mae_baseline": mae_baseline,
        "r2": r2,
        "ols_superou_baseline": mae_ols < mae_baseline,
        "inicio_teste": teste[COLUNA_DATA].min(),
        "fim_teste": teste[COLUNA_DATA].max(),
    }


def projetar(df, horizonte):
    modelo = LinearRegression()
    modelo.fit(df[["dia"]], df[COLUNA_ALVO])

    ultimo_dia = int(df["dia"].iloc[-1])
    datas_futuras = pd.date_range(
        start=df[COLUNA_DATA].max() + pd.DateOffset(days=1),
        periods=horizonte,
        freq="D",
    )
    dias_futuros = pd.DataFrame(
        {"dia": range(ultimo_dia + 1, ultimo_dia + horizonte + 1)}
    )
    previsao = modelo.predict(dias_futuros).clip(0, 100)

    resultado = pd.DataFrame(
        {
            "Data": datas_futuras.strftime("%d/%m/%Y"),
            "Volume previsto OLS (%)": previsao.round(2),
            "Baseline - último volume (%)": round(
                df[COLUNA_ALVO].iloc[-1], 2
            ),
        }
    )
    return modelo, resultado


def nome_seguro(texto):
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = texto.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", texto.lower()).strip("_")


def salvar_grafico(
    df,
    modelo,
    previsao,
    metricas,
    reservatorio,
    estado,
    caminho,
):
    datas_futuras = pd.to_datetime(
        previsao["Data"],
        dayfirst=True,
    )
    ajuste = modelo.predict(df[["dia"]]).clip(0, 100)

    figura, eixo = plt.subplots(figsize=(11, 6))
    eixo.scatter(
        df[COLUNA_DATA],
        df[COLUNA_ALVO],
        color="#1565c0",
        s=24,
        label="Volume observado",
        zorder=3,
    )
    eixo.plot(
        df[COLUNA_DATA],
        ajuste,
        color="#ef6c00",
        linewidth=2,
        label="Tendência OLS",
    )
    eixo.plot(
        datas_futuras,
        previsao["Volume previsto OLS (%)"],
        color="#c62828",
        marker="o",
        linestyle="--",
        linewidth=2,
        label="Projeção OLS",
    )
    eixo.plot(
        [df[COLUNA_DATA].max(), datas_futuras.max()],
        [
            df[COLUNA_ALVO].iloc[-1],
            previsao["Baseline - último volume (%)"].iloc[-1],
        ],
        color="#616161",
        linestyle=":",
        linewidth=2,
        label="Baseline (último valor)",
    )
    eixo.axvline(
        df[COLUNA_DATA].max(),
        color="#757575",
        linestyle="--",
        linewidth=1,
    )

    eixo.set_title(f"Tendência do volume — {reservatorio} ({estado})")
    eixo.set_xlabel("Data")
    eixo.set_ylabel("Volume (%)")
    eixo.grid(alpha=0.25)
    eixo.legend()
    eixo.text(
        0.01,
        0.02,
        (
            f"MAE OLS: {metricas['mae_ols']:.3f} | "
            f"MAE baseline: {metricas['mae_baseline']:.3f} | "
            f"R²: {metricas['r2']:.3f}"
        ),
        transform=eixo.transAxes,
        fontsize=9,
        bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": "none"},
    )
    figura.autofmt_xdate()
    figura.tight_layout()
    figura.savefig(caminho, dpi=160, bbox_inches="tight")
    plt.close(figura)


def executar(caminho, janela_dias, horizonte):
    validar_argumentos(janela_dias, horizonte)
    df = carregar_dados(caminho)
    janela = selecionar_janela(df, janela_dias)
    metricas = avaliar_modelo(janela)
    modelo, previsao = projetar(janela, horizonte)

    estado = str(df["Estado"].iloc[-1]).strip()
    reservatorio = str(df["Nome"].iloc[-1]).strip()
    saida = caminho.parent / f"previsao_{nome_seguro(reservatorio)}.csv"
    grafico = caminho.parent / f"grafico_{nome_seguro(reservatorio)}.png"
    previsao.insert(0, "Reservatório", reservatorio)
    previsao.insert(1, "Estado", estado)
    previsao.to_csv(
        saida,
        index=False,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
    )
    salvar_grafico(
        janela,
        modelo,
        previsao,
        metricas,
        reservatorio,
        estado,
        grafico,
    )

    situacao = (
        "OLS superou o baseline nesta validação."
        if metricas["ols_superou_baseline"]
        else "OLS não superou o baseline; trate a projeção apenas como tendência."
    )

    print(f"\nReservatório: {reservatorio} - {estado}")
    print(
        "Janela utilizada: "
        f"{janela[COLUNA_DATA].min():%d/%m/%Y} a "
        f"{janela[COLUNA_DATA].max():%d/%m/%Y} "
        f"({len(janela)} medições)"
    )
    print(f"Tendência: {modelo.coef_[0]:+.4f} ponto percentual/dia")
    print(
        "Validação: "
        f"{metricas['inicio_teste']:%d/%m/%Y} a "
        f"{metricas['fim_teste']:%d/%m/%Y}"
    )
    print(f"MAE do OLS: {metricas['mae_ols']:.3f}")
    print(f"MAE do baseline: {metricas['mae_baseline']:.3f}")
    print(f"R² do OLS: {metricas['r2']:.3f}")
    print(situacao)
    print(f"Projeção salva em: {saida}")
    print(f"Gráfico salvo em: {grafico}")
    print("\nPróximos valores:")
    print(previsao.to_string(index=False))


if __name__ == "__main__":
    args = criar_argumentos()
    executar(args.arquivo, args.janela, args.horizonte)
