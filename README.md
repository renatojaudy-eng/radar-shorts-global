# Radar Shorts Global
Coleta YouTube Shorts de 11 mercados 2x/dia (GitHub Actions), agrupa tendências, mede concorrência no BR, pontua 0-100, analisa com Claude, alerta (Telegram/e-mail) e publica o dashboard (`docs/`, GitHub Pages). Banco: `data/radar.db` (SQLite versionado no repo).
## Ativar (≈10 min)
1. Crie repositório no GitHub e suba esta pasta. Settings → Pages → branch main, pasta `/docs`.
2. Google Cloud → ative **YouTube Data API v3** → chave. Secret `YOUTUBE_API_KEY` (obrigatório).
3. Opcionais (secrets): `ANTHROPIC_API_KEY` (análise/ideias), `TELEGRAM_BOT_TOKEN`+`TELEGRAM_CHAT_ID`, `SMTP_HOST`+`SMTP_USER`+`SMTP_PASS`+`ALERT_EMAIL`.
4. Actions → radar → Run workflow. Depois roda sozinho 10h e 22h UTC. Relatório semanal toda segunda em `docs/reports/`.
## Categorias e formato 3D
Categorias: Animação 3D/Blender, Curiosidades/Explicativo, Animação (geral), Gaming/Roblox, Infantil/Familiar, Humor, Entretenimento/Outros. A categoria é votada pelo termo + título, tags e descrição dos vídeos do grupo; se ≥50% dos vídeos forem animação 3D/CGI (#animacao3d, #animacion3d, blender, cgi…), o grupo vira "Animação 3D/Blender". Cada tendência traz `anim3d` (% de vídeos 3D) e `blender`; o dashboard tem filtro **Formato** e selo 🧊 3D. A análise de IA inclui `formato_visual` e `producao_blender` (como produzir no Blender).
Buscas extras 3D (`EXTRA_QUERIES` em `EXTRA_MARKETS`, padrão US MX ES GB IN) giram a cada execução: `EXTRA_PER_RUN`=4 buscas por vez, ciclo completo em ~4 dias.
## Cota/custos
YouTube: ~4.700 unidades/execução (3 buscas × 11 países × 100 + 4 buscas 3D + 10 checagens BR) → ~9.500/dia de 10.000 grátis. Reduza `QUERIES`/`BR_CHECKS`/`EXTRA_PER_RUN` se precisar; para mais buscas 3D, baixe `BR_CHECKS` na mesma proporção. GitHub Actions e Pages: grátis. Claude API: centavos por execução (só tendências com score ≥ 45, reanálise a cada 7 dias).
## Limitações
Sem TikTok/Reddit/Google Trends (sem API oficial gratuita estável). "País" = mercado onde o vídeo apareceu na busca, não origem do canal. Busca da API limita 50 resultados: concorrência BR é amostra (termos não latinos ficam "não verificável"). Clusters por hashtag/bigrama podem trazer ruído; a IA marca `tendencia_real` e descarta.
