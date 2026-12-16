# Prompt: adaptar o bot ao formulário novo de "Fatura fora da PO" do Ariba (reforma tributária) e tirar as senhas do código

Data: 16/12/2026 · Versão: sem versão · Commit(s): (este commit)

Cole o texto abaixo no Claude Code aberto na raiz do projeto `botSubirNF`.

---

## Contexto
Em dezembro de 2026 a Petrobras mudou o formulário de "Fatura fora da PO" no SAP Business Network (Ariba) por causa da
reforma tributária (manual "SAP Business Network Ariba – Envio e Acompanhamento de Faturas v1", dez/2026, fora do git).
O bot travava no campo "Modelo do documento fiscal", que deixou de existir. Além disso, o ID que o bot usava para a
retenção (`_$dddb`) passou a ser o campo "Valor do IBS Estadual", então o bot antigo lançaria a retenção no campo errado.
As senhas do Ariba estavam escritas no `main.py` (e estão no histórico do git).

## O que fazer
Em `src/main/main.py`, função `automacao_selenium()`:
1. **Data da fatura** (`DF_m5iyuc`, obrigatória, não aceita data futura): preencher com a data do dia (`dd/mm/aaaa`)
   e dar TAB. Decisão do usuário: data do dia do lançamento, não a da emissão da NF.
2. **Tipo de Fatura** (`_g9ppv`, substitui o antigo `_rqrdvc` "Modelo do documento fiscal" / opção "56 - NF Serviço
   Eletrônica"): escolher `TIPO_FATURA = "NF Serviço Eletrônica – Modelo Municipal (sem XML)"`.
3. **Município de emissão da NF** (`_gbcqu`, antigo `_nsg0hd`): as opções vêm acentuadas ("Araucária (PR)") e a
   planilha não; comparar com `normalizar()` (sem acento, minúsculas, traço comum) via `escolher_opcao_dropdown()`,
   que localiza a opção por JavaScript (o dropdown tem ~5.000 itens).
4. **Classificação LC 116/2003** (`_ftxlpb`, antigo `_z2jfab`): escolher a opção que começa com o código da planilha
   ("16.02 " ou "11.04 ").
5. **Valor de retenção ISS** (`_hinel`): recebe a coluna "Valor Retencao". Não usar mais `_$dddb` (agora IBS Estadual).
6. **Enviar / Sair**: clicar pelo texto do botão (`clicar_botao_texto`), porque `_jsl7tb` agora é "Salvar" no formulário.
   "Sair" tenta `_qfivt` e, se não achar, o botão com texto "Sair".
7. Modos por variável de ambiente:
   - `MODO_TESTE=1`: preenche a primeira fatura, avança até a tela de revisão (botão "Enviar" visível) e para de vez.
     Nunca clica em Salvar/Enviar e não apaga linha da planilha. Ctrl+Shift+Q encerra.
   - `PAUSAR_ANTES_DE_ENVIAR=1`: pausa (via `controle`) antes de enviar a primeira fatura; Ctrl+Shift+Space envia.
8. **Senhas fora do código**: `LOGINS_ARIBA` (CNPJ da filial → login) fica no código; a senha vem do `.env` na
   variável `ARIBA_SENHA_<6 últimos dígitos do CNPJ>` (ver `.env.example`). `carregar_env()` lê o `.env` do diretório do
   executável/script, da pasta atual ou da raiz do projeto. `credenciais_ariba(cnpj)` é chamada **fora** do
   `try/except` vazio do login, para que a falta de senha pare o bot com mensagem em vez de entrar em loop.
9. Ao terminar todas as linhas, `driver.quit()`: antes o Chrome ficava aberto e logado no Ariba.

Campos que continuam iguais: `_sarwgb` (nº da NF), anexo `_2h2c5c` → `_jbqvrb` → input `_lqy5hc` → `_ucj$3`,
Lastro `_8wvuvc` (só aparece depois do Tipo de Fatura + Atualizar `_yush9d`), Contrato `_sm64zb`, RM `__rpqab`,
Identificação `_hal28`/`_ggf0yb`, Tomador `_ed1r0b`, item `_g053ud` → `_ipc3qb`, quantidade `_xayoyc`, preço `_29vmnb`,
Avançar `_w_slkb`.

## Regras e decisões
- Tipo de Fatura: "Modelo Municipal (sem XML)" (decisão do usuário; o "com XML" exige chave de 50 dígitos da NFS-e Nacional).
- Data da fatura = data do dia (decisão do usuário).
- Município: continua vindo da coluna "Cidade Origem" (em aberto com o faturamento: o campo pede o município de
  **emissão** da NF).
- CBS/IBS e retenções Cofins/CSLL/IR/PIS/INSS ficam 0: pelo manual (seções 7.6/7.7), CBS/IBS só valem para os modelos
  Fatura de Serviço e Fatura de Conhecimento de Transporte. Retenções federais: em aberto com o fiscal.
- Senhas nunca no código, docs, git ou Notion; só no `.env`. As senhas antigas estão no histórico do git: trocar no Ariba.
- Planilhas, PDFs e logs fora do git (`.gitignore`: `*.xlsx`, `*.xls`, `*.pdf`, `src/main/log/`).

## Arquivos
- `src/main/main.py`: campos novos, helpers `normalizar`, `escolher_opcao_dropdown`, `clicar_botao_texto`,
  `carregar_env`, `credenciais_ariba`, `LOGINS_ARIBA`, `TIPO_FATURA`, modos `MODO_TESTE` e `PAUSAR_ANTES_DE_ENVIAR`.
- `.env.example`: chaves `ARIBA_SENHA_*` sem valor.
- `.gitignore`: planilhas, PDFs e logs.
- `.githooks/pre-commit`: exige prompt em `docs/prompts/` (cópia do hook da base).
- `docs/prompts/`: este prompt e o índice.
- `docs/bot_subir_nf.md` e `README.md`: campos novos, modos e credenciais.

## Como conferir
- `uv run ruff check src/main/main.py --select F821,F811,E9`.
- `MODO_TESTE=1`: chegou à tela de revisão com todos os campos certos (SE-14778 em 15/12, SE-14779 em 16/12, e
  SRT-1114 com a senha lida do `.env` em 16/12). Nada foi salvo ou enviado nesses testes.
- Envio real em 16/12/2026, com aprovação do usuário: 8 notas da planilha 3 (SE-14779, 14780, 14781, 14783, 14784,
  14786, 14787, 14790), só as que batiam exatamente com o PDF (frete e ISS retido). Todas "ENVIADA", sem erro.
- Antes de rodar, conferir a planilha contra os PDFs: o campo "ISS Retido (Sim/Não)" e o "Valor dos Serviços" de cada nota.

## Pendências
- Faturamento: a coluna "Valor Retencao" vem sempre como 5% do frete, mas a maioria das notas tem "ISS Retido: Não".
  Corrigir antes de enviar (7 notas da planilha 3 e 46 de 47 da planilha 4).
- Confirmar com o fiscal/Petrobras: município de emissão e retenções federais.
- Melhorias sugeridas pelo manual: clicar "Atualizar" de novo antes de "Avançar"; descrição no item de linha; apagar a
  linha da planilha logo após o "Enviar" (evita tentativa duplicada do mesmo RM se o bot cair).
- Regras dos robôs ainda não aplicadas aqui: erro num item não deve parar o lote (hoje os laços `while True` não têm
  limite) e confirmação por mudança de tela em vez de `sleep` fixo.
