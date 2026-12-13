# Aletheia — Sebo

*Livros, discos e memórias*

Trabalho final da disciplina de **Sistemas Distribuídos**.

---

## 1. Apresentação

**Aletheia — Sebo** é a plataforma digital de um sebo virtual para compra e troca de livros usados, livros novos, obras de autores independentes, discos de vinil, CDs e DVDs.

### O nome

O nome Aletheia tem origem na língua grega antiga e significa “verdade”. Na filosofia, especialmente nos pensamentos de Martin Heidegger, também está associado à ideia de desvelamento, ou seja, revelar aquilo que estava oculto. Essa ideia representa a essência do nosso sebo virtual: dar uma nova oportunidade a livros e objetos culturais que, muitas vezes, ficam esquecidos nas estantes. Assim como algo que estava escondido pode ser descoberto, cada livro pode encontrar um novo leitor e iniciar uma nova história. O nome simboliza, portanto, a descoberta, a valorização da cultura e a circulação de conhecimento, conectando histórias, pessoas e experiências por meio da literatura, da música e da arte.

## 2. Finalidade

Oferecer um espaço digital onde itens culturais usados e novos possam circular entre leitores, por compra ou troca com o sebo, e ao mesmo tempo aplicar na prática os conceitos de sistemas distribuídos: vários servidores com balanceamento de carga, tolerância a falhas, cache distribuído, controle de concorrência, troca de mensagens e comunicação em tempo real.

## 3. Funcionalidades

Previstas para o sistema:

- Catálogo por categorias, com pesquisa e filtros (título, autor, gênero, artista, categoria, preço, estado de conservação)
- Página de detalhes do produto, com fotos, estado, selos e a "história do exemplar"
- Carrinho com reserva temporária dos exemplares e compra com pagamento simulado
- Troca de livros entre o usuário e o sebo, com crédito na loja
- Lista de desejos com aviso em tempo real quando o item chega
- Área do usuário: pedidos, trocas, crédito, endereços e notificações
- Painel administrativo: produtos, pedidos, trocas e usuários, com vários administradores
- Página "Status do sistema" com o estado das réplicas, do cache e das filas

## 4. Arquitetura

Arquitetura de microserviços. Todo acesso passa pelo Nginx, que serve o front-end e encaminha as chamadas `/api/...` para os serviços.

```mermaid
flowchart LR
    U[Navegador] -->|HTTP / HTTPS| N[Nginx<br/>gateway e balanceador]
    N --> F[Front-end estático]
    N --> S
    N -->|WebSocket| NO[notificacoes]
    subgraph S[Microserviços]
        US[usuarios]
        C[catalogo ×3]
        P[pedidos]
        T[trocas]
    end
    S --> DB[(MySQL)]
    S --> R[(Redis)]
    S -->|eventos| MQ[[RabbitMQ]]
    MQ --> NO
    MQ --> E[email] --> M[Mailpit]
```

**Regra de dados:** o que é rápido e temporário fica no Redis; o que é permanente e oficial fica no MySQL; a sessão do usuário fica no token JWT, para que os servidores não guardem estado.

### Estrutura de pastas

```
aletheia-sebo/
├── docker-compose.yml        # Definição de todos os containers
├── .env.example              # Modelo das variáveis de ambiente
├── nginx/
│   └── local/                # Configuração HTTP do ambiente local
├── mysql/
│   └── init/                 # Tabelas e acervo inicial, criados com o banco
├── services/
│   └── catalogo/             # Microserviço de catálogo (FastAPI)
│       ├── Dockerfile
│       ├── requirements.txt
│       └── app/
│           ├── main.py       # Aplicação e cabeçalhos X-Servidor / X-Tempo-Resposta
│           ├── rotas.py      # Endpoints da API
│           ├── cache.py      # Cache-aside no Redis
│           ├── banco.py      # Conexão com o MySQL
│           ├── modelos.py    # Tabelas
│           ├── esquemas.py   # Formatos de entrada e saída
│           └── config.py     # Variáveis de ambiente
├── frontend/                 # HTML, CSS e JavaScript do site
└── README.md
```

