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

### 3. Avaliação gratuita (nada a fazer)

O robô do GitHub coleta as vagas, aplica os filtros e dá uma **nota heurística**, sem IA e sem custo. As vagas que
passam vão para o Notion com a observação "AGUARDA AVALIAÇÃO DO CLAUDE". A **busca diária no Claude**, que roda às
7h41 e faz parte da sua assinatura, lê essas linhas, avalia cada vaga requisito por requisito contra o seu perfil e
atualiza a nota. Por isso o robô roda às 6h20: as vagas já estão no Notion quando o Claude começa.

O currículo adaptado também sai de graça: peça ao Claude na conversa ("faça o currículo para a vaga X"), que ele
gera com o mesmo currículo-base e o mesmo validador deste repositório. O workflow "Currículo para uma vaga" sem chave
de IA entrega o currículo-base.

**Opcional e pago:** com o segredo `ANTHROPIC_API_KEY`, o próprio robô avalia as vagas e adapta o currículo por IA.
(O GitHub Models, que daria IA gratuita dentro do GitHub, foi descontinuado em 30/07/2026.)

### 4. Segredos no GitHub

No repositório: **Settings → Secrets and variables → Actions → New repository secret**. Crie:

| Nome | Valor | Obrigatório |
| --- | --- | --- |
| `NOTION_TOKEN` | o segredo da integração do Notion | Sim |
| `ANTHROPIC_API_KEY` | chave da Anthropic, só se quiser usar o Claude (pago) | Não |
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

## Aprendizado com as suas decisões (Fase 4)

Quando você muda o Status de uma vaga no Notion para **Recusada por mim** (e escreve o **Motivo da recusa**) ou para **Aprovada por mim**, o robô aprende com isso na rodada seguinte:

- empresa recusada 2 vezes (e nunca aprovada), ou recusada por motivo da empresa: prioridade −10;
- palavra do cargo que aparece em 2 recusas e em nenhuma aprovação: −5; em 2 aprovações e nenhuma recusa: +3;
- presencial ou híbrido recusado 2 vezes por causa do local: −5.

O ajuste vai de −15 a +5 e **não muda a Compatibilidade**: só decide se a vaga entra no Notion e a ordem no relatório. Cada vaga ajustada diz o motivo nas observações, e o relatório tem a seção "Aprendizado com suas decisões". Uma recusa sozinha nunca muda nada; são precisas 2 decisões parecidas.

## Currículo adaptado para uma vaga (Fase 2)

Quando você aprovar uma vaga, gere um currículo feito para ela:

1. Aba **Actions** → **Currículo para uma vaga** → **Run workflow**.
2. Cole o **link da vaga** ou o **link da linha da vaga no Notion** e escolha o idioma (`auto` detecta pela vaga).
3. Ao terminar, baixe o pacote em **Artifacts**, na página da execução: currículo em DOCX e PDF e o `kit.md`.

O `kit.md` traz: palavras-chave da vaga que o currículo cobre e as que faltam, perguntas que podem melhorar o
currículo, um rascunho de carta de apresentação e respostas para perguntas comuns de formulário.
Se você usou o link do Notion, a linha da vaga passa para **Currículo em revisão**.

**Como a invenção é impedida:** a IA só pode escolher, reordenar e reescrever as linhas de `config/resume_base.yaml`,
e cada texto precisa citar fatos de `config/profile.yaml`. Depois, o código confere: todo número e toda tecnologia
que aparecem no texto precisam estar nos fatos citados. O que não passa é removido, a seção volta para o texto do
currículo-base e o motivo aparece no fim do `kit.md`. Curso em andamento, interesse e evento nunca contam como prova.

O currículo tenta caber em uma página: se passar, as certificações menos relevantes são cortadas (a SFC nunca sai).

Segredos extras para o cabeçalho (o telefone e o e-mail não ficam no código):

| Nome | Valor |
| --- | --- |
| `RESUME_PHONE` | seu telefone, como quer que apareça |
| `RESUME_EMAIL` | seu e-mail |
| `RESUME_LINKEDIN` | o endereço do seu LinkedIn (opcional) |

Sites que bloqueiam leitura automática (às vezes a Gupy): no seu computador, salve a descrição num arquivo de texto e rode
`python -m app.resume --text-file vaga.txt --company "Empresa" --title "Cargo"`.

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
- Gupy, LinkedIn e Indeed não têm conector, por causa dos termos de uso (ver ADR-011). Elas entram pelos alertas oficiais de vagas que chegam no seu Gmail, lidos pela busca diária no Claude (só leitura). Workable e sites de carreira continuam cobertos pela busca do Claude.
- Sem painel web e sem ajuste automático de pesos: ficam para as próximas fases (veja o roadmap no doc de análise).
- Datas: o agendamento usa UTC (10:40 = 7:40 em Brasília). Se o horário de verão voltar, ajuste o `cron`.

## Estrutura

```
app/
  sources/      conectores Greenhouse, Lever, Ashby
  pipeline/     normalização, deduplicação, filtros
  scoring/      avaliação por IA, avaliador heurístico, fórmula
  store/        gravação no Notion
  resume/       currículo adaptado por vaga, validador anti-invenção, DOCX e PDF
  report.py     resumo em Markdown e HTML
  worker.py     a rodada diária (python -m app.worker)
config/         empresas, perfil (fatos), currículo-base e regras de nota
tests/          51 testes, com respostas simuladas das APIs
.github/        busca diária, currículo por vaga e CI
docs/           decisões arquiteturais
```
