# Aletheia — Sebo

*Livros, discos e memórias*

Trabalho final da disciplina de **Sistemas Distribuídos**.

---

## 1. Apresentação

**Aletheia — Sebo** é a plataforma digital de um sebo virtual para compra e troca de livros usados, livros novos, obras de autores independentes, discos de vinil, CDs e DVDs.

O leitor navega pelo acervo sem precisar de conta, monta o carrinho e, ao finalizar a compra, tem os exemplares reservados enquanto paga. Também pode oferecer ao sebo um livro que já leu, em troca de outro livro do acervo ou de crédito na loja, e marcar na lista de desejos os itens que procura, para ser avisado quando chegarem. Os administradores cuidam do acervo, dos pedidos e das trocas por um painel próprio.

### Objetivos

- Dar continuidade à vida de livros, discos e filmes, para que saiam das estantes onde ficariam guardados e cheguem a novos leitores e ouvintes.
- Reunir num só lugar itens culturais novos e usados, incluindo obras de autores independentes, que têm pouco espaço nas grandes lojas.
- Permitir a troca de livros com o sebo, com crédito na loja, para que o leitor renove a estante sem precisar apenas comprar.
- Aplicar na prática os conceitos da disciplina de Sistemas Distribuídos num sistema completo, funcional e publicado na internet.

### Justificativa

A ideia nasceu do interesse pela literatura, pela música e pela preservação desses objetos. Muitos livros, discos de vinil, CDs e DVDs ficam parados em casa depois de lidos ou ouvidos, enquanto outras pessoas procuram exatamente esses títulos, às vezes edições que já saíram de catálogo e só existem em segunda mão. Os sebos físicos fazem essa ponte, mas são poucos e atendem só quem está perto deles.

Um sebo virtual amplia esse alcance: o acervo fica disponível de qualquer lugar, a troca dá uma saída para os livros que o leitor já não usa, e a lista de desejos aproxima quem procura um título de quem acaba de entregá-lo ao sebo. Reaproveitar o que já existe também tem um lado sustentável, porque prolonga a vida de objetos que seriam descartados.

O tema também é adequado para a disciplina. Um sebo tem problemas típicos de sistemas distribuídos: um exemplar único (um livro usado, um vinil raro) não pode ser vendido para duas pessoas que clicam em "Comprar" ao mesmo tempo; o catálogo é muito consultado e pouco alterado, o que favorece o cache; e pedidos, trocas e avisos envolvem vários serviços que precisam se comunicar sem depender uns dos outros estarem no ar.

### O nome

O nome Aletheia tem origem na língua grega antiga e significa “verdade”. Na filosofia, especialmente nos pensamentos de Martin Heidegger, também está associado à ideia de desvelamento, ou seja, revelar aquilo que estava oculto. Essa ideia representa a essência do nosso sebo virtual: dar uma nova oportunidade a livros e objetos culturais que, muitas vezes, ficam esquecidos nas estantes. Assim como algo que estava escondido pode ser descoberto, cada livro pode encontrar um novo leitor e iniciar uma nova história. O nome simboliza, portanto, a descoberta, a valorização da cultura e a circulação de conhecimento, conectando histórias, pessoas e experiências por meio da literatura, da música e da arte.

## 2. Finalidade

Projeto desenvolvido como **trabalho final da disciplina de Sistemas Distribuídos** do curso de **Sistemas de Informação** do IFNMG — Campus Januária.

