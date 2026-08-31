from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


ARQUIVO_PADRAO = Path("dados_sar/dados_convertidos.csv")
COLUNA_DATA = "Data da Medição"
COLUNAS_NUMERICAS = [
    "Capacidade (hm³)",
    "Cota (m)",
    "Volume Útil (hm³)",
    "Volume (%)",
]


@st.cache_data
def carregar_dados(arquivo_bytes=None):
    fonte = ARQUIVO_PADRAO if arquivo_bytes is None else arquivo_bytes
    dados = pd.read_csv(fonte, sep=";", decimal=",", encoding="utf-8-sig")
    dados.columns = dados.columns.str.strip()
    if COLUNA_DATA not in dados.columns:
        raise ValueError(f"A coluna obrigatória '{COLUNA_DATA}' não foi encontrada.")

    dados[COLUNA_DATA] = pd.to_datetime(
        dados[COLUNA_DATA], dayfirst=True, errors="coerce"
    )
    for coluna in COLUNAS_NUMERICAS:
        if coluna in dados.columns:
            dados[coluna] = pd.to_numeric(dados[coluna], errors="coerce")

    return dados.dropna(subset=[COLUNA_DATA]).sort_values(COLUNA_DATA)


def formatar_numero(valor, sufixo=""):
    return "—" if pd.isna(valor) else f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + sufixo


st.set_page_config(page_title="BI de Reservatórios", page_icon="💧", layout="wide")
st.title("💧 BI de Reservatórios")
st.caption("Acompanhamento das medições exportadas do SAR/ANA")

with st.sidebar:
    st.header("Dados e filtros")
    upload = st.file_uploader("Enviar CSV exportado", type="csv")

try:
    if upload is None and not ARQUIVO_PADRAO.exists():
        st.info("Envie um CSV ou gere `dados_sar/dados_convertidos.csv` com `Sar_ana.py`.")
        st.stop()
    dados = carregar_dados(upload.getvalue() if upload else None)
except (UnicodeDecodeError, ValueError, pd.errors.ParserError) as erro:
    st.error(f"Não foi possível ler o CSV: {erro}")
    st.stop()

with st.sidebar:
    if "Estado" in dados:
        estados = st.multiselect("Estado", sorted(dados["Estado"].dropna().unique()))
        if estados:
            dados = dados[dados["Estado"].isin(estados)]
    if "Nome" in dados:
        nomes = st.multiselect("Reservatório", sorted(dados["Nome"].dropna().unique()))
        if nomes:
            dados = dados[dados["Nome"].isin(nomes)]
    inicio, fim = st.date_input(
        "Período", value=(dados[COLUNA_DATA].min().date(), dados[COLUNA_DATA].max().date())
    )
    dados = dados[dados[COLUNA_DATA].between(pd.Timestamp(inicio), pd.Timestamp(fim))]

if dados.empty:
    st.warning("Não há medições para os filtros selecionados.")
    st.stop()

ultima_data = dados[COLUNA_DATA].max()
ultimo = dados[dados[COLUNA_DATA] == ultima_data]
anterior = dados[dados[COLUNA_DATA] < ultima_data].tail(1)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Última medição", ultima_data.strftime("%d/%m/%Y"))
if "Volume (%)" in dados:
    volume_pct = ultimo["Volume (%)"].mean()
    variacao = volume_pct - anterior["Volume (%)"].mean() if not anterior.empty else None
    c2.metric("Volume útil", formatar_numero(volume_pct, "%"), None if variacao is None else f"{variacao:+.2f} p.p.")
if "Volume Útil (hm³)" in dados:
    c3.metric("Volume útil", formatar_numero(ultimo["Volume Útil (hm³)"].sum(), " hm³"))
if "Cota (m)" in dados:
    c4.metric("Cota média", formatar_numero(ultimo["Cota (m)"].mean(), " m"))

aba_evolucao, aba_comparacao, aba_dados = st.tabs(["Evolução", "Comparação", "Dados"])
with aba_evolucao:
    for coluna, titulo, eixo in [
        ("Volume (%)", "Volume útil ao longo do tempo", "Volume (%)"),
        ("Volume Útil (hm³)", "Volume útil (hm³)", "hm³"),
        ("Cota (m)", "Cota do reservatório", "metros"),
    ]:
        if coluna in dados:
            figura = px.line(dados, x=COLUNA_DATA, y=coluna, color="Nome" if "Nome" in dados else None,
                             markers=True, title=titulo, labels={COLUNA_DATA: "Data", coluna: eixo})
            figura.update_layout(legend_title_text="Reservatório", hovermode="x unified")
            st.plotly_chart(figura, use_container_width=True)

with aba_comparacao:
    if "Nome" in ultimo and "Volume (%)" in ultimo:
        figura = px.bar(ultimo.sort_values("Volume (%)"), x="Nome", y="Volume (%)", color="Volume (%)",
                         color_continuous_scale="Blues", title="Volume útil na última medição")
        figura.update_layout(coloraxis_showscale=False, xaxis_title="Reservatório")
        st.plotly_chart(figura, use_container_width=True)
    else:
        st.info("A comparação precisa das colunas Nome e Volume (%).")

with aba_dados:
    exibicao = dados.copy()
    exibicao[COLUNA_DATA] = exibicao[COLUNA_DATA].dt.strftime("%d/%m/%Y")
    st.dataframe(exibicao.sort_values(COLUNA_DATA, ascending=False), use_container_width=True, hide_index=True)
    st.download_button("Baixar dados filtrados", exibicao.to_csv(index=False, sep=";", decimal=",", encoding="utf-8-sig").encode("utf-8-sig"), "dados_filtrados.csv", "text/csv")
