# WageGap AI

Análise da disparidade de renda no mercado de trabalho formal brasileiro, feita com
os microdados da RAIS. O projeto agrupa trabalhadores em perfis, mede quanto da
diferença salarial vem de gênero e raça e não da qualificação, e aponta onde
políticas públicas de capacitação profissional teriam mais impacto.

Projeto Integrador do 4º semestre, alinhado às ODS 5 (Igualdade de Gênero),
8 (Trabalho Decente e Crescimento Econômico) e 10 (Redução das Desigualdades).

## Principais resultados (RAIS 2024, região Norte)

Base: 3.020.326 vínculos formais ativos em 31/12/2024.

| | Diferença direta | Com o mesmo perfil profissional |
|---|---|---|
| Mulheres x homens | elas ganham 0,8% **a mais** | elas ganham **12,8% a menos** |
| Pessoas negras x brancas | ganham 27,2% a menos | ganham **8,4% a menos** |

- No total, as mulheres parecem ganhar igual, mas têm em média um perfil mais
  qualificado. Comparando pessoas com a mesma escolaridade, ocupação, setor, idade
  e local, a diferença aparece.
- A maior parte da diferença racial vem do acesso desigual a escolaridade e a
  cargos melhores. Mesmo assim, sobram 8,4% que o perfil não explica.
- Pelo SHAP, a qualificação pesa 34% na composição do salário e o gênero, 5%.
- As prioridades para capacitação se concentram no polo minerador do sudeste do
  Pará (Canaã dos Carajás, Marabá) e na agropecuária do interior paraense.

O relatório completo está em
[`Pipeline/data/output/2024_norte/diagnostico.md`](Pipeline/data/output/2024_norte/diagnostico.md).

## Como funciona

```mermaid
flowchart LR
    A[RAIS 2024<br/>FTP do MTE] --> B[Limpeza<br/>salário por hora]
    B --> C[K-Means<br/>perfis de trabalhadores]
    C --> D[Regressão + LightGBM/SHAP<br/>disparidade ajustada e peso dos fatores]
    D --> E[Diagnóstico<br/>índice de prioridade]
    E --> F[(MySQL)]
    F --> G[API FastAPI]
    G --> H[Dashboard]
```

1. **Coleta e limpeza:** baixa os microdados da RAIS, mantém os vínculos ativos com
   dados válidos e calcula o salário por hora, para comparar jornadas diferentes.
2. **Clusters:** o K-Means agrupa os trabalhadores por escolaridade, idade, jornada,
   ocupação, setor, porte da empresa e tempo de emprego. Sexo e raça ficam de fora,
   para que a diferença salarial dentro de cada perfil não seja explicada pela
   qualificação.
3. **Explicabilidade:** uma regressão linear (equação de Mincer) mede a disparidade
   bruta e a ajustada. Um modelo LightGBM com SHAP mede o peso de cada fator no
   salário.
4. **Diagnóstico:** o modelo simula cada trabalhador mudando uma característica
   (mulher como homem, pessoa negra como branca, sem ensino médio como com ensino
   médio). Os resultados viram um índice de prioridade por município e setor, com o
   público-alvo recomendado.

Detalhes da metodologia e das limitações estão em [`Pipeline/README.md`](Pipeline/README.md).

## Telas do dashboard

| Tela | O que mostra |
|---|---|
| Visão geral | KPIs do recorte (disparidade média, municípios, clusters, trabalhadores) |
| Clusters de perfis | Gráfico de bolhas com a disparidade de gênero e de raça de cada perfil |
| Explicabilidade (SHAP) | Peso de cada fator na renda e disparidade bruta x ajustada, por perfil |
| Ranking | Municípios e setores ordenados pelo índice de prioridade para capacitação |
| Configurações | Perfil (com empresa e CNPJ), senha, tema, idioma (pt/en/es), notificações, 2FA, exportação e exclusão de conta |

Os filtros de UF, setor e ano no topo valem para os KPIs e para o ranking.

## Tecnologias

- **Front-end:** HTML, CSS e JavaScript, servidos pelo Nginx
- **Back-end:** Python com FastAPI
- **Banco:** MySQL 8
- **Autenticação:** token JWT (PyJWT) e senhas com hash bcrypt
- **Dados e IA:** pandas, scikit-learn (K-Means), statsmodels (regressão), LightGBM e SHAP
- **Testes:** pytest e TestClient do FastAPI
- **Infraestrutura:** Docker Compose

