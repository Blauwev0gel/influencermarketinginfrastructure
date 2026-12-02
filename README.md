# Influencer Marketing Infrastructure (IMI)

The business behind influence. English-language independent trade publication for influencer marketing professionals.

## Product scope
Daily Brief (curated links with original commentary), Opinion and Analysis. Single-author CMS, persistent storage, public server-rendered pages, article search, RSS and sitemap. Preserve the approved editorial design: warm white, black, muted red, centered serif masthead, lead story and daily reading column. No Ghost dependency.

## Development
Python 3.12 and SQLite. Docker deployment on a separate service before any change to existing production DNS. Never commit credentials or databases. Demo content must be clearly labelled and excluded from production.

## Release gate
A working publishing flow, visual QA, secure authentication, persistent volumes, backups, image handling and production security review are required before launch. The existing CheckContent domain must remain unchanged until explicitly approved.
