#teste
import pyautogui
import time
import os
import logging
import keyboard
from plyer import notification
from datetime import datetime
from botcity.core import DesktopBot
from selenium import webdriver
from selenium.common import TimeoutException
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
import sys
from selenium.webdriver.common.action_chains import ActionChains
import pandas as pd
import tkinter as tk
from tkinter import filedialog
from multiprocessing import Process
from selenium.webdriver.common.keys import Keys
import unicodedata
from openpyxl import load_workbook

TIPO_FATURA = "NF Serviço Eletrônica – Modelo Municipal (sem XML)"

base_dir = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
log_dir = os.path.join(base_dir, "log")
os.makedirs(log_dir, exist_ok=True)
log_filename = os.path.join(log_dir, datetime.now().strftime("%Y_%m_%d_%H_%M_%S.log"))
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(log_filename, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# Login do Ariba por CNPJ da filial Mirassol. As senhas ficam no .env (ARIBA_SENHA_<6 últimos dígitos do CNPJ>).
LOGINS_ARIBA = {
    '14.937.348/0004-67': 'petrobras000467@expressomirassol.com.br',
    '14.937.348/0008-90': 'petrobras000890@expressomirassol.com.br',
    '14.937.348/0011-96': 'petrobras001196@expressomirassol.com.br',
    '14.937.348/0001-14': 'petrobras000114Hom@expressomirassol.com.br',
    '14.937.348/0007-00': 'petrobras000700@expressomirassol.com.br',
}


def carregar_env():
    """Lê o .env (chave=valor) do diretório do executável/script, da pasta atual ou da raiz do projeto."""
    candidatos = [os.path.join(base_dir, ".env"), os.path.join(os.getcwd(), ".env"),
                  os.path.join(base_dir, "..", "..", ".env")]
    for caminho in candidatos:
        if os.path.isfile(caminho):
            with open(caminho, encoding="utf-8") as arquivo:
                for linha in arquivo:
                    linha = linha.strip()
                    if linha and not linha.startswith("#") and "=" in linha:
                        nome, valor = linha.split("=", 1)
                        os.environ.setdefault(nome.strip(), valor.strip())
            return caminho
    return None


def credenciais_ariba(cnpj):
    """Devolve (login, senha) do Ariba para o CNPJ da filial. Para com mensagem clara se faltar algo."""
    login = LOGINS_ARIBA.get(cnpj)
    nome_senha = "ARIBA_SENHA_" + "".join(ch for ch in cnpj if ch.isdigit())[-6:]
    senha = os.environ.get(nome_senha)
    if not login or not senha:
        mensagem = (f"Sem login/senha do Ariba para o CNPJ {cnpj}. "
                    f"Confira LOGINS_ARIBA no código e a variável {nome_senha} no .env.")
        logger.error(mensagem)
        pyautogui.alert(mensagem)
        raise SystemExit(mensagem)
    return login, senha

class ControleExecucao:
    """Controla pausa/retomada e encerramento da automação via hotkeys globais."""

    def __init__(self):
        self.pausado = False
        self.rodando = True
        self.driver = None

    def alternar_pausa(self):
        self.pausado = not self.pausado
        if self.pausado:
            print("Automação pausada")
            logger.info("Automação pausada (ctrl+shift+space)")
            self.notificar("Automação pausada")
        else:
            print("Automação retomada")
            logger.info("Automação retomada (ctrl+shift+space)")
            self.notificar("Automação retomada")

    def finalizar(self):
        print("Encerrando automação")
        logger.info("Encerramento solicitado (ctrl+shift+q)")
        self.notificar("Encerrando automação")
        if self.driver is not None:
            try:
                self.driver.quit()
            except Exception as e:
                logger.error(f"Erro ao encerrar o driver do Chrome: {e}")
        os.system("taskkill /f /im chromedriver.exe")
        self.rodando = False

    def checkpoint(self):
        while self.pausado and self.rodando:
            time.sleep(0.2)
        if not self.rodando:
            raise SystemExit("Automação encerrada pelo usuário")

    def iniciar_hotkeys(self):
        keyboard.add_hotkey('ctrl+shift+space', self.alternar_pausa)
        keyboard.add_hotkey('ctrl+shift+q', self.finalizar)

    def notificar(self, mensagem):
        try:
            notification.notify(
                title="Bot Subir NF",
                app_name="Bot Subir NF",
                message=mensagem,
                timeout=3,
            )
        except Exception as e:
            logger.error(f"Erro ao enviar notificação: {e}")


controle = ControleExecucao()


def normalizar(texto):
    """Compara textos ignorando acentos, maiúsculas, tipo de traço e espaços repetidos."""
    texto = unicodedata.normalize("NFKD", str(texto))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.replace("–", "-").replace("—", "-")
    return " ".join(texto.lower().split())


def escolher_opcao_dropdown(driver, dropdown, texto, exato=True):
    """Clica na opção do dropdown Ariba cujo texto bate com `texto` (ignorando acentos).

    Usa JavaScript para localizar a opção, pois alguns dropdowns (município) têm milhares de itens.
    """
    alvo = normalizar(texto)
    itens = dropdown.find_elements(By.CLASS_NAME, 'w-dropdown-item')
    textos = driver.execute_script("return arguments[0].map(e => e.textContent);", itens)
    for item, txt in zip(itens, textos):
        atual = normalizar(txt)
        if (atual == alvo) if exato else atual.startswith(alvo):
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", item)
            item.click()
            return True
    raise Exception(f"Opção '{texto}' não encontrada no dropdown")


def clicar_botao_texto(driver, texto):
    """Clica no botão visível cujo texto é exatamente `texto`."""
    for botao in driver.find_elements(By.CSS_SELECTOR, "button.w-btn"):
        if botao.is_displayed() and botao.text.strip() == texto:
            driver.execute_script("arguments[0].scrollIntoView(true);", botao)
            botao.click()
            return True
    raise Exception(f"Botão '{texto}' não encontrado")


# Aba onde o bot grava cada NF enviada com sucesso. Ao rodar de novo, as NFs dessa aba são puladas.
ABA_ENVIADAS = "Enviadas"
COLUNAS_ENVIADAS = ["Serie", "N° NF", "RM", "Contrato", "CNPJ MIRASSOL", "Valor do Frete - SAP", "Enviada em"]


def chave_nota(serie, nota):
    """Identifica a NF como SERIE-NUMERO (ex.: SRT-1107), tolerando '1107.0' vindo do Excel."""
    return f"{str(serie).strip().upper()}-{str(nota).strip().split('.')[0]}"


def ler_enviadas(caminho):
    """Lê a aba de NFs já enviadas. Se a aba ainda não existe, nenhuma foi enviada."""
    try:
        df = pd.read_excel(caminho, sheet_name=ABA_ENVIADAS, dtype=str)
    except ValueError:
        return set()
    return {chave_nota(s, n) for s, n in zip(df["Serie"], df["N° NF"])}


def registrar_enviada(caminho, valores):
    """Acrescenta uma linha na aba de enviadas, mantendo as outras abas do arquivo.

    A fatura já foi enviada ao Ariba quando isto roda: se não gravar, uma nova execução a enviaria de novo.
    Por isso insiste até conseguir (ex.: planilha aberta no Excel), avisando a cada tentativa.
    """
    while True:
        try:
            wb = load_workbook(caminho)
            if ABA_ENVIADAS in wb.sheetnames:
                ws = wb[ABA_ENVIADAS]
            else:
                ws = wb.create_sheet(ABA_ENVIADAS)
                ws.append(COLUNAS_ENVIADAS)
            ws.append(valores)
            wb.save(caminho)
            return
        except Exception as e:
            mensagem = (f"A fatura {valores[0]}-{valores[1]} FOI ENVIADA, mas não consegui gravá-la na aba "
                        f"'{ABA_ENVIADAS}' ({e}). Feche a planilha se estiver aberta e clique OK para tentar de novo.")
            logger.error(mensagem)
            pyautogui.alert(mensagem)


def automacao_selenium():
    root = tk.Tk()
    root.withdraw()

    # Abre o seletor de arquivos
    # PATH =
    caminho_arquivo = filedialog.askopenfilename(title="Caminho do arquivo excel: ")
    caminho_arquivo_nfs = filedialog.askdirectory(title="Caminho da pasta dos anexos: ")
    # caminho_arquivo = 'C:\\Visual_Rodopar\\Bot_Subir_Notas\\Planilha NF.xlsx'
    controle.iniciar_hotkeys()
    logger.info("Hotkeys ativas: ctrl+shift+space pausa/retoma o bot, ctrl+shift+q encerra o bot.")
    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--ignore-certificate-errors")
    chrome_options.add_argument("--allow-running-insecure-content")
    chrome_options.set_capability("acceptInsecureCerts", True)
    driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=chrome_options)
    controle.driver = driver
    driver.get('https://service-2.ariba.com/Supplier.aw/')

    Logando = True
    wait = WebDriverWait(driver, 10)
    #Rodando a pasta
    #Ler a lista de faturas a extrair
    logger.info(f".env carregado de: {carregar_env()}")
    listaFaturas = pd.read_excel(caminho_arquivo)
    enviadas = ler_enviadas(caminho_arquivo)
    logger.info(f"{len(enviadas)} NF(s) já constam na aba '{ABA_ENVIADAS}' e serão puladas")
    pausar_antes_de_enviar = os.environ.get("PAUSAR_ANTES_DE_ENVIAR") == "1"
    modo_teste = os.environ.get("MODO_TESTE") == "1"
    if modo_teste:
        logger.info("MODO TESTE ativo: o bot para na tela de revisão e não salva nem envia nada.")
    for Faturas in range(len(listaFaturas)):
        controle.checkpoint()
        contador = 0
        login=""
        senha=""
        def pegar_valor(coluna):
            try:
                return str(listaFaturas[coluna][Faturas])
            except Exception as e:
                pyautogui.alert(f"Erro ao acessar a coluna '{coluna}'. Verifique se ela existe na planilha.")
                raise e
        #Informar o código inicial da fatura
        classificacao_lc = pegar_valor('Classificação LC 116/2003')
        contrato = pegar_valor('Contrato').split('.')[0]
        rm = pegar_valor('RM')
        CNPJMir = pegar_valor('CNPJ MIRASSOL')
        CNPJPetro = '33.000.167/0001-01'
        valorRetencao = pegar_valor('Valor Retencao')
        municipio_raw = pegar_valor('Cidade Origem')
        ValorSAP = pegar_valor('Valor do Frete - SAP')
        Nota = pegar_valor('N° NF')
        Filial = pegar_valor('FILIAL')
        serie = pegar_valor('Serie')
        if chave_nota(serie, Nota) in enviadas:
            logger.info(f"Fatura {chave_nota(serie, Nota)} já está na aba '{ABA_ENVIADAS}': pulando")
            continue
        logger.info("agora vem o primeiro bot")
        if "/" in municipio_raw:
            cidade, uf = municipio_raw.split("/", 1)
            municipio = f"{cidade.strip()} ({uf.strip()})"
        else:
            municipio = municipio_raw
        NumeroNota = Nota
        logger.info(Nota)
        if Logando:
            # Fora do try/except abaixo: falta de senha no .env deve parar o bot, não entrar em loop
            login, senha = credenciais_ariba(CNPJMir)
        while Logando:
            try:

                wait.until(EC.visibility_of_element_located((By.ID, 'userid')))
                campoUsuario = driver.find_element(By.ID, 'userid')
                campoUsuario.send_keys(login)
                break
            except:
                logger.warning("Campo de usuário não encontrado")
                controle.checkpoint()


        while Logando:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_sy6frd')))
                btnAvancar = driver.find_element(By.ID, '_sy6frd')
                btnAvancar.click()
                break
            except:
                logger.warning("Botão entrar usuário não encontrado")
                controle.checkpoint()

        while Logando:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, 'Password')))
                campoSenha = driver.find_element(By.ID, 'Password')
                campoSenha.send_keys(senha)
                break
            except:

                logger.warning("Campo de senha não encontrado")
                controle.checkpoint()

        while Logando:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, 'submitButton')))
                btnEntrar = driver.find_element(By.ID, 'submitButton')
                btnEntrar.click()
                break
            except:
                logger.warning("Botão entrar senha não encontrado")
                controle.checkpoint()


        while True:
            try:
                driver.execute_script("""
    var overlay = document.getElementById('trustarc-banner-overlay');  // Replace with the actual ID of the banner
    if (overlay) {
    overlay.style.display = 'none';  // Hides the banner
    }
    """)
            except:
                logger.debug("aaa")
            try:
                time.sleep(5)
                wait.until(EC.element_to_be_clickable((By.ID, 'truste-consent-button')))
                btnCookies = driver.find_element(By.ID, 'truste-consent-button')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnCookies)
                btnCookies.click()
                time.sleep(5)
            except:
                logger.warning("Não achei os cookies")
                controle.checkpoint()

            try:
                btnFechar = wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, '.target-lt-popupv2-close'))
                )
                btnFechar.click()
            except TimeoutException:
                logger.warning("Não achei o pop-up")
                controle.checkpoint()

            try:
                wait.until(EC.element_to_be_clickable((By.ID, 'create-btn')))
                btnCriar = driver.find_element(By.ID, 'create-btn')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnCriar)
                btnCriar.click()
                Logando = False
                break
            except:
                logger.warning("Botão criar não encontrado")
                controle.checkpoint()
        while True:
            try:
                driver.execute_script("""
    var overlay = document.getElementById('trustarc-banner-overlay');  // Replace with the actual ID of the banner
    if (overlay) {
    overlay.style.display = 'none';  // Hides the banner
    }
    """)
            except:
                logger.debug("aaa")
            try:
                wait.until(EC.element_to_be_clickable((By.ID, 'an.non_po_invoice')))
                btnFaturaForadaPO = driver.find_element(By.ID, 'an.non_po_invoice')
                btnFaturaForadaPO.click()
                break
            except:
                logger.warning("Botão fatura fora da PO não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_lsd8ld')))
                btnAvancarFatura = driver.find_element(By.ID, '_lsd8ld')
                btnAvancarFatura.click()
                break
            except:
                logger.warning("Botão avançar fatura não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, '_sarwgb')))
                inputNotaFiscal = driver.find_element(By.ID, '_sarwgb')
                inputNotaFiscal.send_keys(NumeroNota)
                break
            except:
                logger.warning("Campo de nota fiscal não encontrado")
                controle.checkpoint()
        caminho_pdf = caminho_arquivo_nfs + '\\' + serie + '-' + Nota + '.pdf'
        # Data da fatura = dia em que a fatura está sendo lançada (o site não aceita data futura)
        data_fatura = datetime.now().strftime("%d/%m/%Y")
        logger.info(f"Data da fatura (hoje): {data_fatura}")
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, 'DF_m5iyuc')))
                inputData = driver.find_element(By.ID, 'DF_m5iyuc')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputData)
                inputData.clear()
                inputData.send_keys(data_fatura)
                inputData.send_keys(Keys.TAB)
                break
            except:
                logger.warning("Campo data da fatura não encontrado")
                controle.checkpoint()
        # Antigo "Modelo documento fiscal" (_rqrdvc / "56 - NF Serviço Eletrônica") virou "Tipo de Fatura"
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_g9ppv')))
                dropTipoFatura = driver.find_element(By.ID, '_g9ppv')
                driver.execute_script("arguments[0].scrollIntoView(true);", dropTipoFatura)
                dropTipoFatura.click()
                time.sleep(1)
                escolher_opcao_dropdown(driver, dropTipoFatura, TIPO_FATURA)
                break
            except Exception as e:
                logger.warning(f"Tipo de Fatura não encontrado: {e}")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_2h2c5c')))
                btnAdicionarAnexo= driver.find_element(By.ID, '_2h2c5c')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnAdicionarAnexo)
                btnAdicionarAnexo.click()
                break
            except:
                logger.warning("Botão adicionar anexo não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_jbqvrb')))
                btnAnexo = driver.find_element(By.ID, '_jbqvrb')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnAnexo)
                btnAnexo.click()
                break
            except:
                logger.warning("Botão anexo não encontrado")
                controle.checkpoint()
        if not os.path.isfile(caminho_pdf):
            # O PDF realmente não está na pasta escolhida
            mensagem = f"PDF da nota não encontrado na pasta: {caminho_pdf}"
            logger.error(mensagem)
            pyautogui.alert(mensagem)
            sys.exit()
        contando=0
        while True:
            try:
                contando+=1
                # Espera a tela de anexo carregar (antes eram 100 tentativas sem pausa, < 1 segundo)
                file_input = WebDriverWait(driver, 2).until(
                    EC.presence_of_element_located((By.NAME, "_lqy5hc")))
                driver.execute_script("arguments[0].scrollIntoView(true);", file_input)
                file_input.send_keys(caminho_pdf)
                logger.info(f"Anexo enviado: {caminho_pdf}")
                break
            except:
                logger.warning(f"Tela de anexo ainda não carregou (tentativa {contando}/15)")
                controle.checkpoint()
                if contando >= 15:
                    mensagem = (f"A tela de anexo do Ariba não carregou em ~30 s (nota {serie}-{Nota}). "
                                f"O PDF existe: {caminho_pdf}")
                    logger.error(mensagem)
                    pyautogui.alert(mensagem)
                    sys.exit()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_ucj$3')))
                btnAdicionarAnexo = driver.find_element(By.ID, '_ucj$3')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnAdicionarAnexo)
                btnAdicionarAnexo.click()
                break
            except:
                logger.warning("Botão adicionar anexo não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, '_8wvuvc')))
                btnLastroObrigracao = driver.find_element(By.ID, '_8wvuvc')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnLastroObrigracao)
                btnLastroObrigracao.click()
                time.sleep(3)
                dropRM = btnLastroObrigracao.find_elements(By.CLASS_NAME, 'w-dropdown-item')
                for item in dropRM:
                    if "Número do Contrato + Número do RM (Relatório de Medição)" in item.text:
                        item.click()
                        break
                break
            except:
                logger.warning("Botão Lastro Obrigacao não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, '_hal28')))
                btnIdentificacao = driver.find_element(By.ID, '_hal28')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnIdentificacao)
                btnIdentificacao.click()
                dropCNPJ = btnIdentificacao.find_elements(By.CLASS_NAME, 'w-dropdown-item')
                time.sleep(3)
                for item in dropCNPJ:
                    if "CNPJ" in item.text:
                        item.click()
                        break
                break
            except:
                logger.warning("Botão Identificação não encontrado")
                controle.checkpoint()
        while True:
            try:
                driver.implicitly_wait(10)
                wait.until(EC.visibility_of_element_located((By.ID, '_yush9d')))
                btnAtualizar = driver.find_element(By.ID, '_yush9d')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnAtualizar)
                btnAtualizar.click()
                break
            except:
                logger.warning("Botão atualizar não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, '_sm64zb')))
                inputContrato = driver.find_element(By.ID, '_sm64zb')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputContrato)
                inputContrato.send_keys(contrato)
                break
            except:
                logger.warning("Campo de contrato não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, '__rpqab')))
                inputRM = driver.find_element(By.ID, '__rpqab')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputRM)
                inputRM.send_keys(str(rm).split('.')[0])
                break
            except:
                logger.warning("Campo de RM não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, '_ggf0yb')))
                inputCNPJ = driver.find_element(By.ID, '_ggf0yb')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputCNPJ)
                inputCNPJ.send_keys(CNPJMir)
                break
            except:
                logger.warning("Campo de CNPJ não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.visibility_of_element_located((By.ID, '_ed1r0b')))
                inputTomador = driver.find_element(By.ID, '_ed1r0b')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputTomador)
                inputTomador.send_keys(CNPJPetro)
                break
            except:
                logger.warning("Campo de tomador não encontrado")
                controle.checkpoint()
        while True:
            try:
                # "Município de emissão da NF" (antigo _nsg0hd). Opções vêm acentuadas
                # ("Araucária (PR)"), por isso a comparação ignora acentos.
                wait.until(EC.element_to_be_clickable((By.ID, '_gbcqu')))
                btnMunicipio = driver.find_element(By.ID, '_gbcqu')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnMunicipio)
                btnMunicipio.click()
                time.sleep(1)
                escolher_opcao_dropdown(driver, btnMunicipio, municipio)
                # Pressiona ENTER para selecionar o primeiro item filtrado
                # drop93 = driver.find_elements(By.CLASS_NAME, 'w-dropdown-item')
                # for item in drop93:
                #     if municipio.lower() in item.text.lower():
                #         item.click()
                #         break
                # btnMunicipio.send_keys(Keys.ENTER)
                break
            except:
                logger.warning("Escolha de Município não encontrada")
                controle.checkpoint()
        # while True:
        #     try:
        #         wait.until(EC.element_to_be_clickable((By.ID, '_nsg0hd')))
        #         btnMunicipio = driver.find_element(By.ID, '_nsg0hd')
        #         driver.execute_script("arguments[0].scrollIntoView(true);", btnMunicipio)
        #         btnMunicipio.click()
        #         drop93 = driver.find_elements(By.CLASS_NAME, 'w-dropdown-item')
        #         for item in drop93[::-1]:
        #             print(municipio)
        #             if municipio in item.text:
        #                 item.click()
        #                 break
        #         break
        #     except:
        #         print("Escolha de Município não encontrada")
        while True:
            try:
                # Classificação LC 116/2003 (antigo _z2jfab). Seleciona pela opção que começa
                # com o código ("16.02 ...", "11.04 ...").
                wait.until(EC.element_to_be_clickable((By.ID, '_ftxlpb')))
                btnLC = driver.find_element(By.ID, '_ftxlpb')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnLC)
                btnLC.click()
                time.sleep(1)
                escolher_opcao_dropdown(driver, btnLC, classificacao_lc + ' ', exato=False)
                break
            except Exception as e:
                logger.warning(f"Escolha de classificação LC não encontrada: {e}")
                controle.checkpoint()
        while True:
            try:
                # "Valor de retenção ISS". Atenção: o antigo _$dddb agora é "Valor do IBS Estadual".
                wait.until(EC.visibility_of_element_located((By.ID, '_hinel')))
                inputRetencao = driver.find_element(By.ID, '_hinel')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputRetencao)
                inputRetencao.clear()
                inputRetencao.send_keys(str(valorRetencao).replace('.',',').replace('-', ''))
                break
            except:
                logger.warning("Campo de valor retencao ISS não encontrado")
                controle.checkpoint()

        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_g053ud')))
                btnAdicionar = driver.find_element(By.ID, '_g053ud')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnAdicionar)
                btnAdicionar.click()
                break
            except:
                logger.warning("Botão Adicionar não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_ipc3qb')))
                btnGeral = driver.find_element(By.ID, '_ipc3qb')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnGeral)
                btnGeral.click()
                break
            except:
                logger.warning("Botão Geral não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_xayoyc')))
                inputQt = driver.find_element(By.ID, '_xayoyc')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputQt)
                inputQt.send_keys('1')
                break
            except:
                logger.warning("Input Quantidade de Itens não encontrado")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_29vmnb')))
                inputPreco = driver.find_element(By.ID, '_29vmnb')
                driver.execute_script("arguments[0].scrollIntoView(true);", inputPreco)
                inputPreco.send_keys(str(ValorSAP).replace('.',',').replace('-', ''))
                break
            except:
                logger.warning("Input Preço não encontrado")
                controle.checkpoint()
            # try:
            #     div_elements = WebDriverWait(driver, 20).until(
            #     EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.w-chk.w-chk-dsize")))
            #     total_divs = len(div_elements)
            #     print(f"Total de <div> encontrados: {total_divs}")
            #     for div_element in div_elements:
            #         try:
            #             WebDriverWait(driver, 10).until(
            #             EC.element_to_be_clickable(div_element))
            #             div_element.click()
            #             print("Elemento clicado com sucesso.")
            #         except Exception as e:
            #             print("Erro ao clicar no elemento:", e)
            #     break
            # except Exception as e:
            #     print("Erro ao localizar os elementos:", e)
        while True:
            try:
                time.sleep(3)
                div_elements = WebDriverWait(driver, 20).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.w-chk.w-chk-dsize")))
                total_divs = len(div_elements)
                logger.info(f"Total de <div> encontrados: {total_divs}")
                if total_divs > 0:
                    last_div = div_elements[-1]
                    try:
                        WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable(last_div))
                        last_div.click()
                        logger.info("Último elemento clicado com sucesso.")
                    except Exception as e:
                        logger.error(f"Erro ao clicar no último elemento: {e}")
                else:
                    logger.warning("Nenhum elemento foi encontrado para clicar.")
                break
            except Exception as e:
                logger.error(f"Erro ao localizar os elementos: {e}")
        time.sleep(5)
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_w_slkb')))
                btnAvancar = driver.find_element(By.ID, '_w_slkb')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnAvancar)
                btnAvancar.click()
                break
            except:
                logger.warning("Botão Avançar não encontrado")
                controle.checkpoint()
        if modo_teste:
            # MODO_TESTE=1: vai até a tela de revisão e para de vez. Nunca clica em Salvar/Enviar
            # e não remove a linha da planilha. Ctrl+Shift+Q fecha o navegador e encerra.
            while True:
                botoes = [b for b in driver.find_elements(By.CSS_SELECTOR, "button.w-btn")
                          if b.is_displayed() and b.text.strip() == "Enviar"]
                if botoes:
                    break
                logger.warning("MODO TESTE: aguardando a tela de revisão (botão Enviar ainda não apareceu)")
                controle.checkpoint()
                time.sleep(5)
            logger.info(f"MODO TESTE: fatura {serie}-{Nota} chegou na tela de revisão. NADA foi salvo ou enviado. "
                        "Ctrl+Shift+Q para fechar.")
            controle.notificar("Modo teste: tela de revisão aberta. Nada foi enviado. Ctrl+Shift+Q fecha.")
            while controle.rodando:
                time.sleep(0.5)
            raise SystemExit("Modo teste encerrado pelo usuário")
        if pausar_antes_de_enviar:
            # Pausa de conferência (PAUSAR_ANTES_DE_ENVIAR=1): só na primeira fatura da execução.
            pausar_antes_de_enviar = False
            logger.info("PAUSADO antes de enviar a primeira fatura. Confira a tela e aperte ctrl+shift+space para enviar.")
            controle.pausado = True
            controle.notificar("Confira a fatura e aperte Ctrl+Shift+Space para enviar")
            controle.checkpoint()
        while True:
            try:
                # Busca pelo texto: o ID _jsl7tb, que era o "Enviar", agora é "Salvar" no formulário.
                wait.until(EC.presence_of_element_located((By.CLASS_NAME, "multiDivContainer")))
                wait.until(lambda d: d.execute_script('return document.readyState') == 'complete')
                time.sleep(1)
                clicar_botao_texto(driver, "Enviar")
                logger.info(f"Fatura {serie}-{Nota} ENVIADA")
                break
            except Exception as e:
                logger.warning(f"Botão Enviar não encontrado: {e}")
                controle.checkpoint()
        while True:
            try:
                wait.until(EC.element_to_be_clickable((By.ID, '_qfivt')))
                btnSair = driver.find_element(By.ID, '_qfivt')
                driver.execute_script("arguments[0].scrollIntoView(true);", btnSair)
                wait.until(lambda d: d.execute_script('return document.readyState') == 'complete')
                btnSair.click()
                # driver.get('https://portal.us.bn.cloud.ariba.com/dashboard/home')
                break
            except:
                try:
                    # Fallback caso o ID _qfivt tenha mudado: botão com texto "Sair" na tela de confirmação
                    clicar_botao_texto(driver, "Sair")
                    break
                except Exception as e:
                    logger.warning(f"Botão Sair não encontrado: {e}")
                controle.checkpoint()
        # with open(r'C:\Visual_Rodopar\Sub\Enviados.txt', 'a') as file:
        #     file.write("Fatura " + 'se' + '-'+ NumeroNota + ", em " + datetime.now().strftime('%d/%m/%Y %H:%M:%S \n'))
        # driver.get('https://portal.us.bn.cloud.ariba.com/dashboard/home')
        # Registra a NF enviada na aba "Enviadas" (a linha original fica na planilha como histórico).
        # Antes o bot apagava a linha e regravava o arquivo com o pandas, o que também apagava as outras abas.
        registrar_enviada(caminho_arquivo, [serie, Nota, rm, contrato, CNPJMir, ValorSAP,
                                            datetime.now().strftime("%d/%m/%Y %H:%M:%S")])
        enviadas.add(chave_nota(serie, Nota))
        logger.info(f"Fatura {chave_nota(serie, Nota)} registrada na aba '{ABA_ENVIADAS}'")
    # Fecha o navegador ao terminar: não deixa uma sessão do Ariba aberta e logada na máquina
    try:
        driver.quit()
    except Exception as e:
        logger.error(f"Erro ao fechar o Chrome no fim da execução: {e}")

if __name__ == "__main__":
    logger.info("Inicia o processo do bot que fecha popups")

    try:
        automacao_selenium()
    except SystemExit as e:
        logger.info(str(e))
    except Exception as e:
        logger.error(f"Ocorreu um erro durante a execução do bot: {e}")

    finally:
        logger.info("Encerra o processo do bot depois que a automação terminar")
        logger.info('ok')
