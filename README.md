# Aletheia — Sebo

*Livros, discos e memórias*

Trabalho final da disciplina de **Sistemas Distribuídos**.

---

## 1. Apresentação

**Aletheia — Sebo** é a plataforma digital de um sebo virtual para compra e troca de livros usados, livros novos, obras de autores independentes, discos de vinil, CDs e DVDs.

O nome vem do grego *ἀλήθεια* (*a-lḗthē*), "não esquecimento": os livros, discos e filmes não ficam esquecidos na estante e continuam suas histórias com novos donos.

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
    N --> US[usuarios]
    N --> C[catalogo<br/>3 réplicas]
    N --> P[pedidos]
    N --> T[trocas]
    N -->|WebSocket| NO[notificacoes]
    US & C & P & T --> DB[(MySQL)]
    C & P & US --> R[(Redis)]
    P & T & C --> MQ[[RabbitMQ]]
    MQ --> NO
    MQ --> E[email] --> M[Mailpit]
```

**Regra de dados:** o que é rápido e temporário fica no Redis; o que é permanente e oficial fica no MySQL; a sessão do usuário fica no token JWT, para que os servidores não guardem estado.

### Estrutura de pastas

```
aletheia-sebo/
├── docker-compose.yml     # Sobe todo o ambiente
├── .env.example           # Modelo de configuração (copiar para .env)
├── nginx/
│   └── local/             # Configuração HTTP para rodar no computador
├── frontend/              # HTML, CSS e JavaScript do site
└── README.md
```

### Serviços

| Container | Função no projeto |
|---|---|
| `nginx` | Recebe todas as requisições na porta 80, entrega o front-end e distribui as chamadas da API entre os microserviços e réplicas |
| `mysql` | Banco de dados oficial, com os dados permanentes |
| `redis` | Cache de consultas e estado temporário compartilhado entre os servidores (carrinho, reservas, locks) |
| `rabbitmq` | Fila de mensagens para os eventos entre os microserviços |

Os serviços se comunicam pela rede interna do Docker usando o nome do container (`mysql`, `redis`, `rabbitmq`). MySQL e Redis não publicam portas no host: são acessíveis somente pelos outros containers. O painel do RabbitMQ é publicado apenas no host local (`127.0.0.1`), nunca na internet.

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
| http://localhost:15672 | Painel do RabbitMQ (usuário e senha do `.env`) |

Comandos úteis:

```bash
docker compose logs -f nginx   # acompanhar os logs de um serviço
docker compose down            # parar o ambiente (os dados ficam salvos)
docker compose down -v         # parar e apagar os dados do banco e das filas
```

### 6.2. Deploy na AWS

Em desenvolvimento.
