# Decisões arquiteturais

As decisões 001 a 005 vêm do MVP. Da 006 em diante, são da versão 0.2 (versão enxuta, dez/2026).

## ADR-001 — Monólito modular
Mantida. Um único pacote Python, com módulos por responsabilidade (`sources`, `pipeline`, `scoring`, `store`).

## ADR-002 — Sem scraping autenticado
Mantida. Só APIs públicas de job board, feitas para sites de carreira exibirem vagas. LinkedIn continua fora.

## ADR-003 — Camada de IA desacoplada
Mantida e implementada: `Evaluator` é uma interface com dois avaliadores, `AnthropicEvaluator` e `HeuristicEvaluator`.

## ADR-004 — Aprovação humana obrigatória
Mantida. O worker só registra vagas com Status "Nova". Aprovar, gerar currículo e enviar continuam sendo decisões dela.

## ADR-005 — SQLite local, PostgreSQL em produção
**Substituída pela ADR-007.**

## ADR-006 — Fontes: ATS em vez de RSS
Quase nenhuma empresa brasileira publica vagas em RSS. Greenhouse, Lever e Ashby têm APIs públicas com campos
estruturados e removem a vaga quando ela fecha, o que também resolve a detecção de vaga encerrada.

## ADR-007 — Notion como banco e painel na versão enxuta
O banco "Assistente de Carreira — Vagas e Candidaturas" já existe e já é onde ela decide. Usá-lo evita construir
painel, login, PostgreSQL e hospedagem agora. Custo: consultas limitadas e dependência da API do Notion.
Revisitar quando o painel web entrar no roadmap.

## ADR-008 — Worker agendado no GitHub Actions
A busca não pode depender de um computador ligado às 7h. Um workflow agendado roda, grava e termina.
Falha da rodada (nenhuma empresa respondeu ou o Notion recusou a gravação) encerra com erro, e o GitHub avisa por e-mail.

## ADR-009 — Nota em três camadas
1. Filtros eliminatórios em código, com motivo registrado (nível, anos de experiência, área, local, idade, formatura).
2. IA classifica requisito por requisito, com saída estruturada (Pydantic).
3. Fórmula fixa com pesos em `config/scoring.yaml` calcula o número.
A IA nunca dá a nota final.

## ADR-010 — Regra anti-invenção aplicada em código
Um requisito só pode ficar como "atende" ou "parcial" se citar um fato existente em `config/profile.yaml`.
O código rebaixa para "sem informação" qualquer veredito sem fato válido, seja qual for a resposta da IA.

## ADR-011 — Gupy, LinkedIn e Indeed entram por alertas de e-mail, não por conector
Os termos de uso da Gupy para candidatos proíbem "agregar, copiar ou duplicar partes" da plataforma, e ela não tem API oficial para candidatos (a API dela é para empresas clientes). LinkedIn e Indeed bloqueiam leitura automática.
Decisão (10/12/2026): nenhum conector no robô para essas plataformas. Ela assina os alertas oficiais de vagas (LinkedIn e Indeed diários, recomendações da Gupy a cada 2 semanas) e a busca diária no Claude lê esses e-mails no Gmail, só leitura, confere cada vaga na página oficial e registra no Notion.
Custo zero e dentro dos termos de uso. Vaga de alerta sem página oficial encontrada entra como "NÃO VERIFICADA", com nota no máximo 70.
