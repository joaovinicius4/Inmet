# Inmet — coleta e análise de dados climáticos e de reservatórios

Conjunto de scripts Python para baixar dados do **INMET** e do **SAR/ANA**, além de ajustar um modelo linear entre a cota e o volume útil de um reservatório.

## Funcionalidades

- Baixa os arquivos históricos disponibilizados pelo portal do INMET.
- Exporta o CSV de uma estação meteorológica a partir do portal Tempo/INMET.
- Obtém imagens mensais de produtos climáticos da API do INMET, como precipitação.
- Consulta medições de reservatórios no SAR/ANA, exporta a planilha e a converte para CSV.
- Ajusta uma regressão linear por mínimos quadrados para estimar o volume útil a partir da cota.

## Requisitos

- Python 3.10 ou superior
- Google Chrome instalado (para os scripts que usam Selenium)

Instale as dependências do projeto:

```bash
python -m pip install -r requirements.txt
python -m pip install requests beautifulsoup4 lxml
```

> O `lxml` é usado pelo pandas para ler a planilha HTML exportada pelo SAR/ANA. Nas versões recentes do Selenium, o driver do Chrome é gerenciado automaticamente; caso isso não ocorra no seu ambiente, instale um ChromeDriver compatível com a versão do navegador.

## Uso

Execute os comandos na raiz do projeto.

### Dashboard BI

Depois de gerar o CSV do SAR/ANA, inicie o painel interativo:

```bash
streamlit run app.py
```

O dashboard abre `dados_sar/dados_convertidos.csv` automaticamente. Também permite enviar outro CSV no menu lateral, filtrar por estado, reservatório e período, acompanhar a evolução de volume e cota, comparar reservatórios e baixar o recorte filtrado.

### 1. Baixar arquivos históricos do INMET

```bash
python dowload_inmet.py
```

O script percorre a página de dados históricos do INMET e salva os arquivos `.zip` em `dados_inmet/`.

### 2. Baixar CSV de uma estação do INMET

```bash
python navegador.py
```

Por padrão, o script baixa os dados da estação `A506` e salva o arquivo em `dados_inmet/A506.csv`. Para usar outra estação, altere o código passado a `baixar_csv_estacao` na função `main` de `navegador.py`.

### 3. Baixar mapa mensal de precipitação da API

```bash
python precipitacao_api.py
```

O exemplo atual solicita o produto `prec`, método `desvio`, para maio de 2026, e grava a imagem em `dados_inmet_clima_api/`. Altere os argumentos de `baixar_imagem` no final do arquivo para consultar outro produto, método, ano ou mês.

### 4. Exportar dados de um reservatório pelo SAR/ANA

```bash
python Sar_ana.py
```

Por padrão, a consulta usa o reservatório **Bico da Pedra (MG)**, em Minas Gerais, de 01/01/2024 até a data atual. Configure `ESTADO`, `RESERVATORIO` e `DATA_INICIAL` no início de `Sar_ana.py` conforme necessário.

O resultado é salvo em:

- `dados_sar/*.xls`: arquivo exportado pelo SAR/ANA;
- `dados_sar/dados_convertidos.csv`: dados convertidos para CSV, separados por `;`.

### 5. Ajustar o modelo cota–volume

Após gerar `dados_sar/dados_convertidos.csv`, execute:

```bash
python modelo_sar.py
```

Por padrão, o modelo usa as medições dos últimos 60 dias. Para definir outra janela ou estimar uma cota específica:

```bash
python modelo_sar.py --janela 90 --cota 572.35
```

Também é possível indicar outro CSV compatível:

```bash
python modelo_sar.py --arquivo caminho/para/dados.csv --janela 60
```

O CSV precisa conter as colunas `Estado`, `Nome`, `Data da Medição`, `Cota (m)` e `Volume Útil (hm³)`.

O script gera, na mesma pasta do CSV de entrada:

- `ajuste_cota_volume_<reservatorio>.csv`, com os valores observados e estimados;
- `grafico_cota_volume_<reservatorio>.png`, com os pontos observados e a reta ajustada.

## Observações

- Os portais e APIs de origem podem alterar estrutura, disponibilidade ou nomes de produtos, o que pode exigir ajustes nos scripts.
- Uma estimativa para uma cota fora do intervalo observado é uma extrapolação e deve ser interpretada com cautela.