### Serviços

| Container | Função no projeto |
|---|---|
| `nginx` | Recebe todas as requisições na porta 80, entrega o front-end e distribui as chamadas da API entre os microserviços e réplicas |
| `catalogo-1`, `catalogo-2`, `catalogo-3` | Três réplicas idênticas do serviço de catálogo: produtos, busca e filtros |
| `mysql` | Banco de dados oficial, com os dados permanentes |
| `redis` | Cache de consultas e estado temporário compartilhado entre os servidores (carrinho, reservas, locks) |
| `rabbitmq` | Fila de mensagens para os eventos entre os microserviços |

Os serviços se comunicam pela rede interna do Docker usando o nome do container (`mysql`, `redis`, `rabbitmq`). MySQL e Redis não publicam portas no host: são acessíveis somente pelos outros containers. O painel do RabbitMQ é publicado apenas no host local (`127.0.0.1`), nunca na internet.

### Réplicas e balanceamento de carga

O serviço de catálogo roda em três containers com o mesmo código. O Nginx agrupa as réplicas em um `upstream` e distribui as requisições entre elas em rodízio (*round-robin*). Para o usuário, existe um único endereço (`/api/catalogo/...`); a réplica que atende é escolhida de forma transparente.

```mermaid
flowchart LR
    U[Navegador] --> N[Nginx]
    N --> C1[catalogo-1]
    N --> C2[catalogo-2]
    N --> C3[catalogo-3]
    C1 & C2 & C3 --> R[(Redis)]
    C1 & C2 & C3 --> DB[(MySQL)]
```

- **Sem estado:** nenhuma réplica guarda dados na própria memória. Tudo fica no MySQL e no Redis, compartilhados, então qualquer réplica pode atender qualquer requisição.
- **Identificação:** cada resposta traz o cabeçalho `X-Servidor` com o nome da réplica que respondeu.
- **Tolerância a falhas:** se uma réplica não responde, o Nginx repassa a mesma requisição para a próxima (`proxy_next_upstream`) e deixa a réplica com falha fora do rodízio por 10 segundos. O Nginx resolve os nomes das réplicas pelo DNS interno do Docker a cada 5 segundos, por isso uma réplica parada não impede o Nginx de iniciar.

### Cache no Redis (cache-aside)

As consultas do catálogo (listas, buscas, filtros, detalhes de produto e gêneros) passam primeiro pelo Redis.

```mermaid
sequenceDiagram
    participant C as catalogo
    participant R as Redis
    participant DB as MySQL
    C->>R: consulta a chave
    alt encontrada (HIT)
        R-->>C: dados
    else não encontrada (MISS)
        R-->>C: vazio
        C->>DB: SELECT
        DB-->>C: dados
        C->>R: grava a chave com TTL
    end
```

- **Leitura:** em um *hit*, a resposta sai do Redis sem acessar o MySQL. Em um *miss*, o resultado vem do MySQL e é gravado no Redis com tempo de vida (`CACHE_TTL`, padrão 300 s).
- **Escrita:** ao criar, alterar ou remover um produto, o serviço grava no MySQL e invalida o cache. As chaves de busca incluem um número de versão (`catalogo:versao`); cada alteração incrementa a versão, e as chaves antigas deixam de ser usadas e expiram sozinhas.
- **Cache compartilhado:** um resultado gravado por uma réplica é aproveitado pelas outras.
- **Falha do Redis:** se o Redis cair, o catálogo continua respondendo direto do MySQL. Após uma falha, o Redis deixa de ser consultado por 5 segundos, para que as requisições não fiquem esperando o tempo limite de conexão.
- **Indicadores:** o cabeçalho `X-Cache` informa a origem da resposta (`HIT` = Redis, `MISS` = MySQL) e `X-Tempo-Resposta` informa o tempo de processamento. O endpoint `/api/catalogo/cache/estatisticas` mostra o número de chaves, acertos, faltas e a taxa de acerto.

