import argparse
import re
import unicodedata
from pathlib import Path

import matplotlib
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ARQUIVO_PADRAO = Path("dados_sar/dados_convertidos.csv")
DATA_INICIAL_MODELO = pd.Timestamp("2024-01-01")
COLUNA_DATA = "Data da Medição"
COLUNA_COTA = "Cota (m)"
COLUNA_VOLUME = "Volume Útil (hm³)"


def criar_argumentos():
    parser = argparse.ArgumentParser(
        description=(
            "Ajusta, por mínimos quadrados ordinários, o volume útil "
            "do reservatório em função da cota observada."
        )
    )
    parser.add_argument(
        "--arquivo", type=Path, default=ARQUIVO_PADRAO,
        help=f"CSV produzido pelo SAR/ANA (padrão: {ARQUIVO_PADRAO})",
    )
    parser.add_argument(
        "--cota", type=float,
        help="Cota opcional, em metros, para estimar o volume útil.",
    )
    return parser.parse_args()


def carregar_dados(caminho):
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

    df = pd.read_csv(
        caminho, sep=";", decimal=",", encoding="utf-8-sig"
    )
    colunas_necessarias = {
        "Estado", "Nome", COLUNA_DATA, COLUNA_COTA, COLUNA_VOLUME
    }
    ausentes = colunas_necessarias.difference(df.columns)
    if ausentes:
        raise ValueError(
            "Colunas ausentes no CSV: " + ", ".join(sorted(ausentes))
        )
    
    df[COLUNA_DATA] = pd.to_datetime( df[COLUNA_DATA], dayfirst=True, errors="coerce")
    for coluna in (COLUNA_COTA, COLUNA_VOLUME):
        df[coluna] = pd.to_numeric(df[coluna], errors="coerce")
    df = (
        df.dropna(subset=[COLUNA_DATA, COLUNA_COTA, COLUNA_VOLUME])
        .sort_values(COLUNA_DATA)
        .drop_duplicates(subset=[COLUNA_DATA], keep="last")
        .reset_index(drop=True)
    )
    if df.empty:
        raise ValueError("O CSV não contém medições válidas.")
    return df


def selecionar_historico(df):
    historico = df.loc[df[COLUNA_DATA] >= DATA_INICIAL_MODELO].copy()

    if len(historico) < 10:
        raise ValueError("Há menos de 10 medições válidas desde 01/01/2024.")
    if historico[COLUNA_COTA].nunique() < 2:
        raise ValueError("É necessário haver pelo menos duas cotas distintas.")
    return historico


def ajustar_modelo(df):
    modelo = LinearRegression()
    modelo.fit(df[[COLUNA_COTA]], df[COLUNA_VOLUME])

    resultado = df[
        [COLUNA_DATA, "Estado", "Nome", COLUNA_COTA, COLUNA_VOLUME]
    ].copy()
    resultado["Volume estimado OLS (hm³)"] = modelo.predict(df[[COLUNA_COTA]])
    resultado[COLUNA_DATA] = resultado[COLUNA_DATA].dt.strftime("%d/%m/%Y")
    return modelo, resultado

def nome_seguro(texto):
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = texto.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", texto.lower()).strip("_")

def salvar_grafico(df, modelo, r2, mae, reservatorio, estado, caminho):
    ordenado = df.sort_values(COLUNA_COTA)
    ajuste = modelo.predict(ordenado[[COLUNA_COTA]])
    figura, eixo = plt.subplots(figsize=(10, 6))
    eixo.scatter(
        df[COLUNA_COTA], df[COLUNA_VOLUME], color="#1565c0",
        s=2, label="Volume observado", zorder=3,
    )
    eixo.plot(
        ordenado[COLUNA_COTA], ajuste, color="#ef6c00",
        linewidth=2, label="Reta de mínimos quadrados",
    )
    eixo.set_title(f"Relação cota–volume — {reservatorio} ({estado})")
    eixo.set_xlabel("Cota (m)")
    eixo.set_ylabel("Volume útil (hm³)")
    eixo.grid(alpha=0.25)
    eixo.legend()
    eixo.text(
        0.02,
        0.04,
        f"R² = {r2:.6f} | MAE = {mae:.4f} hm³",
        transform=eixo.transAxes,
        fontsize=10,
        bbox={"facecolor": "white", "alpha": 0.85, "edgecolor": "none"},
    )
    figura.tight_layout()
    figura.savefig(caminho, dpi=160, bbox_inches="tight")
    plt.close(figura)

def executar(caminho, cota=None):
    df = carregar_dados(caminho)
    historico = selecionar_historico(df)
    modelo, resultado = ajustar_modelo(historico)
    volumes_estimados = modelo.predict(historico[[COLUNA_COTA]])
    r2 = modelo.score(historico[[COLUNA_COTA]], historico[COLUNA_VOLUME])
    mae = mean_absolute_error(historico[COLUNA_VOLUME], volumes_estimados)

    estado = str(historico["Estado"].iloc[-1]).strip()
    reservatorio = str(historico["Nome"].iloc[-1]).strip()
    identificador = nome_seguro(reservatorio)
    saida = caminho.parent / f"ajuste_cota_volume_{identificador}.csv"
    grafico = caminho.parent / f"grafico_cota_volume_{identificador}.png"
    resultado.to_csv(
        saida, index=False, sep=";", decimal=",",
        encoding="utf-8-sig", float_format="%.4f",
    )
    salvar_grafico(historico, modelo, r2, mae, reservatorio, estado, grafico)

    coeficiente = float(modelo.coef_[0])
    intercepto = float(modelo.intercept_)
    cota_media = float(historico[COLUNA_COTA].mean())
    volume_medio = float(historico[COLUNA_VOLUME].mean())
    cota_minima = float(historico[COLUNA_COTA].min())
    cota_maxima = float(historico[COLUNA_COTA].max())

    print(f"\nReservatório: {reservatorio} - {estado}")
    print(
        "Histórico utilizado: "
        f"{historico[COLUNA_DATA].min():%d/%m/%Y} a "
        f"{historico[COLUNA_DATA].max():%d/%m/%Y} "
        f"({len(historico)} medições)"
    )
    print(
        "Intervalo de cotas observado: "
        f"{cota_minima:.3f} m a {cota_maxima:.3f} m"
    )
    print("\nEquação de mínimos quadrados:")
    print(
        "Volume útil estimado (hm³) = "
        f"{intercepto:.6f} + {coeficiente:.6f} × Cota (m)"
    )
    print("Forma centrada, mais fácil de interpretar:")
    print(
        "Volume útil estimado (hm³) = "
        f"{volume_medio:.6f} + {coeficiente:.6f} "
        f"× (Cota - {cota_media:.6f})"
    )
    print(f"\nCoeficiente de determinação (R²): {r2:.6f}")
    print(f"Erro absoluto médio (MAE): {mae:.4f} hm³")

    if cota is not None:
        entrada = pd.DataFrame({COLUNA_COTA: [cota]})
        estimativa = float(modelo.predict(entrada)[0])
        print(f"\nPara a cota {cota:.3f} m: {estimativa:.3f} hm³")
        if not cota_minima <= cota <= cota_maxima:
            print(
                "AVISO: essa cota está fora do intervalo observado; "
                "o resultado é uma extrapolação."
            )

    print(f"\nAjuste salvo em: {saida}")
    print(f"Gráfico salvo em: {grafico}")


if __name__ == "__main__":
    args = criar_argumentos()
    executar(args.arquivo, args.cota)
