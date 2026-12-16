# Groundwork — Django + React support desk

Groundwork is a customer support desk with customer, agent, and admin roles. Customers raise tickets; agents search uploaded help documents, prepare a draft, then review or edit it before sending. Tickets update live in the browser.

## Stack

- **Backend:** Django 5.2 and Django REST Framework.
- **Database:** the existing SQLite database at `data/support.sqlite`. Django models map the current tables, so existing local tickets, accounts, documents, and drafts are retained.
- **Frontend:** React 19 browser ES modules and the existing responsive CSS.
- **Drafts:** local document-grounded drafts by default, optional Ollama for local generative AI, or optional OpenAI API when explicitly configured.

## Run on Windows

Install Python 3.10 or newer, then double-click `run_local.bat` (or run `.\run_local.bat` from PowerShell). It creates `.venv` if needed, installs dependencies, applies migrations, seeds sample data, and starts Django. No PowerShell activation policy changes are needed. Stop the server with Ctrl+C in its window.

To run each setup step yourself, open PowerShell in this project folder:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:3000
```

Open http://localhost:3000. The `SESSION_SECRET` in `.env` is used to sign login cookies. Keep `.env` private. The default `AI_PROVIDER=local` does not call a paid API. The browser needs internet access to load the pinned React modules from esm.sh.

If you installed Python somewhere else, replace the first command with `py -3 -m venv .venv` or the path to your `python.exe`.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Admin | `admin@groundwork.local` | `SupportDemo!23` |
| Agent | `agent@groundwork.local` | `SupportDemo!23` |
| Customer | `customer@groundwork.local` | `SupportDemo!23` |

These are public demo credentials. The seeded data is fictional; do not use these accounts for production.

`seed_demo` creates these accounts and a small set of sample tickets and help content. It is safe to rerun: existing users and tickets are left intact, and sample rows are not duplicated.

## Draft providers

- `AI_PROVIDER=local` (default): retrieves relevant document passages and creates a cited, human-reviewable reply without sending data to an external model.
- `AI_PROVIDER=ollama`: calls a local Ollama server. Set `OLLAMA_URL` and `OLLAMA_MODEL`; install and download the model separately.
- `AI_PROVIDER=openai`: calls the paid OpenAI API using `OPENAI_API_KEY`. This is opt-in and may require API credits.

## API

- `POST /api/login`, `POST /api/logout`, `GET /api/me`
- `GET /api/tickets`, `POST /api/tickets`, `GET /api/tickets/:id`, `PATCH /api/tickets/:id`
- `POST /api/tickets/:id/replies`, `POST /api/tickets/:id/draft`
- `GET /api/jobs/:id`
- `GET /api/documents`, `POST /api/documents`, `DELETE /api/documents/:id`
- `GET /api/events` (server-sent events)

## Development checks

Run the automated Django tests with `.\.venv\Scripts\python.exe manage.py test`. The initial support migration adopts the original SQLite tables without dropping their rows, and creates the same tables and indexes on a new database.

## Deploy a demo on Render

The project includes a Render Blueprint in `render.yaml`. Push the project to a GitHub repository, then create a Blueprint in Render and select that repository. It configures Django, static files, a generated session secret, the local draft provider, and fictional demo content. No OpenAI key is required or committed.

This setup uses Render's free web service and free PostgreSQL. Free web services sleep after 15 minutes without traffic and can take about a minute to wake. Free PostgreSQL databases expire 30 days after creation, so this is a temporary portfolio preview, not durable hosting. Review [Render's free service limits](https://render.com/docs/free) before creating it.

## Notes

The support tables are managed by Django migrations. For a deployed version, add a custom Django user model, invite and password-reset flows, file scanning, stronger request protections, and a separate worker/queue service. The current local draft mode is deliberately extractive: it quotes matching support guidance rather than generating new prose.