- **Repositório oficial da disciplina:** [github.com/adrianoifnmg/SistemasDistribuidos](https://github.com/adrianoifnmg/SistemasDistribuidos)
- **Professor orientador:** Adriano Antunes Prates — [github.com/adrianoifnmg](https://github.com/adrianoifnmg)

### Conceitos de Sistemas Distribuídos aplicados

| Conceito | Onde aparece no projeto |
|---|---|
| Arquitetura cliente-servidor | O navegador (cliente) consome a API REST e recebe o front-end do servidor Nginx |
| Microserviços e distribuição de responsabilidades | Cada parte do sistema (usuários, catálogo, pedidos, trocas, lista de desejos, notificações, e-mail, painel) é um serviço separado, em seu próprio container |
| API Gateway | O Nginx é a única entrada do sistema e encaminha cada rota `/api/...` ao serviço certo |
| Escalabilidade horizontal e balanceamento de carga | Três réplicas do catálogo e duas de pedidos atrás do Nginx; o cabeçalho `X-Servidor` mostra qual réplica respondeu |
| Servidores sem estado (stateless) | A sessão fica no token JWT e o carrinho no Redis, então qualquer réplica atende qualquer usuário |
| Transparência de localização e de replicação | O usuário acessa um só endereço e não percebe qual servidor respondeu nem quantas réplicas existem |
| Tolerância a falhas | Uma réplica pode cair e o site continua no ar; com o Redis fora, o catálogo responde direto do MySQL; com o RabbitMQ ou o serviço de e-mail fora, os eventos e as mensagens aguardam e são entregues depois |
| Concorrência e exclusão mútua | Exemplar único reservado com lock no Redis (scripts Lua atômicos) e baixa de estoque com `UPDATE` condicional dentro de uma transação no MySQL; dois administradores decidindo a mesma troca ao mesmo tempo: só a primeira decisão vale |
| Cache distribuído | Catálogo em cache no Redis (cache-aside, com TTL e invalidação), compartilhado pelas três réplicas |
| Comunicação entre processos e troca de mensagens | Eventos publicados no RabbitMQ (exchange `topic`, filas duráveis, confirmação de publicação e de consumo) |
| Comunicação assíncrona e consistência | *Transactional outbox*: o evento é gravado na mesma transação dos dados e publicado depois; consumidores com deduplicação, para que um evento repetido não gere aviso ou e-mail em dobro |
| Publicação e assinatura (vários consumidores) | Um mesmo evento (por exemplo, "pedido enviado") é consumido pelo serviço de notificações e pelo de e-mail |
| Comunicação em tempo real | WebSocket entre o navegador e o serviço de notificações |
| Programação assíncrona e paralelismo | Serviços em FastAPI com `async`/`await`; o painel consulta todas as réplicas em paralelo para montar o status do sistema |
| Monitoramento | Página "Status do sistema" com réplicas no ar, cache, filas e consumidores |

## 3. Funcionalidades


- Catálogo por categorias, com pesquisa e filtros (título, autor, gênero, artista, categoria, preço, estado de conservação)
- Página de detalhes do produto, com fotos, estado, selos e a "história do exemplar"
- Carrinho com reserva temporária dos exemplares e compra com pagamento simulado
- Entrega simulada pelos Correios: código de rastreio, previsão de entrega, aviso de entrega e "Recebi meu pedido"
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
        DE[desejos]
    end
    S --> DB[(MySQL)]
    S --> R[(Redis)]
    S -->|eventos| MQ[[RabbitMQ]]
    MQ --> NO
    MQ --> E[email] --> M[Mailpit]
```

**Regra de dados:** o que é rápido e temporário fica no Redis; o que é permanente e oficial fica no MySQL; a sessão do usuário fica no token JWT, para que os servidores não guardem estado.

### Por que microserviços

O sistema foi dividido em serviços pequenos, cada um responsável por uma parte do negócio, porque essas partes têm necessidades diferentes:

- **Escalar só o que precisa:** o catálogo é a parte mais acessada (todo visitante consulta o acervo), por isso roda em três réplicas; pedidos rodam em duas, para mostrar o controle de concorrência entre servidores; os demais rodam em uma.
- **Falhas isoladas:** se o serviço de e-mail ou o de notificações cair, a compra e a troca continuam funcionando, e as mensagens esperam na fila. Uma réplica do catálogo fora do ar não derruba o site.
- **Responsabilidades separadas:** cada serviço tem seu código, suas rotas e sua documentação (Swagger), o que facilita entender, testar e alterar uma parte sem mexer nas outras.
- **Comunicação desacoplada:** quem gera um acontecimento (um pedido enviado, uma troca aceita) apenas publica o evento no RabbitMQ; quem precisa reagir (notificações, e-mail, lista de desejos) consome da sua fila, sem que os serviços precisem se conhecer.

Como os serviços se comunicam:

| Caminho | Como funciona |
|---|---|
| Navegador → serviços | REST (JSON) pelo Nginx, sempre em `/api/<serviço>/...` |
| Navegador ← notificações | WebSocket em `/api/notificacoes/ws` |
| Serviço → serviço | Eventos no RabbitMQ; nenhum serviço chama outro diretamente |
| Autenticação | O serviço de usuários emite o token JWT; os demais conferem a assinatura localmente, sem consultar o serviço de usuários |
| Dados | MySQL como fonte oficial; Redis para cache, carrinho, reservas e locks |

A função de cada container está na tabela [Serviços](#serviços), e o funcionamento de cada parte (réplicas, cache, autenticação, carrinho, trocas, eventos, notificações, lista de desejos, painel) é detalhado nas seções seguintes.

### Estrutura de pastas

```
aletheia-sebo/
├── docker-compose.yml        # Definição de todos os containers
├── docker-compose.aws.yml    # Ajustes do servidor da AWS (HTTPS e memória do MySQL)
├── .env.example              # Modelo das variáveis de ambiente
├── nginx/
│   ├── local/                # Configuração HTTP do ambiente local
│   └── aws/                  # Configuração HTTPS do servidor da AWS
├── mysql/
│   └── init/                 # Tabelas e acervo inicial, criados com o banco
├── services/
│   ├── catalogo/             # Microserviço de catálogo (FastAPI)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── main.py       # Aplicação e cabeçalhos X-Servidor / X-Tempo-Resposta
│   │       ├── rotas.py      # Endpoints da API
│   │       ├── cache.py      # Cache-aside no Redis
│   │       ├── fotos.py      # Recebimento das fotos dos produtos
│   │       ├── autenticacao.py # Verificação do token JWT
│   │       ├── banco.py      # Conexão com o MySQL
│   │       ├── modelos.py    # Tabelas
│   │       ├── esquemas.py   # Formatos de entrada e saída
│   │       └── config.py     # Variáveis de ambiente
│   ├── usuarios/             # Microserviço de usuários (FastAPI)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── main.py       # Aplicação e criação do administrador inicial
│   │       ├── rotas.py      # Endpoints da API
│   │       ├── seguranca.py  # Senhas (bcrypt) e tokens JWT
│   │       ├── redis_cliente.py # Códigos de redefinição de senha no Redis
│   │       ├── banco.py      # Conexão com o MySQL
│   │       ├── modelos.py    # Tabelas
│   │       ├── esquemas.py   # Formatos de entrada e saída
│   │       └── config.py     # Variáveis de ambiente
│   ├── pedidos/              # Microserviço de pedidos (FastAPI)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── main.py       # Aplicação e cabeçalhos X-Servidor / X-Tempo-Resposta
│   │       ├── rotas.py      # Endpoints da API
│   │       ├── carrinho.py   # Regras do carrinho e situação de cada item
│   │       ├── compra.py     # Finalização da compra, crédito e status do pedido
│   │       ├── redis_cliente.py # Carrinho e reservas (scripts Lua) no Redis
│   │       ├── frete.py      # Tabela de frete por região
│   │       ├── entrega.py    # Entrega simulada: código de rastreio, previsão e posições
│   │       ├── correios.py   # Correios simulados: saída para entrega e entrega no dia da previsão
│   │       ├── autenticacao.py # Verificação do token JWT
│   │       ├── banco.py      # Conexão com o MySQL
│   │       ├── modelos.py    # Tabelas
│   │       ├── esquemas.py   # Formatos de entrada e saída
│   │       └── config.py     # Variáveis de ambiente
│   ├── trocas/               # Microserviço de trocas (FastAPI)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── main.py       # Aplicação e início do retransmissor de eventos
│   │       ├── rotas.py      # Endpoints da API
│   │       ├── regras.py     # Proposta, negociação, recebimento e crédito
│   │       ├── eventos.py    # Outbox e publicação no RabbitMQ
│   │       ├── fotos.py      # Recebimento das fotos dos livros
│   │       ├── redis_cliente.py # Reserva do livro escolhido na troca
│   │       ├── frete.py      # Tabela de frete por região
│   │       ├── autenticacao.py # Verificação do token JWT
│   │       ├── banco.py      # Conexão com o MySQL
│   │       ├── modelos.py    # Tabelas
│   │       ├── esquemas.py   # Formatos de entrada e saída
│   │       └── config.py     # Variáveis de ambiente
│   ├── desejos/              # Microserviço de lista de desejos (FastAPI)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── main.py       # Aplicação e início do consumidor da fila
│   │       ├── rotas.py      # Endpoints da API
│   │       ├── processamento.py # Busca de interessados e geração dos avisos
│   │       ├── consumidor.py # Consumo da fila no RabbitMQ, com reconexão
│   │       ├── autenticacao.py # Verificação do token JWT
│   │       ├── banco.py      # Conexão com o MySQL
│   │       ├── modelos.py    # Tabelas
│   │       ├── esquemas.py   # Formatos de entrada e saída
│   │       └── config.py     # Variáveis de ambiente
│   ├── painel/               # Microserviço do painel administrativo (FastAPI)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── main.py       # Aplicação
│   │       ├── rotas.py      # Visão geral e status do sistema
│   │       ├── verificacao.py # Consulta às réplicas, ao Redis, ao MySQL e ao RabbitMQ
│   │       ├── autenticacao.py # Verificação do token JWT
│   │       ├── banco.py      # Conexão com o MySQL
│   │       ├── modelos.py    # Tabelas consultadas
│   │       └── config.py     # Variáveis de ambiente
│   ├── notificacoes/         # Microserviço de notificações (FastAPI + WebSocket)
│   │   ├── Dockerfile
│   │   ├── requirements.txt
│   │   └── app/
│   │       ├── main.py       # Aplicação e início do consumidor da fila
│   │       ├── rotas.py      # WebSocket e histórico de notificações
│   │       ├── consumidor.py # Consumo da fila no RabbitMQ, com reconexão
│   │       ├── processamento.py # Gravação do histórico e envio em tempo real
│   │       ├── textos.py     # Texto de cada notificação
│   │       ├── conexoes.py   # Conexões WebSocket abertas, por usuário
│   │       ├── autenticacao.py # Verificação do token JWT
│   │       ├── banco.py      # Conexão com o MySQL
│   │       ├── modelos.py    # Tabelas
│   │       ├── esquemas.py   # Formatos de saída
│   │       └── config.py     # Variáveis de ambiente
│   └── email/                # Microserviço de e-mail (FastAPI + SMTP)
│       ├── Dockerfile
│       ├── requirements.txt
│       └── app/
│           ├── main.py       # Aplicação e início do consumidor da fila
│           ├── rotas.py      # Estado e estatísticas dos envios
│           ├── consumidor.py # Consumo da fila no RabbitMQ, com reconexão
│           ├── processamento.py # Deduplicação, montagem e envio
│           ├── textos.py     # Conteúdo dos e-mails (texto e HTML)
│           ├── envio.py      # Envio por SMTP
│           ├── redis_cliente.py # Leitura do código de redefinição de senha
│           ├── banco.py      # Conexão com o MySQL
│           ├── modelos.py    # Tabelas
│           └── config.py     # Variáveis de ambiente
├── frontend/                 # HTML, CSS e JavaScript do site
│   ├── index.html            # Início
│   ├── catalogo.html         # Acervo com filtros
│   ├── produto.html          # Detalhes do produto (?id=)
│   ├── carrinho.html         # Carrinho e checkout
│   ├── minha-conta.html      # Área do leitor (?aba=)
│   ├── trocas.html           # Como funciona e proposta de troca
│   ├── sobre.html            # Sobre nós
│   ├── redefinir-senha.html  # Nova senha pelo link do e-mail (?codigo=)
│   ├── css/site.css          # Tema do site sobre o Bootstrap
│   ├── js/
│   │   ├── api.js            # Chamadas à API REST e formatação
│   │   ├── tempo-real.js     # Conexão WebSocket, com reconexão automática
│   │   ├── config.js         # Dados da loja (Instagram, e-mail, cidade)
│   │   ├── site.js           # Cabeçalho, rodapé, login, carrinho do visitante, desejos e avisos
│   │   └── paginas/          # Código de cada página
│   ├── admin/                # Painel administrativo
│   │   ├── index.html        # Login e telas do painel
│   │   ├── status.html       # Página "Status do sistema"
│   │   ├── css/
│   │   └── js/
│   │       ├── painel.js     # Login, menu, avisos em tempo real
│   │       ├── status.js
│   │       └── secoes/       # Visão geral, produtos, pedidos, trocas, usuários
│   └── vendor/               # Bootstrap, Bootstrap Icons e fontes, servidos localmente
└── README.md
```

### Serviços

| Container | Função no projeto |
|---|---|
| `nginx` | Recebe todas as requisições na porta 80, entrega o front-end e distribui as chamadas da API entre os microserviços e réplicas |
| `catalogo-1`, `catalogo-2`, `catalogo-3` | Três réplicas idênticas do serviço de catálogo: produtos, busca e filtros |
| `usuarios` | Cadastro, login, perfil, redefinição de senha e contas de administrador; emite os tokens JWT |
| `pedidos-1`, `pedidos-2` | Duas réplicas do serviço de pedidos: carrinho, reservas, endereços, frete e compra |
| `trocas` | Propostas de troca, negociação, crédito na loja e publicação dos eventos no RabbitMQ |
| `desejos` | Lista de desejos dos leitores; consome a fila `desejos` (eventos de produto) e gera o aviso quando um item desejado chega |
| `painel` | Visão geral do dia e status de todo o sistema, para os administradores |
| `notificacoes` | Consome a fila `notificacoes`, guarda o histórico de cada usuário e entrega os avisos em tempo real pelo WebSocket |
| `email` | Consome a fila `email` e envia os e-mails aos clientes por SMTP |
| `mailpit` | Servidor de e-mail de teste: recebe os e-mails enviados e os exibe numa caixa de entrada web |
| `mysql` | Banco de dados oficial, com os dados permanentes |
| `redis` | Cache de consultas e estado temporário compartilhado entre os servidores (carrinho, reservas, locks, códigos de redefinição de senha) |
| `rabbitmq` | Fila de mensagens para os eventos entre os microserviços |

O volume `uploads` guarda as fotos: o serviço de trocas grava as fotos dos livros oferecidos (`/uploads/trocas/`), as réplicas do catálogo gravam as fotos dos produtos (`/uploads/produtos/`), e o Nginx entrega os arquivos.

Os serviços se comunicam pela rede interna do Docker usando o nome do container (`mysql`, `redis`, `rabbitmq`). MySQL e Redis não publicam portas no host: são acessíveis somente pelos outros containers. O painel do RabbitMQ e a caixa de entrada do Mailpit são publicados apenas no host local (`127.0.0.1`), nunca na internet.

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

### Autenticação (JWT)

O serviço `usuarios` confere o e-mail e a senha e devolve um **token JWT** assinado com o segredo `JWT_SEGREDO`. O navegador envia esse token no cabeçalho `Authorization: Bearer <token>` em cada requisição que exige login. Os outros serviços conferem a assinatura com o mesmo segredo, sem consultar o serviço de usuários e sem guardar sessão: qualquer réplica valida o token sozinha.

```mermaid
sequenceDiagram
    participant B as Navegador
    participant N as Nginx
    participant U as usuarios
    participant C as catalogo (qualquer réplica)
    B->>N: POST /api/usuarios/login (e-mail e senha)
    N->>U: repassa
    U->>U: confere o hash bcrypt no MySQL
    U-->>B: token JWT (id, nome, papel, validade)
    B->>N: POST /api/catalogo/produtos + Authorization: Bearer
    N->>C: repassa
    C->>C: confere a assinatura e o papel "admin"
    C-->>B: 201 Criado (ou 401 / 403)
```

- **Conteúdo do token:** id do usuário (`sub`), nome, papel (`cliente` ou `admin`), emissor (`iss`) e validade (`exp`). O token é assinado, não criptografado: não carrega senha nem dados sensíveis.
- **Validade:** `JWT_EXPIRACAO_HORAS` (padrão 24 horas). Depois disso, o login é pedido de novo.
- **Saída da conta:** o navegador descarta o token. Como nenhum servidor guarda sessão, um token copiado antes da saída continua válido até expirar.
- **Senhas:** guardadas apenas como hash **bcrypt**. Quando o e-mail não existe, o login executa a mesma verificação com um hash fictício, para que o tempo de resposta não revele quais contas existem.
- **Papéis:** o visitante navega sem login; o cliente compra, troca e usa a lista de desejos; o administrador acessa o painel. As rotas de escrita do catálogo exigem o papel `admin`.
- **Administrador inicial:** criado pelo serviço `usuarios` na primeira inicialização, com `ADMIN_NOME`, `ADMIN_EMAIL` e `ADMIN_SENHA` do `.env`. Não existe cadastro público de administrador: novos administradores são criados por um administrador, e a conta registra quem a criou (`criado_por`).
- **Esqueci minha senha:** gera um código aleatório guardado no Redis por 15 minutos (`usuarios:redefinicao:codigo:{codigo}`). Um novo pedido invalida o código anterior, e o código é lido e apagado na mesma operação (`GETDEL`), por isso vale uma única vez. O link chega por e-mail (ver [E-mails](#e-mails-mailpit)); a resposta é a mesma exista ou não a conta, para não revelar quais e-mails estão cadastrados.

### API de usuários

Documentação interativa (Swagger): `http://localhost/api/usuarios/docs`. O botão **Authorize** recebe o token devolvido pelo login.

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| POST | `/api/usuarios/cadastro` | público | Cria uma conta de cliente (nome, e-mail, senha) e devolve o token |
| POST | `/api/usuarios/login` | público | Devolve o token JWT |
| GET | `/api/usuarios/me` | login | Dados da conta |
| PUT | `/api/usuarios/me` | login | Altera o nome e devolve um token atualizado |
| PUT | `/api/usuarios/me/senha` | login | Troca a senha (exige a senha atual) |
| POST | `/api/usuarios/senha/esqueci` | público | Gera o código de redefinição |
| POST | `/api/usuarios/senha/redefinir` | público | Define a nova senha com o código |
| GET | `/api/usuarios/usuarios` | admin | Lista de contas, com busca e filtro por papel |
| POST | `/api/usuarios/usuarios/admins` | admin | Cria outra conta de administrador |
| GET | `/api/usuarios/saude` | público | Estado do serviço, do MySQL e do Redis |

Respostas de erro: `401` sem login ou com token inválido/expirado, `403` sem permissão de administrador, `409` e-mail já cadastrado, `422` dados inválidos (por exemplo, senha com menos de 8 caracteres).

### Carrinho, reservas e concorrência

O carrinho do usuário logado fica no Redis, e não na memória de uma réplica: qualquer uma das duas réplicas de pedidos atende qualquer usuário. O visitante monta o carrinho no navegador, sem reservar nada; depois do login, esse carrinho é enviado ao serviço (`/carrinho/sincronizar`) e os exemplares passam a ser reservados.

**Reserva do exemplar único (lock distribuído no Redis).** Um livro usado ou um vinil raro tem uma única unidade. Ao entrar no carrinho, o exemplar recebe a chave `reserva:produto:{id}`, com o id do usuário e tempo de vida de `RESERVA_TTL` (padrão 1 hora). Só um usuário consegue criar essa chave; para os outros, o item aparece como reservado. A verificação do dono e a criação ou renovação da chave rodam num script Lua, executado pelo Redis de forma atômica, por isso duas réplicas não conseguem reservar o mesmo exemplar ao mesmo tempo. Quando o prazo acaba, o Redis apaga a chave sozinho e o exemplar volta a ficar disponível.

```mermaid
sequenceDiagram
    participant A as Ana (pedidos-1)
    participant B as Bia (pedidos-2)
    participant R as Redis
    A->>R: reservar reserva:produto:9
    R-->>A: reservado (chave criada, expira em 1 h)
    B->>R: reservar reserva:produto:9
    R-->>B: recusado (chave pertence à Ana)
    Note over B: 409 — "Este exemplar está no carrinho de outro leitor."
```

**Compra (transação no MySQL).** Ao finalizar, o serviço confirma (ou retoma, se o prazo venceu e o exemplar continua livre) a reserva de cada exemplar e, numa única transação, baixa o estoque com um `UPDATE` condicional (`estoque = estoque - n` somente se `estoque >= n`). Se dois pedidos chegam juntos ao banco, o InnoDB executa um de cada vez: o segundo não encontra estoque, a transação dele é desfeita e o usuário recebe a lista dos itens indisponíveis. Assim nenhum item é vendido duas vezes, mesmo os itens com estoque, que não têm reserva.

```mermaid
flowchart TD
    I[Finalizar compra] --> L{Trava pedidos:checkout<br/>do usuário}
    L -- já existe --> X1[409: pedido em processamento]
    L -- criada --> R{Reservas dos exemplares<br/>são do usuário?}
    R -- não --> X2[409: itens indisponíveis]
    R -- sim --> T[Transação MySQL:<br/>UPDATE estoque condicional]
    T -- sem estoque --> X3[rollback + 409]
    T -- ok --> P{Pagamento simulado}
    P -- recusado --> X4[rollback + 402<br/>reservas mantidas]
    P -- aprovado --> C[commit do pedido]
    C --> F[libera reservas, esvazia carrinho,<br/>invalida o cache do catálogo]
```

- **Situação de cada item:** `reservado`, `aguardando_troca` (livro separado para uma troca aceita, liberado para compra depois que o sebo recebe o livro do usuário), `reserva_expirada` (continua no carrinho com o aviso "Reserva expirada. Confirme a disponibilidade."), `reservado_por_outro`, `vendido` ("Este exemplar acabou de encontrar um novo leitor."), `disponivel`, `estoque_insuficiente`, `esgotado` e `indisponivel`. O carrinho informa o horário em que as reservas vencem (`reserva_expira_em`) e a mensagem pronta para a tela (`aviso`).
- **Mesmo prazo para o carrinho todo:** cada item novo renova a reserva dos exemplares que já estavam no carrinho.
- **Clique duplo:** a chave `pedidos:checkout:{usuario}` (30 s) impede que o mesmo pedido seja processado duas vezes.
- **Cache do catálogo:** depois da compra, o serviço invalida as chaves do catálogo no Redis (`catalogo:versao` e `catalogo:produto:{id}`), e o estoque novo aparece na próxima consulta.
- **Nginx e POST:** se uma réplica de pedidos cai, o Nginx passa a usar a outra. Uma requisição POST só é repassada se não chegou à primeira réplica (falha de conexão), para que um pedido nunca seja processado duas vezes.
- **Redis fora do ar:** o carrinho e a compra ficam suspensos e a API responde `503`; o catálogo continua funcionando.

**Pagamento simulado.** Pix é sempre aprovado. Cartão de teste: números terminados em `0002` são recusados (`402`, com o estoque intacto e as reservas mantidas); os demais são aprovados. Do cartão, o pedido guarda apenas os quatro últimos dígitos.

**Frete.** Preço fixo por região, a partir da cidade do sebo (`SEBO_CIDADE` / `SEBO_UF`, Januária/MG): mesma cidade R$ 10,00, mesmo estado R$ 18,00, outros estados R$ 28,00. A comparação da cidade ignora acentos e maiúsculas. Não há integração com os Correios.

**Status do pedido:** Pago → Separando → Enviado → Saiu para entrega → Entregue. O administrador avança até "Saiu para entrega", fazendo o papel dos Correios na demonstração; "Entregue" é registrado pelos Correios (simulados) ou pelo cliente, e o painel só acompanha. Cada mudança fica em `pedidos_historico`, com quem alterou e quando. Se dois administradores alteram o mesmo pedido ao mesmo tempo, o `UPDATE` condicional (somente se o status ainda for o lido) aceita só o primeiro; o segundo recebe, por exemplo, "Este pedido já foi marcado como "Separando" por Maria."

**Entrega simulada.** Não há integração com os Correios: uma tarefa do serviço de pedidos faz o papel deles.

```mermaid
flowchart LR
    S[Separando] -->|admin| E[Enviado<br/>código + previsão]
    E -->|admin ou Correios: dia da previsão| SE[Saiu para entrega]
    SE -->|Correios| EN[Entregue]
    E -->|cliente: Recebi meu pedido| EN
    SE -->|cliente: Recebi meu pedido| EN
```

- **Envio:** ao marcar "Enviado", o pedido recebe um código de rastreio fictício no formato dos Correios (`AL` + 8 dígitos + dígito verificador + `BR`, por exemplo `AL150642583BR`) e uma previsão de entrega em dias úteis, conforme a região do destino: mesma cidade 2, mesmo estado 4, outros estados 8 (`PRAZO_MESMA_CIDADE`, `PRAZO_MESMO_ESTADO`, `PRAZO_OUTROS_ESTADOS`).
- **Correios simulados (`correios.py`):** a cada minuto, a tarefa confere os pedidos a caminho. No dia da previsão, o pedido sai para entrega a partir das 8h (`CORREIOS_HORA_SAIDA`) e é entregue a partir das 14h (`CORREIOS_HORA_ENTREGA`); com a previsão vencida, é entregue direto. A tarefa roda nas duas réplicas de pedidos; o `UPDATE` condicional garante que só uma registre cada mudança, sem eventos repetidos.
- **Recebi meu pedido:** o cliente pode confirmar a entrega antes dos Correios, em "Minha conta → Meus pedidos". O pedido guarda quem informou a entrega (`entrega_confirmada_por`: `correios` ou `cliente`). Se o cliente e os Correios registram ao mesmo tempo, vale só o primeiro; o outro recebe "Este pedido já foi marcado como "Entregue" pelos Correios."
- **Rastreio:** as posições (objeto postado na cidade do sebo, saiu para entrega e entregue na cidade do destino) são montadas a partir do histórico do pedido e aparecem em "Minha conta → Meus pedidos" e nos detalhes do pedido no painel.
- **Avisos:** só nos momentos importantes. "Enviado" leva o código e a previsão; "Saiu para entrega" avisa o cliente em tempo real e por e-mail; "Entregue" avisa o cliente e os administradores em tempo real, e o e-mail do cliente traz o comprovante de entrega (pedido, código, data, hora e recebedor).

### API de pedidos

Documentação interativa (Swagger): `http://localhost/api/pedidos/docs`

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| GET | `/api/pedidos/carrinho` | login | Itens, situação de cada um, subtotal e prazo da reserva |
| POST | `/api/pedidos/carrinho/itens` | login | Adiciona um item (`produto_id`, `quantidade`) e reserva o exemplar único |
| PUT | `/api/pedidos/carrinho/itens/{id}` | login | Altera a quantidade de um item com estoque |
| DELETE | `/api/pedidos/carrinho/itens/{id}` | login | Remove o item e libera a reserva |
| DELETE | `/api/pedidos/carrinho` | login | Esvazia o carrinho |
| POST | `/api/pedidos/carrinho/reservar` | login | Reserva de novo os exemplares com prazo vencido |
| POST | `/api/pedidos/carrinho/sincronizar` | login | Recebe o carrinho montado antes do login |
| GET | `/api/pedidos/enderecos` | login | Endereços salvos, com o frete de cada um |
| POST | `/api/pedidos/enderecos` | login | Novo endereço (destinatário, telefone, CEP, logradouro, número, complemento, bairro, cidade, UF) |
| PUT / DELETE | `/api/pedidos/enderecos/{id}` | login | Altera ou remove um endereço |
| GET | `/api/pedidos/frete?cidade=&uf=` | público | Frete de um destino |
| POST | `/api/pedidos/pedidos` | login | Finaliza a compra (`endereco_id`, `usar_credito` e `pagamento`) |
| GET | `/api/pedidos/pedidos` | login | Pedidos do usuário |
| GET | `/api/pedidos/pedidos/{id}` | login | Detalhes de um pedido, com o histórico de status, o código de rastreio, a previsão e as posições da entrega |
| POST | `/api/pedidos/pedidos/{id}/recebido` | login | "Recebi meu pedido": o cliente confirma a entrega de um pedido enviado |
| GET | `/api/pedidos/admin/pedidos?status=` | admin | Todos os pedidos, com filtro por status |
| PUT | `/api/pedidos/admin/pedidos/{id}/status` | admin | Avança o status (`separando`, `enviado`, `saiu_entrega`); a entrega é registrada pelos Correios simulados ou pelo cliente |
| GET | `/api/pedidos/saude` | público | Estado da réplica, do MySQL e do Redis |

**Crédito de troca no pedido:** com `usar_credito: true`, o saldo cobre o total ou parte dele, e o restante é cobrado no Pix ou no cartão. Quando o crédito cobre tudo, o pagamento é dispensado e o pedido fica com `metodo_pagamento` = `credito`. O saldo é descontado na mesma transação da baixa do estoque, com `UPDATE` condicional (`saldo >= valor`). O pedido informa `credito_usado` e `valor_pago`.

O endereço é pedido na primeira compra: com a lista de endereços vazia, o site pede um novo antes do pagamento. O pedido guarda uma cópia do endereço e dos dados de cada produto (título, preço), que continuam corretos mesmo se o endereço ou o produto mudarem depois. 
### Trocas e crédito na loja

A troca é sempre entre o usuário e o sebo, e só de livros. O usuário oferece um livro (título, autor, estado, selos, até 5 fotos e a história do exemplar) e escolhe o que quer receber: **crédito na loja** ou **um livro do acervo**. O frete do envio é calculado pela origem (endereço salvo) e é pago pelo usuário; quando o livro chega, o valor combinado do livro **mais esse frete** viram crédito.

```mermaid
stateDiagram-v2
    [*] --> enviada: usuário envia
    enviada --> cancelada: usuário cancela (antes de o sebo abrir)
    enviada --> em_analise: um admin abre
    em_analise --> aceita: admin aceita
    em_analise --> recusada: admin recusa
    em_analise --> contraproposta: admin contrapropõe
    contraproposta --> aceita: usuário aceita
    contraproposta --> recusada: usuário recusa
    contraproposta --> em_analise: usuário contrapropõe
    aceita --> recebida: admin marca como recebido (crédito liberado)
    aceita --> cancelada: admin cancela (livro não chegou)
    recebida --> concluida: crédito (na hora) ou compra do livro escolhido
```

- **Negociação:** o administrador e o usuário podem trocar contrapropostas quantas vezes quiserem, cada uma com mensagem e, se quiserem, novos termos (crédito ou livro do acervo, e valor). Tudo fica em `trocas_mensagens`, com quem fez e quando. Para aceitar, os termos precisam ter um valor de crédito.
- **Cancelamento:** o usuário cancela enquanto a proposta está "Enviada", ou seja, antes de um administrador abri-la. Depois disso, a proposta segue pela negociação.
- **Limite:** até 3 propostas abertas (enviada, em análise ou em contraproposta) por usuário.
- **Livro do acervo:** ao aceitar, o exemplar recebe a reserva `reserva:produto:{id}` **sem prazo**, em nome do usuário, e fica indisponível para os outros. Ele pode ficar no carrinho, mas a compra só é liberada depois que o sebo recebe o livro do usuário. Na compra, o crédito paga o livro e o frete até ele, e a troca fica "Concluída".
- **Crédito:** saldo em `creditos` e extrato em `creditos_movimentos` (entradas por troca, saídas em pedidos).
- **Vários administradores:** toda decisão é um `UPDATE` condicional (somente se o status ainda for o lido). Se dois administradores decidirem a mesma proposta ao mesmo tempo, só a primeira decisão vale; a segunda recebe "Esta proposta já foi avaliada por Maria."
- **Novo exemplar:** o livro recebido pode ser cadastrado no acervo como livro usado, com as fotos e a história enviadas pelo usuário.
- **Fotos:** JPG, PNG ou WebP, até 5 MB. O tipo é conferido pelo conteúdo do arquivo, e o nome é aleatório.

### Eventos no RabbitMQ (transactional outbox)

Cada decisão de troca e cada pedido geram um evento. O evento é gravado na tabela `eventos_saida` **na mesma transação** da alteração que o gerou; um retransmissor no serviço de trocas lê os eventos pendentes e publica no RabbitMQ, com confirmação do broker.

```mermaid
flowchart LR
    S[trocas / pedidos] -->|mesma transação| DB[(MySQL<br/>trocas + eventos_saida)]
    DB --> RT[retransmissor]
    RT -->|publica e marca| EX{{exchange<br/>aletheia.eventos}}
    EX --> Q1[[fila notificacoes]]
    EX --> Q2[[fila email]]
```

- **RabbitMQ fora do ar:** a decisão é gravada normalmente e o evento aguarda no MySQL; quando o RabbitMQ volta, o retransmissor publica tudo, em ordem. Nenhum evento é publicado para uma alteração que foi desfeita.
- **Filas duráveis:** `notificacoes` e `email` guardam as mensagens (persistentes) até serem consumidas, mesmo que o consumidor esteja parado.
- **Pelo menos uma vez:** cada mensagem leva o id do evento (`message_id`), e os consumidores ignoram uma repetição (ver abaixo).
- **Roteamento:** exchange do tipo *topic*; a chave é o tipo do evento. As filas `notificacoes` e `email` recebem `troca.#`, `credito.#`, `pedido.#` e `desejo.#`; a fila `email` recebe também `usuario.#`; a fila `desejos` recebe `produto.#`.
- **Outros serviços:** os serviços de catálogo, pedidos, usuários e lista de desejos gravam os seus eventos na mesma tabela `eventos_saida`, e o retransmissor publica todos.

| Evento | Quando |
|---|---|
| `troca.enviada` | Nova proposta |
| `troca.em_analise` | Um administrador abriu a proposta |
| `troca.contraproposta` / `troca.contraproposta_usuario` | Contraproposta do sebo / do usuário |
| `troca.aceita`, `troca.recusada`, `troca.cancelada` | Decisão sobre a proposta |
| `troca.recebida`, `credito.liberado` | O livro chegou e o crédito foi liberado |
| `troca.concluida` | Troca encerrada |
| `pedido.criado`, `pedido.status` | Compra finalizada e mudança de status (separando, enviado com código e previsão) |
| `pedido.saiu_entrega` | O pedido saiu para entrega |
| `pedido.entregue` | Pedido entregue, com o comprovante; um evento para o cliente e outro para os administradores |
| `produto.cadastrado` | Produto cadastrado no acervo (pelo catálogo ou a partir de uma troca) |
| `produto.disponivel` | Produto esgotado voltou a ter estoque |
| `desejo.disponivel` | Um item da lista de desejos de um leitor chegou |
| `usuario.senha_esqueci` | Pedido de redefinição de senha (somente para o e-mail) |

### Consumidores: notificações e e-mail

Os eventos de troca, crédito, pedido e lista de desejos são consumidos por **dois serviços independentes**, cada um com a sua fila: `notificacoes` avisa no navegador, e `email` envia o e-mail. Se um deles estiver parado, as mensagens dele esperam na fila, e o outro continua funcionando.

```mermaid
flowchart LR
    EX{{aletheia.eventos}} --> Q1[[fila notificacoes]] --> NO[notificacoes]
    EX --> Q2[[fila email]] --> EM[email]
    NO -->|histórico| DB[(MySQL)]
    NO -->|WebSocket| B[Navegador]
    EM -->|registro do envio| DB
    EM -->|SMTP| MP[Mailpit]
```

- **Confirmação manual (ack):** a mensagem só sai da fila depois de processada. Se o processamento falha (MySQL ou servidor de e-mail fora do ar), ela volta para a fila (*nack* com *requeue*) e é tentada de novo depois de 3 segundos. Uma mensagem malformada é descartada.
- **Uma por vez:** cada consumidor recebe uma mensagem por vez (`prefetch_count = 1`), então os avisos de uma troca chegam na ordem em que aconteceram.
- **Deduplicação:** as notificações têm chave única (`evento_id`, `usuario_id`) e os e-mails enviados ficam em `emails_enviados`, com `evento_id` único. Um evento entregue de novo pelo RabbitMQ não gera um segundo aviso nem um segundo e-mail.
- **Reconexão:** se o RabbitMQ cai, os consumidores tentam reconectar a cada 3 segundos e retomam o consumo das filas.
- **Topologia:** os serviços consumidores declaram a exchange, as filas e as ligações ao iniciar, do mesmo jeito que o retransmissor; a ordem em que os containers sobem não importa.

### Notificações em tempo real (WebSocket)

O navegador do usuário logado mantém uma conexão WebSocket com o serviço de notificações, em `/api/notificacoes/ws`. O Nginx faz a troca de protocolo (cabeçalhos `Upgrade` e `Connection`) e mantém a conexão aberta.

```mermaid
sequenceDiagram
    participant B as Navegador
    participant N as Nginx
    participant NO as notificacoes
    participant MQ as RabbitMQ
    B->>N: GET /api/notificacoes/ws (Upgrade: websocket)
    N->>NO: conexão WebSocket
    B->>NO: {"token": "JWT"}
    NO-->>B: {"tipo": "conectado", "nao_lidas": 2}
    MQ->>NO: evento troca.aceita
    NO->>NO: grava no histórico (MySQL)
    NO-->>B: {"tipo": "notificacao", "notificacao": {...}, "nao_lidas": 3}
```

- **Autenticação:** depois de abrir a conexão, o navegador envia o token JWT como primeira mensagem. O token não vai na URL, para não aparecer nos logs de acesso. Sem token válido em 5 segundos, a conexão é fechada com o código `4401`.
- **Destinatários:** o campo `destinatario` do evento indica quem recebe: o cliente dono da troca ou do pedido, ou todos os administradores (nova proposta, contraproposta ou cancelamento feitos pelo cliente).
- **Várias abas:** cada aviso é enviado a todas as conexões abertas do usuário. Ao marcar uma notificação como lida, o contador do sino é atualizado nas outras abas.
- **Histórico:** toda notificação é gravada na tabela `notificacoes`, mesmo sem o usuário conectado; ela aparece no sino quando ele voltar ao site.
- **Instância única:** as conexões WebSocket ficam na memória do serviço, por isso ele roda em um único container. Se ele reiniciar, o navegador reconecta e o histórico continua no MySQL.

Mensagens enviadas ao navegador:

| `tipo` | Conteúdo |
|---|---|
| `conectado` | Nome do usuário e total de não lidas |
| `notificacao` | A notificação (título, mensagem, item relacionado) e o total de não lidas |
| `nao_lidas` | Total de não lidas, depois de uma leitura em outra aba |
| `pong` | Resposta ao texto `ping` enviado pelo navegador |

### E-mails (Mailpit)

O serviço `email` envia os e-mails por SMTP para o **Mailpit**, um servidor de e-mail de teste. As mensagens são enviadas de verdade, mas ficam numa caixa de entrada web (`http://localhost:8025`) e não chegam a endereços reais.

- **Destinatário:** somente o cliente (os administradores recebem os avisos pelo painel). O nome e o e-mail vêm da tabela `usuarios`.
- **Quando:** item da lista de desejos disponível; pedido confirmado, em separação, enviado (com código de rastreio e previsão), saiu para entrega e entregue (com o comprovante de entrega); contraproposta, aceite, recusa e cancelamento da troca pelo sebo, livro recebido, crédito liberado e troca concluída; redefinição de senha.
- **Formato:** HTML com a identidade visual do sebo, mais uma versão em texto simples. Os links usam `SITE_URL`, o endereço público do site.
- **Redefinição de senha:** o evento `usuario.senha_esqueci` leva apenas o id do usuário. O serviço de e-mail lê o código no Redis (`usuarios:redefinicao:usuario:{id}`) na hora do envio, então o código nunca é gravado no MySQL nem passa pela fila. Se o código já expirou, o e-mail não é enviado.
- **Mailpit fora do ar:** os e-mails esperam na fila `email` e são enviados quando ele voltar.

### API de trocas

Documentação interativa (Swagger): `http://localhost/api/trocas/docs`

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| POST | `/api/trocas/fotos` | login | Envia uma foto (campo `arquivo`) e devolve a URL |
| POST | `/api/trocas/trocas` | login | Nova proposta |
| GET | `/api/trocas/trocas` | login | Propostas do usuário |
| GET | `/api/trocas/trocas/{id}` | login | Detalhes, com o histórico da negociação |
| POST | `/api/trocas/trocas/{id}/responder` | login | Resposta à contraproposta (`aceitar`, `recusar`, `contrapropor`) |
| POST | `/api/trocas/trocas/{id}/cancelar` | login | Cancela a proposta ainda não aberta pelo sebo |
| GET | `/api/trocas/credito` | login | Saldo de crédito e extrato |
| GET | `/api/trocas/admin/trocas?status=` | admin | Fila de propostas |
| GET | `/api/trocas/admin/trocas/{id}` | admin | Abre a proposta (passa para "Em análise") |
| POST | `/api/trocas/admin/trocas/{id}/responder` | admin | Aceitar (com `valor_credito`), recusar ou contrapropor |
| POST | `/api/trocas/admin/trocas/{id}/receber` | admin | Marca o livro como recebido e libera o crédito |
| POST | `/api/trocas/admin/trocas/{id}/cancelar` | admin | Encerra uma troca aceita cujo livro não chegou |
| POST | `/api/trocas/admin/trocas/{id}/catalogo` | admin | Cadastra o livro recebido no acervo |
| GET | `/api/trocas/eventos/estatisticas` | público | Conexão com o RabbitMQ e eventos pendentes |
| GET | `/api/trocas/saude` | público | Estado do serviço e das dependências |

### Lista de desejos

O leitor marca produtos com ♥. Num sebo, quase todo item é exemplar único: quando ele é vendido, o leitor que o desejava continua esperando pela **mesma obra**. Por isso cada item da lista guarda o título e o autor do produto, e o aviso acontece em dois casos:

- **De volta:** o próprio produto desejado volta a ter estoque (`produto.disponivel`).
- **Novo exemplar:** chega outro exemplar com o mesmo título e autor (`produto.cadastrado`), por exemplo um livro recebido numa troca. A comparação não diferencia maiúsculas nem acentos (collation `utf8mb4_unicode_ci`).

```mermaid
flowchart LR
    C[catalogo / trocas] -->|produto.cadastrado<br/>produto.disponivel| MQ{{RabbitMQ}}
    MQ --> QD[[fila desejos]] --> D[desejos]
    D -->|busca interessados| DB[(MySQL)]
    D -->|desejo.disponivel<br/>um por leitor| MQ
    MQ --> QN[[fila notificacoes]] --> NO[notificacoes] -->|WebSocket| B[Navegador]
    MQ --> QE[[fila email]] --> EM[email] --> MP[Mailpit]
```

- **Cadeia de eventos:** o catálogo não conhece a lista de desejos. Ele apenas publica que um produto chegou; o serviço `desejos` descobre quem esperava por ele e publica um aviso por leitor, que os serviços de notificações e de e-mail entregam.
- **Sem repetição:** o id de cada evento de produto tratado é gravado em `desejos_eventos` na mesma transação dos avisos. Um evento entregue de novo não gera avisos repetidos.
- **Disputa pelo exemplar único:** todos os interessados são avisados ao mesmo tempo; o exemplar fica com o primeiro que finalizar a compra, pelo mesmo controle de concorrência do carrinho.
- **Situação na lista:** cada item aparece como `disponivel`, `esgotado` ou `removido`. Para um item esgotado, a lista indica outro exemplar disponível da mesma obra (`novo_exemplar`), se houver.
- **Limite:** até 100 itens por leitor.

### API de lista de desejos

Documentação interativa (Swagger): `http://localhost/api/desejos/docs`

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| GET | `/api/desejos/desejos` | login | Itens da lista, com a situação atual e o novo exemplar disponível |
| POST | `/api/desejos/desejos` | login | Marca um produto (`produto_id`); 201 ao incluir, 200 se já estava na lista |
| DELETE | `/api/desejos/desejos/{produto_id}` | login | Tira o produto da lista |
| GET | `/api/desejos/admin/mais-desejados?limite=` | admin | Obras com mais leitores à espera |
| GET | `/api/desejos/estatisticas` | público | Conexão com o RabbitMQ, eventos tratados e avisos gerados |
| GET | `/api/desejos/saude` | público | Estado do serviço e das dependências |

### Painel administrativo e status do sistema

O serviço `painel` reúne, para os administradores, os números do dia e o estado de todo o sistema distribuído. Ele consulta cada réplica **diretamente pelo nome do container** (`catalogo-1`, `catalogo-2`...), sem passar pelo Nginx, para mostrar exatamente qual servidor está fora do ar. As consultas rodam em paralelo, com tempo limite de 1,5 segundo cada.

```mermaid
flowchart LR
    A[Navegador do admin] --> N[Nginx] --> P[painel]
    P -->|/saude| S[catalogo-1, 2, 3<br/>pedidos-1, 2<br/>demais serviços]
    P -->|/estatisticas| C[notificacoes, email,<br/>desejos, trocas]
    P -->|API de gerenciamento| MQ[[RabbitMQ]]
    P --> R[(Redis)]
    P --> DB[(MySQL)]
```

**Visão geral:** propostas de troca aguardando o sebo (enviadas ou em análise), pedidos para separar e para enviar, exemplares reservados agora (no carrinho, com prazo, e separados para trocas, sem prazo), produtos com estoque baixo (até 2 unidades) e um aviso em linguagem simples sobre o site.

**Status do sistema:** réplicas e serviços no ar (por exemplo, catálogo 3/3, ou 2/3 com uma réplica parada), situação do MySQL, cache do Redis (chaves, acertos, faltas e taxa de acerto), reservas ativas, filas do RabbitMQ (mensagens prontas, em processamento e consumidores), retransmissor de eventos (pendentes e publicados) e o que cada consumidor já tratou.

| Situação | Quando | Mensagem |
|---|---|---|
| 🟢 `ok` | Tudo no ar | Site funcionando normalmente. |
| 🟡 `alerta` | Uma réplica ou serviço fora, Redis ou RabbitMQ fora | Um dos servidores está com problema, mas o site continua no ar. Avise o suporte técnico. |
| 🔴 `falha` | MySQL fora, ou todas as réplicas do catálogo, dos pedidos ou o serviço de usuários fora | O site está com uma falha grave e pode estar fora do ar. Avise o suporte técnico. |

### Telas do site

O site é feito em HTML, CSS e JavaScript (módulos ES, sem framework), com Bootstrap e um tema próprio: cores quentes (verde-escuro, vinho, madeira, papel envelhecido e dourado), títulos em Playfair Display, texto em Inter, toques de grafite em Permanent Marker e textura leve de papel. As páginas usam somente URLs relativas (`/api/...`) e funcionam iguais no localhost e na AWS.

| Página | O que faz |
|---|---|
| Início (`/`) | Abertura com a chamada do sebo, "Chegaram esta semana", estantes por categoria, faixa de autores independentes, troca em 3 passos e o significado do nome |
| Acervo (`/catalogo.html`) | Filtros na lateral (no celular, em um painel): tipo, preço, estado, gênero, características e disponível para troca; ordenação e paginação. Os filtros ficam na URL |
| Produto (`/produto.html?id=`) | Fotos (ou capa ilustrada pelo tipo), preço, estado, selos, história do exemplar, Comprar, lista de desejos e Propor troca (só livros) |
| Carrinho (`/carrinho.html`) | Itens com a situação de cada um, prazo da reserva com contagem regressiva e checkout em 3 passos: endereço, pagamento simulado (com uso do crédito de troca) e confirmação |
| Minha conta (`/minha-conta.html?aba=`) | Abas Meus pedidos (com rastreio, previsão, "Recebi meu pedido" e comprovante de entrega), Minhas trocas, Lista de desejos, Crédito, Endereços, Meus dados e Notificações |
| Trocas (`/trocas.html`) | Regras da troca e formulário: sobre o livro (até 5 fotos), endereço de origem (frete) e o que o leitor quer em troca |
| Sobre nós (`/sobre.html`) | Quem somos, o nome, como funciona e contato com o Instagram |
| Nova senha (`/redefinir-senha.html?codigo=`) | Página aberta pelo link do e-mail de "Esqueci minha senha" |

```mermaid
flowchart LR
    V[Visitante monta o carrinho<br/>no navegador, sem reserva] -->|Finalizar compra| L[Login em janela]
    L -->|POST /carrinho/sincronizar| R[Carrinho no Redis<br/>exemplares reservados]
    R --> E[Endereço] --> P[Pagamento simulado] --> C[Pedido confirmado]
    R -.->|item vendido no meio-tempo| A[Aviso no carrinho:<br/>exemplar já vendido]
```

- **Visitante e leitor logado:** o visitante navega e monta o carrinho sem login; os itens ficam no `localStorage`, sem reserva. Lista de desejos, troca e finalização da compra abrem a janela de login, e depois dela a página continua de onde estava. O carrinho do navegador vai para o serviço de pedidos, que reserva os exemplares; itens que não puderam entrar aparecem em avisos.
- **Sessão:** o token do leitor fica no `localStorage` (vale para todas as abas). "Sair" apaga o token do navegador. O painel administrativo usa uma sessão separada, no `sessionStorage`.
- **Reserva no carrinho:** o carrinho mostra o horário em que a reserva termina e uma contagem regressiva. Dez minutos antes, aparece um aviso em qualquer página do site. Com a reserva expirada, os itens continuam no carrinho com o botão "Confirmar disponibilidade"; exemplares vendidos aparecem riscados e impedem a finalização até serem removidos.
- **Tempo real:** com o leitor logado, cada página mantém o WebSocket de notificações. Um aviso aparece na tela, o contador do sino é atualizado e a aba aberta em "Minha conta" é recarregada quando o aviso trata dela (pedido, troca, crédito ou lista de desejos).
- **Links dos e-mails:** os e-mails apontam para `/minha-conta.html?aba=pedidos|trocas|credito`, `/produto.html?id=` e `/redefinir-senha.html?codigo=`.
- **Frases de identidade:** uma frase curta por tela (abertura, topo das categorias, estados vazios, mensagens do carrinho e da troca, rodapé).
- **Acessibilidade:** link "Ir para o conteúdo", rótulos em todos os campos, foco visível, textos alternativos, avisos lidos por leitores de tela (`aria-live`), navegação por teclado e respeito à preferência de menos movimento.
- **Dados da loja:** Instagram, e-mail de contato e cidade ficam em `frontend/js/config.js`.
- **Capas:** cada produto mostra as fotos enviadas pelo painel. Um livro sem fotos e com o ISBN da edição cadastrado mostra a capa dessa edição, carregada pelo navegador do Open Library (`covers.openlibrary.org`); nenhuma imagem é guardada no projeto. Sem foto e sem capa disponível, aparece uma capa ilustrada conforme o tipo (livro, vinil, CD ou DVD). Exemplares do mesmo título em edições diferentes têm ISBNs diferentes e, portanto, capas diferentes.

### Telas do painel

O painel fica em `http://localhost/admin/`. É feito em HTML, CSS e JavaScript, com Bootstrap e o tema do sebo, e conversa com a API pelas mesmas rotas `/api/...` do Nginx.

| Tela | O que faz |
|---|---|
| Login | Entrada só para contas de administrador |
| Visão geral | Aviso sobre o site, números do dia, estoque baixo e obras mais desejadas; atualiza a cada 15 segundos |
| Produtos | Busca, cadastro e alteração (com fotos, selos, história do exemplar, exemplar único ou estoque) e remoção |
| Pedidos | Filtro por status, detalhes do pedido com o histórico (quem alterou e quando) e o rastreio, e avanço Pago → Separando → Enviado → Saiu para entrega; a entrega aparece sozinha quando os Correios ou o cliente a registram |
| Trocas | Fila de propostas, negociação (aceitar com o valor do crédito, recusar, contraproposta), recebimento do livro e cadastro do livro recebido no acervo |
| Usuários | Consulta das contas e criação de outros administradores |
| Status do sistema | Link discreto no rodapé do menu; réplicas, cache, filas e consumidores, atualizados a cada 3 segundos |

- **Um login por aba:** o token do administrador fica no `sessionStorage`, que é separado para cada aba. Assim, duas abas podem estar com dois administradores diferentes, como na demonstração de duas decisões simultâneas sobre a mesma proposta: a segunda recebe "Esta proposta já foi avaliada por Maria."
- **Tempo real:** o painel mantém o WebSocket de notificações aberto. Uma nova proposta ou contraproposta de cliente aparece como aviso na tela, e os contadores do menu e a lista aberta são atualizados. Se a conexão cair, o navegador reconecta sozinho.
- **Bibliotecas locais:** Bootstrap, Bootstrap Icons e as fontes ficam em `frontend/vendor/`, então o site e o painel não dependem de servidores externos.

### API do painel

Documentação interativa (Swagger): `http://localhost/api/painel/docs`

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| GET | `/api/painel/visao-geral` | admin | Números do dia, estoque baixo e aviso sobre o site |
| GET | `/api/painel/status` | admin | Estado detalhado de réplicas, serviços, banco, cache, filas e consumidores |

### API de notificações e de e-mail

Documentação interativa (Swagger): `http://localhost/api/notificacoes/docs` e `http://localhost/api/email/docs`

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| WebSocket | `/api/notificacoes/ws` | login (token na 1ª mensagem) | Avisos em tempo real |
| GET | `/api/notificacoes/notificacoes` | login | Histórico do usuário, com o total de não lidas |
| POST | `/api/notificacoes/notificacoes/{id}/lida` | login | Marca uma notificação como lida |
| POST | `/api/notificacoes/notificacoes/lidas` | login | Marca todas como lidas |
| GET | `/api/notificacoes/estatisticas` | público | Conexão com o RabbitMQ, mensagens tratadas e conexões abertas |
| GET | `/api/notificacoes/saude` | público | Estado do serviço e das dependências |
| GET | `/api/email/estatisticas` | público | Conexão com o RabbitMQ, mensagens tratadas e e-mails enviados |
| GET | `/api/email/saude` | público | Estado do serviço, do MySQL, do Redis e do SMTP |

### API do catálogo

Documentação interativa (Swagger): `http://localhost/api/catalogo/docs`

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| GET | `/api/catalogo/produtos` | público | Lista paginada com busca e filtros |
| GET | `/api/catalogo/produtos/{id}` | público | Detalhes de um produto |
| GET | `/api/catalogo/generos` | público | Gêneros existentes no acervo |
| POST | `/api/catalogo/fotos` | admin | Envia uma foto de produto (campo `arquivo`; JPG, PNG ou WebP até 5 MB) e devolve a URL |
| POST | `/api/catalogo/produtos` | admin | Cadastro de produto |
| PUT | `/api/catalogo/produtos/{id}` | admin | Alteração de produto |
| DELETE | `/api/catalogo/produtos/{id}` | admin | Remoção de produto |
| GET | `/api/catalogo/cache/estatisticas` | público | Estatísticas do cache |
| GET | `/api/catalogo/saude` | público | Estado da réplica, do MySQL e do Redis |

Filtros de `/produtos`: `busca` (título ou autor/artista), `tipo` (`livro_novo`, `livro_usado`, `independente`, `vinil`, `cd`, `dvd`), `genero`, `estado` (`novo`, `muito_bom`, `bom`, `regular`), `selo`, `preco_min`, `preco_max`, `disponivel_troca`, `incluir_esgotados`, `ordem` (`recentes`, `menor_preco`, `maior_preco`), `pagina` e `por_pagina`. Os filtros `tipo`, `estado` e `selo` aceitam vários valores (ex.: `?tipo=vinil&tipo=cd`).

O cadastro de um produto gera o evento `produto.cadastrado`, e a alteração que faz um produto esgotado voltar a ter estoque gera `produto.disponivel` (ver [Lista de desejos](#lista-de-desejos)).

Um exemplar único tem estoque 0 ou 1; um item com estoque tem a quantidade disponível. Itens com estoque 0 não aparecem na lista, a não ser com `incluir_esgotados=true`.

## 5. Tecnologias

As tecnologias do back-end e da infraestrutura foram estudadas na disciplina: Python com FastAPI para as APIs REST, programação assíncrona, WebSockets, Redis, RabbitMQ, Docker, Nginx com Let's Encrypt e AWS Academy. No front-end, HTML, CSS, JavaScript e Bootstrap foram escolhidos por serem padrões da web, que rodam em qualquer navegador sem etapa de compilação, e por já terem sido usados em trabalhos anteriores do curso (Desenvolvimento Web). O front-end não usa framework porque o foco do projeto está nos mecanismos distribuídos: o navegador conversa com o back-end diretamente pelos protocolos estudados, REST com `fetch` e WebSocket nativo.

| Tecnologia | Uso no projeto | Por que foi escolhida |
|---|---|---|
| Python + FastAPI | Microserviços da API, com documentação automática (Swagger) em `/docs` | Python é a linguagem usada na disciplina; o FastAPI é assíncrono (`async`/`await`), trabalha com WebSocket, valida os dados de entrada e gera a documentação da API sozinho |
| Nginx | API Gateway, balanceador de carga, servidor do front-end e HTTPS | Uma só peça faz a porta de entrada, o rodízio entre réplicas com desvio de servidores com falha e o HTTPS com certificado Let's Encrypt |
| MySQL | Banco de dados principal | Banco relacional com transações e bloqueio de linhas (InnoDB), necessários para que a baixa de estoque e o uso do crédito sejam corretos mesmo com acessos simultâneos |
| Redis | Cache e estado compartilhado temporário | Dados em memória, compartilhados por todas as réplicas, com expiração automática (TTL) e operações atômicas: serve ao cache, ao carrinho, às reservas com prazo e aos locks |
| RabbitMQ | Eventos assíncronos entre os microserviços | Fila de mensagens que guarda os eventos até serem processados, com confirmação de entrega e várias filas para o mesmo evento |
| WebSockets | Notificações em tempo real no navegador | Conexão aberta nos dois sentidos: o servidor avisa o navegador na hora, sem o navegador ficar perguntando |
| Mailpit | Servidor de e-mail de teste (SMTP e caixa de entrada web) | Os e-mails são enviados de verdade por SMTP, mas ficam numa caixa de teste, sem chegar a endereços reais |
| JWT (PyJWT) + bcrypt | Autenticação sem sessão no servidor; senhas guardadas como hash | O token carrega a identidade do usuário e é conferido por qualquer réplica, o que mantém os servidores sem estado; o bcrypt guarda as senhas de forma segura |
| Docker + Docker Compose | Execução de todo o ambiente com um comando | Todos os serviços, bancos e filas sobem iguais no computador de desenvolvimento e na AWS, com reinício automático |
| HTML, CSS, JavaScript e Bootstrap | Front-end (site e painel administrativo) | Padrões da web, sem compilação e já usados em Desenvolvimento Web; sem framework, o navegador usa diretamente REST (`fetch`) e WebSocket, e o Bootstrap dá a base responsiva (computador e celular) para o tema próprio do sebo |
| AWS (EC2) | Hospedagem para a apresentação | Ambiente oferecido pela disciplina (AWS Academy), com IP fixo e domínio para acesso pela internet |

## 6. Instruções de Deploy

### 6.1. Execução local

Requisitos: Docker e Docker Compose.

O arquivo `.env.example` lista as variáveis de ambiente usadas pelo sistema. A partir dele é criado o `.env`, com as senhas definitivas, que não é versionado. Entre elas estão o segredo dos tokens (`JWT_SEGREDO`, com pelo menos 32 caracteres, por exemplo gerado com `openssl rand -hex 32`) o login do administrador inicial (`ADMIN_NOME`, `ADMIN_EMAIL`, `ADMIN_SENHA`) e o endereço público do site usado nos links dos e-mails (`SITE_URL`).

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
| http://localhost/api/usuarios/docs | Documentação da API de usuários |
| http://localhost/api/pedidos/docs | Documentação da API de pedidos |
| http://localhost/api/trocas/docs | Documentação da API de trocas |
| http://localhost/api/desejos/docs | Documentação da API de lista de desejos |
| http://localhost/api/painel/docs | Documentação da API do painel |
| http://localhost/api/notificacoes/docs | Documentação da API de notificações |
| http://localhost/api/email/docs | Documentação do serviço de e-mail |
| http://localhost/admin/ | Painel administrativo (login com uma conta de administrador) |
| http://localhost/admin/status.html | Status do sistema |
| http://localhost:15672 | Painel do RabbitMQ (usuário e senha do `.env`) |
| http://localhost:8025 | Caixa de entrada do Mailpit (e-mails enviados pelo sistema) |

Comandos úteis:

```bash
docker compose logs -f nginx   # logs de um serviço em tempo real
docker compose down            # encerra o ambiente; os dados permanecem nos volumes
docker compose down -v         # encerra o ambiente e remove os dados do banco e das filas
docker compose up -d --build   # reconstrói as imagens após mudanças no código
```

Os scripts de `mysql/init/` são executados pelo MySQL somente quando o volume de dados é criado. Alterações nesses scripts passam a valer após `docker compose down -v`.

O administrador inicial é criado apenas quando o e-mail de `ADMIN_EMAIL` ainda não existe no banco. Uma mudança de `ADMIN_SENHA` no `.env` não altera a senha de uma conta já criada.

#### Testes dos mecanismos distribuídos

Os comandos abaixo mostram, no ambiente local, cada mecanismo distribuído do sistema em funcionamento. As respostas são formatadas com `jq`, e as chamadas autenticadas usam o token de login de cada conta, guardado em uma variável (`TOKEN`, `ANA`, `BIA`, `ADMIN`).

**Balanceamento entre as réplicas e cache:**

```bash
# Réplica que respondeu (alterna entre catalogo-1, 2 e 3) e origem dos dados
curl -s -o /dev/null -D - http://localhost/api/catalogo/produtos | grep -iE "x-servidor|x-cache|x-tempo"

# Queda de uma réplica: as requisições seguem nas outras duas
docker compose stop catalogo-2
docker compose start catalogo-2
```

**Login e proteção das rotas de administração:**

```bash
# Login do administrador inicial (dados do .env); o token fica na variável TOKEN
TOKEN=$(curl -s -X POST http://localhost/api/usuarios/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@aletheia-sebo.com", "senha": "senha_admin"}' | jq -r .access_token)

# Sem token: 401
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE http://localhost/api/catalogo/produtos/1

# Com o token do administrador, em qualquer réplica: a resposta passa da autenticação
curl -s -H "Authorization: Bearer $TOKEN" http://localhost/api/usuarios/me
```

**Concorrência no exemplar único** (duas contas de cliente, `ANA` e `BIA`, com os tokens de cada uma):

```bash
# As duas tentam colocar o mesmo vinil (id 9) no carrinho ao mesmo tempo: uma recebe 200, a outra 409
for NOME in ANA BIA; do
  curl -s -o /dev/null -w "$NOME: %{http_code}\n" -X POST http://localhost/api/pedidos/carrinho/itens \
    -H "Authorization: Bearer ${!NOME}" -H "Content-Type: application/json" -d '{"produto_id": 9}' &
done; wait

# Reservas ativas no Redis
docker compose exec redis sh -c 'redis-cli -a "$REDIS_PASSWORD" --no-auth-warning --scan --pattern "reserva:*"'
```

**Filas e tolerância a falhas do RabbitMQ:**

```bash
# Mensagens em cada fila (também visíveis no painel http://localhost:15672)
docker compose exec rabbitmq rabbitmqctl list_queues name messages

# Com o RabbitMQ parado, as decisões continuam funcionando e os eventos aguardam no MySQL
docker compose stop rabbitmq
curl -s http://localhost/api/trocas/eventos/estatisticas   # "pendentes" aumenta a cada decisão
docker compose start rabbitmq                              # os pendentes são publicados
```

**Notificações em tempo real**, no console do navegador (F12) com o site aberto em `http://localhost` e o token de um usuário:

```javascript
const ws = new WebSocket(`ws://${location.host}/api/notificacoes/ws`);
ws.onopen = () => ws.send(JSON.stringify({ token: "TOKEN_DO_USUARIO" }));
ws.onmessage = (e) => console.log(JSON.parse(e.data));
```

Cada decisão de troca ou mudança de status de pedido daquele usuário aparece no console na hora.

**Lista de desejos** (tokens `ANA` e `ADMIN`; o console do navegador conectado como Ana mostra o aviso):

```bash
# Ana marca um produto com ♥
curl -s -X POST http://localhost/api/desejos/desejos -H "Authorization: Bearer $ANA" \
  -H "Content-Type: application/json" -d '{"produto_id": 1}'

# Chega outro exemplar da mesma obra: o aviso aparece para a Ana e o e-mail chega ao Mailpit
curl -s -X POST http://localhost/api/catalogo/produtos -H "Authorization: Bearer $ADMIN" -H "Content-Type: application/json" \
  -d '{"titulo": "Dom Casmurro", "autor": "Machado de Assis", "tipo": "livro_usado", "preco": 28, "estado": "regular"}'

# Situação da lista e avisos gerados
curl -s -H "Authorization: Bearer $ANA" http://localhost/api/desejos/desejos
curl -s http://localhost/api/desejos/estatisticas
```

**Status do sistema** (token `ADMIN`):

```bash
# Situação geral e réplicas do catálogo no ar
curl -s -H "Authorization: Bearer $ADMIN" http://localhost/api/painel/status | jq '{situacao, catalogo: .servicos.catalogo.no_ar}'

# Com uma réplica parada, a situação passa a "alerta" e o catálogo mostra 2 de 3
docker compose stop catalogo-2
curl -s -H "Authorization: Bearer $ADMIN" http://localhost/api/painel/status | jq '{situacao, mensagem, catalogo: .servicos.catalogo.no_ar}'
docker compose start catalogo-2
```

**E-mails e fila `email`:**

```bash
# Mensagens tratadas por cada consumidor
curl -s http://localhost/api/notificacoes/estatisticas
curl -s http://localhost/api/email/estatisticas

# Com o Mailpit parado, os e-mails esperam na fila; ao religar, são enviados
docker compose stop mailpit
docker compose exec rabbitmq rabbitmqctl list_queues name messages   # "email" acumula
docker compose start mailpit
```

**Entrega simulada** (tokens `ANA` e `ADMIN`; pedido 1 da Ana já marcado como "Separando"):

```bash
# Envio: o pedido recebe o código de rastreio e a previsão de entrega
curl -s -X PUT http://localhost/api/pedidos/admin/pedidos/1/status -H "Authorization: Bearer $ADMIN" \
  -H "Content-Type: application/json" -d '{"status": "enviado"}' | jq '{status, codigo_rastreio, previsao_entrega, rastreio}'

# Saiu para entrega (o admin faz o papel dos Correios; aviso em tempo real e e-mail para a Ana)
curl -s -X PUT http://localhost/api/pedidos/admin/pedidos/1/status -H "Authorization: Bearer $ADMIN" \
  -H "Content-Type: application/json" -d '{"status": "saiu_entrega"}' | jq .status

# O cliente confirma o recebimento; o comprovante chega ao Mailpit e o aviso aparece também para os admins
curl -s -X POST http://localhost/api/pedidos/pedidos/1/recebido -H "Authorization: Bearer $ANA" | jq '{status, entrega_confirmada_por}'

# Uma segunda confirmação recebe 409: "Este pedido já foi marcado como "Entregue" por você."
curl -s -X POST http://localhost/api/pedidos/pedidos/1/recebido -H "Authorization: Bearer $ANA" | jq .detail
```

### 6.2. Deploy na AWS

O sistema fica hospedado em uma instância EC2 da AWS Academy e roda com o mesmo `docker-compose.yml` do ambiente local. O endereço público é **https://aletheia-sebo.duckdns.org**.

```mermaid
flowchart LR
    U[Navegador] -. "1. consulta o nome" .-> D[DuckDNS<br/>aletheia-sebo.duckdns.org]
    D -. "54.209.26.248" .-> U
    U -->|"2. HTTPS (443)"| IP[IP elástico<br/>54.209.26.248]
    subgraph EC2[Instância EC2 · Debian 13 · t3.micro]
        N[Nginx<br/>certificado Let's Encrypt] --> S[Containers do<br/>Docker Compose]
        CB[Certbot<br/>renovação automática] -.-> N
    end
    IP --> N
```

#### Infraestrutura

| Item | Configuração |
|---|---|
| Instância | EC2 t3.micro (2 vCPUs, 1 GB de RAM), Debian 13, região us-east-1 |
| Disco | 20 GiB (gp3) |
| Memória extra | Swap de 4 GB em arquivo (`/swapfile`), ativado a cada inicialização |
| IP fixo | IP elástico `54.209.26.248`: o endereço não muda quando o laboratório é reiniciado |
| Domínio | `aletheia-sebo.duckdns.org`, do serviço gratuito DuckDNS, apontando para o IP elástico |
| Grupo de segurança | SSH (22) liberado só para o IP do desenvolvedor; HTTP (80) e HTTPS (443) abertos |
| Certificado | Let's Encrypt, emitido e renovado pelo Certbot |

#### Arquivos usados só no servidor

| Arquivo | O que faz |
|---|---|
| `docker-compose.aws.yml` | Complementa o `docker-compose.yml`: publica a porta 443 do Nginx, monta os certificados (`/etc/letsencrypt`, somente leitura) e reduz o uso de memória do MySQL (buffer do InnoDB de 64 MB e Performance Schema desligado), já que a instância tem 1 GB de RAM |
| `nginx/aws/default.conf` | Mesmas rotas da configuração local, servidas por HTTPS (TLS 1.2 e 1.3, HTTP/2). A porta 80 redireciona para o endereço `https://` (301), exceto `/saude`. O certificado tem nome fixo (`aletheia`), então a configuração não depende do domínio |
| `.env` do servidor | Não versionado. Tem senhas próprias, diferentes das do ambiente local, e as variáveis `NGINX_MODO=aws`, `SITE_URL=https://aletheia-sebo.duckdns.org` e `COMPOSE_FILE=docker-compose.yml:docker-compose.aws.yml` (com ela, o `docker compose` usa os dois arquivos sem a opção `-f`) |

#### Instalação

Os comandos abaixo são executados no servidor, depois da conexão por SSH (usuário `admin`, padrão das imagens Debian na AWS).

**1. Swap**, para que os 16 containers e a construção das imagens caibam em 1 GB de RAM:

```bash
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab      # ativa o swap a cada inicialização
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swap.conf     # swap usado só quando a RAM acaba
sudo sysctl --system
```

**2. Docker e Git**, pelo repositório oficial do Docker para Debian ([documentação](https://docs.docker.com/engine/install/debian/)):

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker     # o Docker inicia junto com o servidor
sudo usermod -aG docker admin          # uso do docker sem sudo, a partir do próximo login
```

**3. Código e variáveis de ambiente**, com senhas geradas no próprio servidor:

```bash
git clone https://github.com/sudo-emilia/aletheia-sebo.git
cd aletheia-sebo
cp .env.example .env
chmod 600 .env
sed -i "s|^MYSQL_ROOT_PASSWORD=.*|MYSQL_ROOT_PASSWORD=$(openssl rand -hex 16)|" .env
sed -i "s|^MYSQL_PASSWORD=.*|MYSQL_PASSWORD=$(openssl rand -hex 16)|" .env
sed -i "s|^REDIS_PASSWORD=.*|REDIS_PASSWORD=$(openssl rand -hex 16)|" .env
sed -i "s|^JWT_SEGREDO=.*|JWT_SEGREDO=$(openssl rand -hex 32)|" .env
sed -i "s|^RABBITMQ_PASSWORD=.*|RABBITMQ_PASSWORD=$(openssl rand -hex 16)|" .env
sed -i "s|^ADMIN_SENHA=.*|ADMIN_SENHA=$(openssl rand -hex 8)|" .env
echo 'COMPOSE_FILE=docker-compose.yml:docker-compose.aws.yml' >> .env
```

**4. Primeira inicialização.** A construção das imagens leva cerca de 10 minutos na t3.micro. Com o `nohup`, ela continua mesmo se a conexão SSH cair, e o andamento fica no arquivo `~/build.log`:

```bash
nohup sh -c 'docker compose build && docker compose up -d' > ~/build.log 2>&1 &
tail -f ~/build.log
```

**5. Certificado HTTPS.** O Nginx roda dentro de um container, então o Certbot é usado no modo `standalone`: ele próprio responde à verificação do Let's Encrypt na porta 80, enquanto o Nginx fica parado por alguns segundos (`--pre-hook` e `--post-hook`). Os dois comandos ficam guardados e são repetidos nas renovações. Quando o Nginx é instalado direto no servidor, o Certbot pode editar a configuração sozinho com o plugin `--nginx` ([guia de referência](https://coder.com/docs/code-server/guide#using-lets-encrypt-with-nginx)); aqui, a configuração HTTPS fica versionada em `nginx/aws/`.

```bash
sudo apt-get install -y certbot
sudo certbot certonly --standalone -d aletheia-sebo.duckdns.org --cert-name aletheia \
  --agree-tos --register-unsafely-without-email \
  --pre-hook "docker stop aletheia-nginx-1" --post-hook "docker start aletheia-nginx-1"
```

**6. HTTPS no Nginx:**

```bash
sed -i 's|^NGINX_MODO=.*|NGINX_MODO=aws|' .env
sed -i 's|^SITE_URL=.*|SITE_URL=https://aletheia-sebo.duckdns.org|' .env
docker compose run --rm --no-deps nginx nginx -t    # confere a configuração HTTPS antes de aplicar
docker compose up -d                                # recria o Nginx (porta 443) e o serviço de e-mail (novo SITE_URL)
```

**7. Renovação automática.** O certificado vale 90 dias. O pacote do Certbot instala o agendamento `certbot.timer`, que roda duas vezes por dia e renova o certificado quando faltam menos de 30 dias para o vencimento. O `--post-hook` religa o Nginx, que passa a usar o certificado novo.

```bash
systemctl list-timers certbot.timer    # próxima execução do agendamento
sudo certbot renew --dry-run           # simulação da renovação
```

#### Verificação

```bash
curl -sI http://aletheia-sebo.duckdns.org | head -2    # 301, redirecionamento para https://
curl -sI https://aletheia-sebo.duckdns.org | head -1   # HTTP/2 200
docker compose ps                                      # 16 containers no ar
free -h                                                # memória e swap em uso
```

Com os 16 containers no ar, o servidor usa cerca de 750 MB de RAM e 1 GB de swap, sem reinícios por falta de memória. As 3 réplicas do catálogo e as 2 de pedidos são mantidas.

#### Endereços na AWS

| Endereço | O que é |
|---|---|
| https://aletheia-sebo.duckdns.org | Site |
| https://aletheia-sebo.duckdns.org/admin/ | Painel administrativo |
| https://aletheia-sebo.duckdns.org/admin/status.html | Status do sistema |
| https://aletheia-sebo.duckdns.org/api/catalogo/docs | Documentação da API do catálogo (os demais serviços seguem os mesmos caminhos do ambiente local) |

O painel do RabbitMQ e a caixa do Mailpit são publicados só no próprio servidor (`127.0.0.1`). O acesso a eles é feito por um túnel SSH, que leva as portas do servidor para o computador local; com o túnel aberto, os painéis ficam em http://localhost:15672 e http://localhost:8025:

```bash
ssh -i CHAVE.pem -L 15672:localhost:15672 -L 8025:localhost:8025 admin@54.209.26.248
```

#### Atualização e reinício

Depois de mudanças no repositório, o servidor é atualizado com:

```bash
cd ~/aletheia-sebo
git pull
docker compose up -d --build
```

Quando o laboratório da AWS Academy é iniciado (Start Lab), a instância liga com o mesmo IP elástico. Como o Docker inicia junto com o servidor e os containers usam `restart: always`, o site volta sozinho em alguns minutos, já com HTTPS.
