from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import base64
import os
import time


def criar_driver():
    opcoes = Options()
    opcoes.add_argument("--no-sandbox")
    opcoes.add_argument("--disable-dev-shm-usage")
    opcoes.add_argument("--window-size=1920,1080")
    driver = webdriver.Chrome(options=opcoes)
    return driver


def baixar_csv_estacao(driver, codigo_estacao, pasta_destino="dados_inmet"):
    os.makedirs(pasta_destino, exist_ok=True)

    url = f"https://tempo.inmet.gov.br/TabelaEstacoes/{codigo_estacao}"
    driver.get(url)

    wait = WebDriverWait(driver, 20)

    # Espera o botão "Baixar CSV" aparecer (a tabela precisa carregar/processar primeiro)
    botao = wait.until(
        EC.presence_of_element_located((By.XPATH, "//a[contains(text(), 'Baixar CSV')]"))
    )

    # Pega o href do blob (algo como blob:https://tempo.inmet.gov.br/xxxx-xxxx)
    blob_url = botao.get_attribute("href")
    print("Blob encontrado:", blob_url)

    # Usa JavaScript, dentro do próprio navegador, pra ler o blob e converter em base64
    conteudo_base64 = driver.execute_async_script("""
        var url = arguments[0];
        var callback = arguments[1];

        fetch(url)
            .then(response => response.blob())
            .then(blob => {
                var reader = new FileReader();
                reader.onloadend = function() {
                    // reader.result vem como "data:text/csv;base64,XXXXX"
                    callback(reader.result);
                };
                reader.readAsDataURL(blob);
            })
            .catch(err => callback("ERRO: " + err));
    """, blob_url)

    if conteudo_base64.startswith("ERRO"):
        raise Exception(f"Falha ao ler o blob: {conteudo_base64}")

    # Remove o prefixo "data:text/csv;base64," antes de decodificar
    cabecalho, dados_b64 = conteudo_base64.split(",", 1)
    dados_binarios = base64.b64decode(dados_b64)

    caminho_arquivo = os.path.join(pasta_destino, f"{codigo_estacao}.csv")
    with open(caminho_arquivo, "wb") as f:
        f.write(dados_binarios)

    print(f"CSV salvo em: {caminho_arquivo}")
    return caminho_arquivo


def main():
    driver = criar_driver()
    try:
        baixar_csv_estacao(driver, "A506")
    finally:
        driver.quit()


if __name__ == "__main__":
    main()