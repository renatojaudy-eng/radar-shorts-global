# Radar Shorts Global
Coleta YouTube Shorts de 11 mercados 2x/dia (GitHub Actions), agrupa tendências, mede concorrência no BR, pontua 0-100, analisa com Claude, alerta (Telegram/e-mail) e publica o dashboard (`docs/`, GitHub Pages). Banco: `data/radar.db` (SQLite versionado no repo).
## Ativar (≈10 min)
1. Crie repositório no GitHub e suba esta pasta. Settings → Pages → branch main, pasta `/docs`.
2. Google Cloud → ative **YouTube Data API v3** → chave. Secret `YOUTUBE_API_KEY` (obrigatório).
3. Opcionais (secrets): `ANTHROPIC_API_KEY` (análise/ideias), `TELEGRAM_BOT_TOKEN`+`TELEGRAM_CHAT_ID`, `SMTP_HOST`+`SMTP_USER`+`SMTP_PASS`+`ALERT_EMAIL`.
4. Actions → radar → Run workflow. Depois roda sozinho 10h e 22h UTC. Relatório semanal toda segunda em `docs/reports/`.
## Cota/custos
YouTube: ~4.300 unidades/execução (3 buscas × 11 países × 100 + 10 checagens BR) → ~8.600/dia de 10.000 grátis. Reduza `QUERIES`/`BR_CHECKS` se precisar. GitHub Actions e Pages: grátis. Claude API: centavos por execução (só tendências com score ≥ 45, reanálise a cada 7 dias).
## Limitações
Sem TikTok/Reddit/Google Trends (sem API oficial gratuita estável). "País" = mercado onde o vídeo apareceu na busca, não origem do canal. Busca da API limita 50 resultados: concorrência BR é amostra (termos não latinos ficam "não verificável"). Clusters por hashtag/bigrama podem trazer ruído; a IA marca `tendencia_real` e descarta.
