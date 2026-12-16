# Prompts das alterações

Cada alteração do Bot Subir NF tem aqui um **prompt**: um texto que se pode colar no Claude Code (ou outro agente),
aberto na raiz do projeto, para entender ou refazer a alteração sem a conversa original.

Regra (desde 16/12/2026): **toda alteração** do robô leva o seu prompt no **mesmo commit**, e o commit vai para o
GitHub. O hook `.githooks/pre-commit` recusa commit sem arquivo nesta pasta (ativar uma vez por máquina com
`git config core.hooksPath .githooks`). A mesma alteração atualiza, em linguagem simples, a página do robô no Notion.

## Índice

| Data | Versão | Prompt |
|---|---|---|
| 16/12/2026 | sem versão | [Formulário novo do Ariba (reforma tributária) e senhas no .env](2026-12-16_formulario-ariba-reforma-tributaria.md) |
| 16/12/2026 | sem versão | [Esperar a tela de anexo em vez de desistir em < 1 s](2026-12-16_espera-tela-anexo.md) |
| 16/12/2026 | sem versão | [Aba "Enviadas": registra cada NF enviada e pula as já enviadas](2026-12-16_aba-enviadas.md) |

## Modelo

Nome do arquivo: `AAAA-MM-DD_v<versão>_<tema-curto>.md` (sem versão publicada: `AAAA-MM-DD_<tema-curto>.md`).
Seções: Contexto · O que fazer · Regras e decisões · Arquivos · Como conferir · Pendências (mesmo modelo da base
`mirassol_rpa_core/docs/prompts/README.md`).
