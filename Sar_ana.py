from datetime import datetime
import glob
import os
import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

download_dir = os.path.join(os.getcwd(), "dados_sar")
os.makedirs(download_dir, exist_ok=True)
options = webdriver.ChromeOptions()
prefs = {
    "download.default_directory": download_dir,
    "download.prompt_for_download": False,
    "download.directory_upgrade": True,
    "safebrowsing.enabled": True,
}

options.add_experimental_option("prefs", prefs)
driver = webdriver.Chrome(options=options)

try:
    driver.get("https://www.ana.gov.br/sar0/Medicao")
    select_element = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located(
            (By.ID, "dropDownListEstados")
        )
    )
    select_estado = Select(select_element)
    select_estado.select_by_visible_text("Pernambuco")
    select_elem = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located(
            (By.ID, "dropDownListReservatorios")
        )
    )
    select_reservatorio = Select(select_elem)
    select_reservatorio.select_by_visible_text(
        "ABÓBORAS (PE)"
    )
    data_inicial_elem = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(
            (By.ID, "dataInicial")
        )
    )
    data_inicial_elem.clear()
    data_inicial_elem.send_keys("01/01/2024")
    data_hoje = datetime.now().strftime("%d/%m/%Y")
    data_final_elem = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(
            (By.ID, "dataFinal")
        )
    )
    data_final_elem.clear()
    data_final_elem.send_keys(data_hoje)

    botao_buscar = WebDriverWait(driver, 10).until(
        EC.presence_of_element_located(
            (By.XPATH, "//button[@value='Buscar']")
        )
    )
    driver.execute_script(
        "arguments[0].click();",
        botao_buscar
    )
    time.sleep(3)

    botao_exportar = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//button[contains(., 'Exportar')]"
            )
        )
    )
    botao_exportar.click()

    opcao_excel = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(
            (
                By.XPATH,
                "//a[contains(@href, 'ExportarExcel')]"
            )
        )
    )
    opcao_excel.click()

    print("\n[INFO] Aguardando download...")
    arquivo_mais_recente = None
    for _ in range(30):
        arquivos = glob.glob(
            os.path.join(download_dir, "*.xls")
        )
        arquivos_baixando = glob.glob(
            os.path.join(download_dir, "*.crdownload")
        )
        if arquivos and not arquivos_baixando:

            arquivo_mais_recente = max(
                arquivos,
                key=os.path.getctime
            )
            break
        time.sleep(1)

    if not arquivo_mais_recente:
        print(
            "\n[AVISO] Nenhum arquivo .xls encontrado."
        )
    else:
        print(
            f"\n[SUCESSO] Arquivo baixado:\n"
            f"{arquivo_mais_recente}"
        )
        try:
            tabelas = pd.read_html(
                arquivo_mais_recente,
                decimal=",",
                thousands=None
            )
            print(
                f"\n[INFO] Tabelas encontradas: "
                f"{len(tabelas)}"
            )

            if not tabelas:

                raise Exception(
                    "Nenhuma tabela encontrada."
                )

            df = tabelas[0]

            print(
                "\n[SUCESSO] Tabela lida!"
            )

            colunas_texto = [
                "Estado",
                "Nome",
                "Data da Medição"
            ]

            for coluna in colunas_texto:
                if coluna in df.columns:
                    df[coluna] = (
                        df[coluna]
                        .astype(str)
                        .str.strip()
                    )

            colunas_numericas = [
                "Capacidade (hm³)",
                "Cota (m)",
                "Volume Útil (hm³)",
                "Volume (%)"
            ]
            for coluna in colunas_numericas:
                if coluna in df.columns:
                    df[coluna] = pd.to_numeric(
                        df[coluna],
                        errors="coerce"
                    )

            if "Data da Medição" in df.columns:
                df["Data da Medição"] = pd.to_datetime(
                    df["Data da Medição"],
                    dayfirst=True,
                    errors="coerce"
                ).dt.strftime("%d/%m/%Y")

            caminho_csv = os.path.join(
                download_dir,
                "dados_convertidos.csv"
            )

            df.to_csv(
                caminho_csv,
                index=False,
                encoding="utf-8-sig",
                sep=";",
                decimal=","
            )

            print(
                "[SUCESSO] CSV criado!"
            )
            print(
                f"[ARQUIVO] {caminho_csv}"
            )
            print(
                f"[LINHAS] {len(df)}"
            )
            print(
                f"[COLUNAS] {len(df.columns)}"
            )
            print(
                "\nPrimeiras linhas:"
            )
            print(df.head())

        except Exception as e:
            print(
                "\n[ERRO AO CONVERTER]:"
            )
            print(
                f"{type(e).__name__}: {e}"
            )

finally:
    time.sleep(2)
    driver.quit()
    print("\n[INFO] Navegador fechado.")