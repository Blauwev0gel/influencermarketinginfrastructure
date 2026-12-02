# IMI

Independent influencer marketing trade publication. Custom Flask/SQLite CMS. Run locally: install requirements, set IMI_PASSWORD, IMI_SECRET and IMI_SECURE=0, then python app.py. Production staging: copy .env.example to .env, set strong secrets and canonical URL, docker compose up -d --build. Do not expose before security review, backups and authentication rate limiting. No DNS changes included. Image upload, rich text, newsletter, visual parity and comprehensive tests remain pending.
