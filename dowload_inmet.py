import requests
from bs4 import BeautifulSoup
import os

pagina = "https://portal.inmet.gov.br/dadoshistoricos"

resposta = requests.get(pagina)
soup = BeautifulSoup(resposta.text, "html.parser")

os.makedirs("dados_inmet", exist_ok=True)

for a in soup.find_all("a", href=True):
    href = a["href"]

    if "/uploads/dadoshistoricos/" in href and href.endswith(".zip"):

        nome = href.split("/")[-1]

        print(f"Baixando {nome}...")

        arquivo = requests.get(href)

        with open(f"dados_inmet/{nome}", "wb") as f:
            f.write(arquivo.content)

print("Concluído!")