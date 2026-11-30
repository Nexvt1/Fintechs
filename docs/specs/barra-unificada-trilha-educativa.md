# Barra Unificada da Trilha Educativa

## 1. Visão Geral e Objetivo
Consolidar os quatro blocos superiores da tela **Trilha de Educação** (`#screenEducacao`) — cabeçalho do usuário/conta, grade de 4 métricas (XP, Dias Seguidos, FistuCoins, Vidas), seletor dos 4 níveis (Iniciante, Interm., Analista, Sênior) e banners de Missão Diária e Modo Administrador — em uma única barra horizontal compacta (`.edu-unified-toolbar`).

O objetivo é reduzir o espaço vertical ocupado antes do conteúdo principal (banner da seção e trilha em zig-zag), mantendo visibilidade imediata de todos os indicadores e ações em uma leitura única.

## 2. Arquitetura e Componentes
- **Markup (`www/index.html`)**:
  - Container único: `.edu-unified-header-card.edu-unified-toolbar`.
  - **Faixa Principal (`.edu-toolbar-main`)**:
    - `.edu-toolbar-identity`: avatar, título (`#userTrailName`), chip inline de conta (`#userTrailAccountPill`) e subtítulo de progresso (`#userTrailSub`).
    - `.level-tabs-bar.edu-toolbar-levels` (`#levelTabsContainer`): abas de nível renderizadas dinamicamente por `renderLevelTabs()`.
    - `.duo-stats-bar.edu-toolbar-stats`: 4 badges compactos (`#eduXp`, `#eduStreak`, `#eduCoins`, `#eduHearts`).
  - **Faixa Secundária (`.edu-toolbar-subbar`)**:
    - `.daily-mission-banner.edu-subbar-mission` (`#dailyMissionBanner`, `#dailyMissionIcon`, `#dailyMissionText`, `#dailyMissionTag`).
    - `.admin-test-banner.edu-subbar-admin` (`#adminTestBanner`, controlado por `display: flex | none` conforme `isAdmin`).
- **Estilos (`www/style.css`)**:
  - Bloco dedicado no final da folha de estilos para sobrescrever regras legadas sem alterar outros módulos.
  - Suporte completo a `body.theme-light` e tema escuro padrão.
  - Breakpoints responsivos em `1180px`, `768px` e `460px`.
  - `#screenEducacao .edu-fullwidth-canvas`, `.edu-banners-row` e `.duo-section-banner` expandidos para `width: 100%; max-width: 100%`, alinhando o banner da seção ponta a ponta com a barra unificada.

## 3. Fluxo de Execução
1. Ao carregar a sessão/tela (`#screenEducacao`), o JS existente preenche `#userTrailName`, `#userTrailAccountPill` e `#userTrailSub`.
2. `renderLevelTabs()` popula `#levelTabsContainer` com `.level-pill` (`.active` / `.locked`), agora renderizados como segmented control dentro da barra.
3. `atualizarStatsBar()` atualiza os valores de XP, ofensiva, FistuCoins e vidas nos badges compactos.
4. `atualizarDailyMissionBanner()` atualiza o texto e o status (`Disponível` / `Concluída`) na faixa inferior integrada.
5. Para contas `admin`, o JS exibe `#adminTestBanner` (`display: flex`) ao lado da missão diária na mesma faixa inferior.

## 4. O Porquê das Decisões
- **Preservação integral dos IDs e classes base**: manter `#levelTabsContainer`, `#dailyMissionBanner`, `#adminTestBanner` e os IDs de métricas evitou qualquer refatoração de risco na lógica JavaScript de gamificação e permissões.
- **Hierarquia em duas faixas dentro de um único container**: colocar identidade + níveis + métricas na faixa principal e missão diária + alerta admin na faixa secundária evita compressão excessiva em telas médias e impede que a ausência do banner admin (para usuários comuns) quebre o alinhamento.
- **Escopo CSS via `.edu-unified-toolbar`**: isola as sobrescritas de layout e tema sem efeitos colaterais nas demais telas (`Conta`, `Investimentos`, `Personalização`).

## 5. Pontos de Atenção e Evoluções Futuras
- A versão publicada no Netlify lê a pasta `www/` (`netlify.toml`); para refletir em produção, basta publicar/enviar commit para o repositório remoto.
- Caso `templates/home.html` (backend Flask) ainda seja utilizado em paralelo, replicar a mesma estrutura de `.edu-unified-toolbar` nele para manter paridade visual.