### API do catálogo

Documentação interativa (Swagger): `http://localhost/api/catalogo/docs`

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/catalogo/produtos` | Lista paginada com busca e filtros |
| GET | `/api/catalogo/produtos/{id}` | Detalhes de um produto |
| GET | `/api/catalogo/generos` | Gêneros existentes no acervo |
| POST | `/api/catalogo/produtos` | Cadastro de produto |
| PUT | `/api/catalogo/produtos/{id}` | Alteração de produto |
| DELETE | `/api/catalogo/produtos/{id}` | Remoção de produto |
| GET | `/api/catalogo/cache/estatisticas` | Estatísticas do cache |
| GET | `/api/catalogo/saude` | Estado da réplica, do MySQL e do Redis |

Filtros de `/produtos`: `busca` (título ou autor/artista), `tipo` (`livro_novo`, `livro_usado`, `independente`, `vinil`, `cd`, `dvd`), `genero`, `estado` (`novo`, `muito_bom`, `bom`, `regular`), `selo`, `preco_min`, `preco_max`, `disponivel_troca`, `incluir_esgotados`, `ordem` (`recentes`, `menor_preco`, `maior_preco`), `pagina` e `por_pagina`. Os filtros `tipo`, `estado` e `selo` aceitam vários valores (ex.: `?tipo=vinil&tipo=cd`).

Um exemplar único tem estoque 0 ou 1; um item com estoque tem a quantidade disponível. Itens com estoque 0 não aparecem na lista, a não ser com `incluir_esgotados=true`.

## 5. Tecnologias

| Tecnologia | Uso no projeto |
|---|---|
| Python + FastAPI | Microserviços da API, com documentação automática (Swagger) em `/docs` |
| Nginx | API Gateway, balanceador de carga, servidor do front-end e HTTPS |
| MySQL | Banco de dados principal |
| Redis | Cache e estado compartilhado temporário |
| RabbitMQ | Eventos assíncronos entre os microserviços |
| WebSockets | Notificações em tempo real no navegador |
| JWT | Autenticação sem sessão no servidor |
| Docker + Docker Compose | Execução de todo o ambiente com um comando |
| HTML, CSS, JavaScript e Bootstrap | Front-end |
| AWS (EC2) | Hospedagem para a apresentação |

## 6. Instruções de Deploy

### 6.1. Execução local

Requisitos: Docker e Docker Compose.

O arquivo `.env.example` lista as variáveis de ambiente usadas pelo sistema. A partir dele é criado o `.env`, com as senhas definitivas, que não é versionado.

```bash
cp .env.example .env
docker compose up -d
docker compose ps
```

Endereços:

| Endereço | O que é |
|---|---|
| http://localhost | Site |
| http://localhost/saude | Verificação do Nginx (responde `ok`) |
| http://localhost/api/catalogo/docs | Documentação da API do catálogo |
| http://localhost:15672 | Painel do RabbitMQ (usuário e senha do `.env`) |

Comandos úteis:

```bash
docker compose logs -f nginx   # logs de um serviço em tempo real
docker compose down            # encerra o ambiente; os dados permanecem nos volumes
docker compose down -v         # encerra o ambiente e remove os dados do banco e das filas
docker compose up -d --build   # reconstrói as imagens após mudanças no código
```

Os scripts de `mysql/init/` são executados pelo MySQL somente quando o volume de dados é criado. Alterações nesses scripts passam a valer após `docker compose down -v`.

Verificação do balanceamento e do cache:

```bash
# Réplica que respondeu (alterna entre catalogo-1, 2 e 3) e origem dos dados
curl -s -o /dev/null -D - http://localhost/api/catalogo/produtos | grep -iE "x-servidor|x-cache|x-tempo"

# Queda de uma réplica: as requisições seguem nas outras duas
docker compose stop catalogo-2
docker compose start catalogo-2
```

### 6.2. Deploy na AWS

Em desenvolvimento.