## Como rodar

Pré-requisito: [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
git clone https://github.com/Rouxxz/WageGap-AI.git
cd WageGap-AI
cp .env.example .env
docker compose up -d --build
```

O `.env` da raiz guarda o usuário e as senhas do banco e é lido pelo
`docker-compose.yml`. Ele está no `.gitignore`; o `.env.example` traz valores de
desenvolvimento. Sem o `.env`, o `docker compose up` para com um aviso.
Ali também fica `ALLOWED_ORIGINS`: os endereços do front-end que podem chamar a API
pelo navegador (CORS), separados por vírgula. O padrão é `http://localhost:8080`.
E também `JWT_SECRET`, o segredo que assina os tokens de login (obrigatório; troque
o valor de exemplo fora do ambiente de desenvolvimento), e `JWT_EXP_MINUTES`, a
validade do token.

| Serviço | Endereço |
|---|---|
| Dashboard | http://localhost:8080 |
| API (documentação automática) | http://localhost:8000/docs |
| MySQL | `localhost:3307`, só nesta máquina (usuário e senha definidos no `.env`) |

Usuário de teste: `admin@wagegap.ai` / `123456`.

### Segurança e controle de acesso

Resumo do que protege o sistema, de ponta a ponta:

- **Login e token:** o login (ou o código do 2FA) devolve um token JWT assinado com o
  `JWT_SECRET`, com validade de `JWT_EXP_MINUTES` (padrão 60). O usuário vem sempre do
  token, nunca de um id na URL (`/api/users/me/...`).
- **API:** todas as rotas do dashboard e da conta exigem o token. Sem ele, ou com token
  inválido, adulterado ou vencido, a resposta é 401 com o cabeçalho
  `WWW-Authenticate: Bearer`. Trocar a senha e excluir a conta pedem também a senha atual.
- **Dashboard:** ao abrir `dashboard.html`, o front confere se existem usuário e token
  salvos (`sessao.js` e `protecao.js`, carregados no `<head>`). Sem eles, vai para o
  login antes de desenhar a tela ou chamar a API.
- **Sessão vencida:** todas as chamadas do dashboard passam pelo `apiFetch`
  (`dashboard/comum.js`). Se a API responder 401 por causa do token, ele apaga a sessão
  do navegador e volta ao login com o aviso "Sua sessão expirou". O 401 de "senha
  incorreta" não tem o `WWW-Authenticate`, então não derruba a sessão.
- **Sair da conta:** apaga usuário e token do navegador e não deixa voltar ao dashboard
  pelo botão "voltar".
- **CORS e erros:** só os endereços de `ALLOWED_ORIGINS` chamam a API pelo navegador.
  Erros inesperados viram um 500 com mensagem genérica; o detalhe vai só para o log.
- **Credenciais:** ficam no `.env` (fora do git). A porta do MySQL só é aberta nesta
  máquina (`127.0.0.1`), e os dados ficam no volume `mysql_data`. O
  `Back-end/.dockerignore` impede que o `Back-end/.env` seja copiado para dentro da
  imagem do backend.

### Dados do banco (volume persistente)

Os dados do MySQL ficam no volume `mysql_data`. Eles continuam lá depois de
`docker compose down`, de reiniciar o computador ou de recriar o container. Ou seja,
o pipeline não precisa rodar de novo.

O `Back-end/database/init.sql` (tabelas e dados de exemplo) **só roda quando o volume
está vazio**, na primeira subida. Mudanças no `init.sql` não chegam a um banco que já
existe. Para apagar tudo e voltar aos dados de exemplo:

```bash
docker compose down -v      # -v apaga o volume mysql_data
docker compose up -d
```

Depois disso, rode o pipeline de novo para carregar os dados reais.

### Cadastro de empresas

A plataforma é para empresas (B2B). O cadastro pede razão social e CNPJ, e cada
CNPJ pode ter uma única conta. O CNPJ é validado pelos dígitos verificadores no
navegador e na API, e já aceita o formato alfanumérico da Receita Federal.
Para testar, use `11.222.333/0001-81`, que é válido e não está no banco de exemplo.

Num banco novo, o dashboard começa só com dados de exemplo. Para carregar os dados
reais, rode o pipeline (próxima seção).

### Envio de e-mails (2FA e recuperação de senha)

Sem configuração, os e-mails não são enviados: o código do 2FA e o link de
recuperação aparecem no log da API (`docker compose logs backend`).

Para enviar de verdade, copie `Back-end/.env.example` para `Back-end/.env` e
preencha as variáveis `SMTP_*`. Com Gmail, use uma
[senha de app](https://myaccount.google.com/apppasswords), não a senha da conta.
Depois rode `docker compose up -d backend`.

O `Back-end/.env` está no `.gitignore`. Nunca coloque senhas no
`docker-compose.yml` nem em outro arquivo versionado: as do banco ficam no `.env`
da raiz, e as do e-mail, no `Back-end/.env`. Esse arquivo chega ao container só pelo
`env_file` do `docker-compose.yml`: o `Back-end/.dockerignore` o deixa fora da imagem
(junto com os caches do Python), então ele não vai junto se a imagem for copiada ou
publicada.

### Rodando o pipeline de dados

```bash
docker compose run --rm pipeline python -m src.run --ano 2024 --regiao NORTE
```

Na primeira execução, o script baixa cerca de 200 MB da RAIS e leva alguns minutos.
Regiões disponíveis: `NORTE`, `NORDESTE`, `CENTRO_OESTE`, `SUL`, `SP` e `MG_ES_RJ`.
Os arquivos de SP e do Sudeste passam de 700 MB e precisam de mais memória no Docker.

Os dados da RAIS (`data/raw`, `data/interim` e `data/processed`) não entram na imagem
do pipeline (`Pipeline/.dockerignore`): o container os acessa pela pasta do projeto,
montada como volume. Por isso a imagem tem cerca de 1,25 GB, e não 3,5 GB.

Opções úteis:

- `--k 8`: número de clusters (`--k auto` escolhe pelo silhouette)
- `--sem-banco`: só gera os arquivos em `Pipeline/data/output/`
- `--incluir-adm-publica`: coloca a administração pública no índice de prioridade

### Testes automatizados (back-end)

Os testes usam pytest e o `TestClient` do FastAPI e cobrem validação de CNPJ, cadastro,
login, 2FA, recuperação de senha, rotas protegidas por token e o erro 500 sem detalhes
internos. Rodam dentro do container do backend, com os containers de pé:

```bash
docker compose up -d --build        # --build instala o pytest (está no requirements.txt)
docker compose exec backend pytest -v
```

Opções úteis: `pytest -q` (saída curta), `pytest tests/test_cnpj.py` (um arquivo) e
`pytest -k 2fa` (só os testes cujo nome tem "2fa").

Os testes usam o próprio banco de desenvolvimento, mas dentro de uma transação que é
descartada (rollback) no fim de cada teste: nenhum usuário ou empresa de teste fica no
banco. O que não volta é o contador de ids (AUTO_INCREMENT), então o próximo cadastro
real pode pular alguns números. Nenhum teste envia e-mail de verdade.

Os casos de teste do projeto (esperado, obtido e status de cada um, inclusive os que
dependem do navegador) estão em [docs/casos-de-teste.md](docs/casos-de-teste.md).

## Estrutura do repositório

```
WageGap-AI/
├── Back-end/
│   ├── database/init.sql     # tabelas e dados de exemplo
│   ├── tests/                # testes automatizados (pytest)
│   └── src/                  # API FastAPI
│       ├── main.py           # cria o app, CORS e tratamento de erros
│       ├── config.py         # conexão com o banco
│       ├── schemas.py        # formato dos dados recebidos (Pydantic)
│       ├── security.py       # hash de senha, token JWT, 2FA, e-mail e recuperação de senha
│       ├── cnpj.py           # validação do CNPJ
│       ├── exportacao.py     # CSV de "exportar meus dados"
│       ├── repositories/     # só SQL (usuarios, empresas, preferencias, dashboard)
│       └── routes/           # só HTTP (auth, conta, dashboard) e deps.py (exige o token)
├── Front-end/
│   ├── pages/                # login, cadastro, dashboard, termos
│   └── assets/
│       ├── css/
│       └── js/               # sessao.js (usuário e token), login.js e dashboard/
│                             # (protecao.js barra quem não está logado)
├── Pipeline/
│   ├── src/                  # extrair, limpar, clusters, explicar, diagnostico, carregar
│   └── data/output/          # resultados por ano e região
├── docs/
│   └── casos-de-teste.md     # casos de teste: esperado, obtido e status
└── docker-compose.yml
```

## Principais rotas da API

O login (ou o `verify-2fa`, com 2FA ligado) devolve um `token`. As rotas marcadas com 🔒
exigem o cabeçalho `Authorization: Bearer <token>` e respondem 401 sem ele ou com
token inválido ou vencido (validade em `JWT_EXP_MINUTES`, padrão 60). As rotas de
conta usam `/users/me`: o usuário vem do token, nunca de um id na URL. No `/docs`,
use o botão **Authorize** para colar o token.

| Rota | Descrição |
|---|---|
| `GET /api/kpis` 🔒 | Indicadores do recorte (aceita `uf`, `setor`, `ano`) |
| `GET /api/ranking` 🔒 | Nichos ordenados pelo índice de prioridade (aceita `uf`, `setor`, `ano`) |
| `GET /api/filtros` 🔒 | UFs, setores e anos disponíveis no banco |
| `GET /api/clusters` 🔒 | Perfis com disparidade bruta e ajustada |
| `GET /api/shap` 🔒 | Peso dos fatores e disparidade bruta x ajustada (`?cluster=id` para um perfil) |
| `GET`/`PUT /api/users/me/preferences` 🔒 | Preferências do usuário logado |
| `PUT /api/users/me/password` 🔒 | Troca a senha (pede a senha atual) |
| `GET /api/users/me/export` 🔒 | CSV com os dados do usuário logado |
| `DELETE /api/users/me` 🔒 | Exclui a conta (pede a senha) |
| `POST /api/auth/signup` | Cadastro com nome, e-mail, senha, razão social e CNPJ (409 se o CNPJ já tiver conta) |
| `POST /api/auth/login` | Login: devolve `user` e `token` (com 2FA, devolve `requires_2fa` e o token sai em `/api/auth/verify-2fa`) |
| `POST /api/auth/forgot-password` | Envia o link de recuperação de senha (resposta igual exista o e-mail ou não) |
| `POST /api/auth/reset-password` | Troca a senha com o token do link (vale 30 minutos e uma única vez) |

A lista completa está em http://localhost:8000/docs.

## Fontes de dados

- [Microdados RAIS e CAGED, Ministério do Trabalho e Emprego](https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/microdados-rais-e-caged)
  (FTP: `ftp://ftp.mtps.gov.br/pdet/microdados/RAIS/`)
- [API de localidades do IBGE](https://servicodados.ibge.gov.br/api/docs/localidades), para os nomes dos municípios
- Classificação CNAE 2.0 (IBGE/CONCLA), para os setores

Os microdados da RAIS são públicos e não identificam os trabalhadores.

## Limitações

- A RAIS cobre só o mercado formal.
- A disparidade ajustada mede o que sobra comparando perfis iguais. Ela não prova
  discriminação, porque há fatores que a RAIS não registra.
- Os pesos do índice de prioridade (desigualdade 40%, qualificação 35%, escala 25%)
  são uma escolha de política pública e podem ser ajustados em
  `Pipeline/src/diagnostico.py`.
- Por enquanto, só a região Norte foi processada.
- O token de sessão não pode ser revogado antes de vencer: sair da conta apaga o
  token do navegador, mas uma cópia dele continua válida até expirar.
- O token fica no `localStorage` do navegador, o que o deixa exposto se algum dia
  houver uma falha de XSS no front-end. Cookies `HttpOnly` seriam mais seguros, mas
  exigem mudanças na API e no CORS.
- O código do 2FA vale 5 minutos, fica só na memória da API (some se ela reiniciar) e
  ainda não há limite de tentativas de digitação.
- O CNPJ é conferido só pelos dígitos verificadores, sem consulta à Receita, e cada
  empresa tem um único usuário (ainda não há convites para colegas).

## Licença

[MIT](LICENSE)
