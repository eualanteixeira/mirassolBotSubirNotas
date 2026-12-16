# Prompt: esperar a tela de anexo do Ariba em vez de desistir em menos de 1 segundo

Data: 16/12/2026 · Versão: sem versão · Commit(s): (este commit)

Cole o texto abaixo no Claude Code aberto na raiz do projeto `botSubirNF`.

---

## Contexto
No envio da planilha 4 (16/12/2026), o bot parou na primeira nota (SRT-1107) com o alerta
"Arquivo-1107.pdf não encontrado", mas o PDF estava na pasta. O laço do anexo procurava o campo de arquivo
(`name="_lqy5hc"`) 100 vezes **sem pausa** e desistia em menos de 1 segundo quando a tela de anexo do Ariba demorava a
carregar. A mensagem culpava o arquivo, que não era o problema. Nenhuma fatura foi enviada nessa tentativa.

## O que fazer
Em `src/main/main.py`, no passo do anexo (logo antes de "Adicionar anexo" `_ucj$3`):
1. Antes do laço, conferir `os.path.isfile(caminho_pdf)`. Se o PDF não existir, alerta com o caminho completo e encerra.
2. No laço, esperar o campo com `WebDriverWait(driver, 2).until(EC.presence_of_element_located((By.NAME, "_lqy5hc")))`,
   até 15 tentativas (~30 s), registrando "Tela de anexo ainda não carregou (tentativa N/15)".
3. Ao anexar, registrar "Anexo enviado: <caminho>".
4. Se a tela não carregar em ~30 s, alerta dizendo que é a **tela do Ariba** que não carregou e que o PDF existe.

## Regras e decisões
- A mensagem tem que apontar a causa real (arquivo ausente x tela que não carregou).
- Nada muda no restante do fluxo.

## Arquivos
- `src/main/main.py`: bloco do anexo.

## Como conferir
- `uv run ruff check src/main/main.py --select F821,F811,E9`.
- Envio real da planilha 4 em 16/12/2026 após a correção (acompanhar no log as linhas "Anexo enviado" e "ENVIADA").

## Pendências
- Os demais laços `while True` do fluxo continuam sem limite de tentativas (regra dos robôs: erro num item não deve
  travar o lote).
