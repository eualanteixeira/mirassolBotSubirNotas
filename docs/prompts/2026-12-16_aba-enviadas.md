# Prompt: gravar cada NF enviada numa aba "Enviadas" e pulá-las ao rodar de novo

Data: 16/12/2026 · Versão: sem versão · Commit(s): (este commit)

Cole o texto abaixo no Claude Code aberto na raiz do projeto `botSubirNF`.

---

## Contexto
Até aqui, depois de cada envio o bot apagava a primeira linha da planilha e regravava o arquivo com
`listaFaturas.to_excel(...)`. Isso fazia três coisas ruins:
- não deixava registro do que foi enviado;
- regravava o arquivo com uma aba só, apagando qualquer outra aba;
- obrigava a trabalhar numa cópia ("- ENVIO") para não perder a planilha original.

O usuário pediu uma aba preenchida a cada NF enviada com sucesso, para que uma nova execução não passe de novo por elas.

## O que fazer
Em `src/main/main.py`:
1. Constantes `ABA_ENVIADAS = "Enviadas"` e `COLUNAS_ENVIADAS = [Serie, N° NF, RM, Contrato, CNPJ MIRASSOL,
   Valor do Frete - SAP, Enviada em]`.
2. `chave_nota(serie, nota)`: devolve `SERIE-NUMERO` em maiúsculas e tira um `.0` que venha do Excel.
3. `ler_enviadas(caminho)`: lê a aba com pandas (`dtype=str`). Se a aba não existir (`ValueError`), devolve um conjunto vazio.
4. `registrar_enviada(caminho, valores)`: abre o arquivo com `openpyxl.load_workbook`, cria a aba com cabeçalho se
   faltar, acrescenta a linha e salva sem mexer nas outras abas. Se falhar (planilha aberta no Excel etc.), registra no
   log e mostra um alerta dizendo que a fatura **foi enviada** mas não foi registrada. Depois tenta de novo, até conseguir.
5. No início do fluxo: `enviadas = ler_enviadas(caminho_arquivo)`, mais o log de quantas serão puladas.
6. No laço, logo depois de ler `serie` e `Nota`: se `chave_nota(serie, Nota)` está em `enviadas`, registrar no log e dar `continue`.
7. Depois do "Sair" da fatura enviada: `registrar_enviada(...)` com a data/hora atual e `enviadas.add(...)`. Isso
   **substitui** o `iloc[1:]` + `to_excel`: a linha original não é mais apagada.

## Regras e decisões
- A aba principal fica intacta e serve de histórico. A aba "Enviadas" é o checkpoint.
- Para reenviar uma NF de propósito, apaga-se a linha dela na aba "Enviadas".
- `MODO_TESTE` não grava nada (encerra antes de enviar).
- Nunca editar a planilha com o robô rodando (o alerta do item 4 cobre o caso de a planilha estar aberta).

## Arquivos
- `src/main/main.py`
- `README.md` e `docs/bot_subir_nf.md`: descrição do checkpoint.

## Como conferir
- `uv run ruff check src/main/main.py --select F821,F811,E9`.
- Teste fora do Ariba numa cópia da planilha 4: as funções foram extraídas do `main.py` e duas NFs foram registradas. A aba
  "Enviadas" foi criada, a aba principal continuou com 47 linhas e as mesmas colunas, e na releitura 2 NFs seriam puladas e 45 enviadas.

## Pendências
- Se o envio de uma fatura falhar no meio, o bot ainda trava nessa fatura (laços `while True` sem limite). O ideal pela
  regra dos robôs é registrar o motivo numa aba/coluna de erro e seguir para a próxima.
