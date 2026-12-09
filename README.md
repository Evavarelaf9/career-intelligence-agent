# Career Intelligence Agent — versão 0.2 (enxuta)

Todo dia às 7h40, um robô consulta os quadros de vagas de empresas-alvo, descarta o que não serve,
avalia o resto requisito por requisito com IA e grava as melhores vagas no seu banco do Notion
"Assistente de Carreira — Vagas e Candidaturas". Se você configurar e-mail, também chega um resumo.

Ele **não** se candidata, não envia currículo e não fala com ninguém em seu nome. A decisão continua sua, no Notion.

## Como funciona

1. **Coleta** — lê as vagas abertas de cada empresa em `config/companies.yaml`, pelas APIs públicas do
   Greenhouse, do Lever e do Ashby.
2. **Já conhecidas** — ignora vagas que já estão no Notion, comparando o link e o par empresa + cargo.
3. **Vaga encerrada** — uma vaga "Nova" no Notion que sumiu do quadro da empresa passa para "Vaga encerrada".
4. **Filtros** — descarta, com o motivo registrado: nível acima de júnior, mais de 2 anos de experiência,
   título fora das suas áreas, híbrido ou presencial fora de Goiânia e região, remoto restrito a outro país,
   publicada há mais de 45 dias, prazo vencido, janela de formatura incompatível.
5. **Avaliação por IA** — para cada requisito da vaga: atende, parcial, sem informação ou não atende.
   O "atende" só vale se citar um fato de `config/profile.yaml`; sem fato, vira "sem informação".
6. **Nota** — fórmula com os pesos de `config/scoring.yaml` (obrigatórios 35, alinhamento 20, nível 15,
   modalidade 10, aprendizado 10, diferenciais 5, recência 5).
7. **Registro** — vagas com nota 60 ou mais entram no Notion com Status "Nova" e o resumo nas Observações.

## Passo a passo para colocar no ar

Faça na ordem. Tudo leva uns 30 minutos.

### 1. Repositório no GitHub

1. Crie uma conta em github.com, se ainda não tiver.
2. Crie um repositório **privado** chamado `career-intelligence-agent` (botão "New repository").
3. Envie os arquivos deste projeto. O jeito mais simples: na página do repositório vazio, clique em
   "uploading an existing file" e arraste o **conteúdo** da pasta (não a pasta em si).
   Atenção: a pasta `.github` começa com ponto e pode ficar escondida no seu computador. Ela precisa ir junto,
   porque é ela que agenda a busca. Se o upload pelo navegador não levar a pasta, use o GitHub Desktop ou o git.

### 2. Integração do Notion

1. Acesse a página de integrações do Notion (no app: Configurações → Conexões → "Desenvolver ou gerenciar
   integrações", ou notion.so/profile/integrations).
2. Crie uma integração **interna**, com o nome "Career Agent", no seu workspace.
3. Em capacidades, deixe marcado ler conteúdo, atualizar conteúdo e inserir conteúdo.
4. Copie o **segredo** (começa com `ntn_` ou `secret_`). Guarde para o passo 4.
5. Abra o banco "Assistente de Carreira — Vagas e Candidaturas" → menu `…` no canto → **Conexões** →
   adicione "Career Agent". Sem isso, a integração não enxerga o banco.

### 3. Chave da IA (opcional, mas recomendada)

1. Acesse console.anthropic.com, crie uma conta e adicione um pouco de crédito.
2. Em "API Keys", crie uma chave e copie (começa com `sk-ant-`).
3. Sem essa chave o robô funciona com um avaliador simples, que **não** analisa requisitos. As notas ficam
   mais grosseiras e as Observações avisam isso.

Custo esperado: só vagas que passam pelos filtros vão para a IA, até 40 por dia, e cada vaga é avaliada uma
vez só (fica em cache). Meça no primeiro mês na própria página de uso do console.

### 4. Segredos no GitHub

No repositório: **Settings → Secrets and variables → Actions → New repository secret**. Crie:

| Nome | Valor | Obrigatório |
| --- | --- | --- |
| `NOTION_TOKEN` | o segredo da integração do Notion | Sim |
| `ANTHROPIC_API_KEY` | a chave da Anthropic | Recomendado |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO` | dados de um e-mail para mandar o resumo | Não |

Para Gmail, use `smtp.gmail.com`, porta `587` e uma **senha de app** (não a sua senha normal), criada em
"Segurança → Senhas de app" na conta Google, que exige verificação em duas etapas.

### 5. Primeira rodada (ensaio)

1. No repositório, abra a aba **Actions**. Se o GitHub pedir, autorize os workflows.
2. Escolha "Busca diária de vagas" → **Run workflow** → marque **Ensaio** → Run.
3. Quando terminar, abra a execução: o resumo mostra quantas vagas foram lidas, os descartes por motivo,
   os quadros não encontrados e a lista do que seria gravado.
4. Se estiver bom, rode de novo sem o Ensaio. A partir daí ele roda sozinho às 7h40 todo dia.

Se uma rodada falhar, o GitHub manda e-mail para você.

## O que ajustar depois

- **`config/profile.yaml`** — o mais importante. Preencha `previsao_formatura` (AAAA-MM) e `ingles`, e acrescente
  fatos do seu currículo (projetos, ferramentas, cursos), cada um com um id. Quanto mais fatos comprovados,
  mais requisitos saem de "sem informação" para "atende".
- **`config/companies.yaml`** — 7 empresas estão verificadas; 13 estão como `a_confirmar`. Depois da primeira
  rodada, o resumo lista os "quadros não encontrados": corrija o identificador ou apague a linha.
  Para achar o identificador, abra a página de vagas da empresa: ele é a parte depois de
  `job-boards.greenhouse.io/`, `jobs.lever.co/` ou `jobs.ashbyhq.com/`.
- **`config/scoring.yaml`** — pesos, cidades aceitas, termos de área, nota mínima. Se você recusar muitas
  vagas pelo mesmo motivo, é aqui que se corrige.

## Rodar no seu computador (opcional)

```bash
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env             # no Windows: copy .env.example .env  — e preencha
python -m app.worker --dry-run   # ensaio: não grava nada
pytest                           # testes
```

## Limites desta versão

- **Não testado contra as APIs ao vivo.** O ambiente onde o código foi escrito não tinha acesso de rede a
  esses sites. Os formatos seguem a documentação oficial de cada ATS, e os testes usam respostas montadas a
  partir dela. Por isso a primeira rodada deve ser um ensaio.
- Gupy, Workable, LinkedIn e Indeed não têm conector. A busca diária no Claude continua cobrindo essas fontes.
- Sem painel web, sem geração de currículo e sem ajuste automático de pesos: ficam para as próximas fases
  (veja o roadmap no doc de análise).
- Datas: o agendamento usa UTC (10:40 = 7:40 em Brasília). Se o horário de verão voltar, ajuste o `cron`.

## Estrutura

```
app/
  sources/      conectores Greenhouse, Lever, Ashby
  pipeline/     normalização, deduplicação, filtros
  scoring/      avaliação por IA, avaliador heurístico, fórmula
  store/        gravação no Notion
  report.py     resumo em Markdown e HTML
  worker.py     a rodada diária (python -m app.worker)
config/         empresas, perfil e regras de nota
tests/          34 testes, com respostas simuladas das APIs
.github/        busca diária e CI
docs/           decisões arquiteturais
```
