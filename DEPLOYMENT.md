# Deployment

Host: **Streamlit Community Cloud** (free). Login: **Google**, limited to an
email allow-list. Docker is for running the same app locally in a container.

## 1. Choose how to run locally

`app.py` is closed unless one of these is true:

- **No login (development):** add `ALLOW_OPEN_MODE=true` to `.env`.
- **Google login:** follow step 2.

## 2. Create the Google login (no billing account needed)

1. Open <https://console.cloud.google.com/> and create a project.
2. **Google Auth Platform → Branding:** app name, support email, contact email.
3. **Audience:** External, status *Testing*. Add each employee under **Test users**.
4. **Clients → Create client → Web application.**
   Authorised redirect URI: `http://localhost:8501/oauth2callback`
5. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill
   in the client ID, client secret and a random cookie secret:
   `python -c "import secrets; print(secrets.token_hex(32))"`
6. In `.env`: `ALLOWED_EMPLOYEE_EMAILS=you@gmail.com`
7. `pip install -r requirements.txt` then `streamlit run app.py`

## 3. Docker (local)

Start Docker Desktop, then:

```bash
docker compose up --build            # http://localhost:8501
docker compose run --rm ingest       # only if the Supabase tables are missing
```

## 4. Streamlit Community Cloud

1. Push the branch to GitHub.
2. At <https://share.streamlit.io> choose **Create app**: your repository,
   branch `phase-3-deployment`, main file `app.py`.
3. **Advanced settings:** Python 3.11. Paste your secrets (TOML):

```toml
GOOGLE_API_KEY = "..."
JINA_API_KEY = "..."
SUPABASE_DB_URL = "..."
LLM_PROVIDER = "gemini"
GUARDRAIL_PROVIDER = "llm"
ALLOWED_EMPLOYEE_EMAILS = "you@gmail.com"

[auth]
redirect_uri = "https://YOUR-APP.streamlit.app/oauth2callback"
cookie_secret = "a-new-random-value"

[auth.google]
client_id = "..."
client_secret = "..."
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"
```

   Keep the plain keys **above** `[auth]`. Do not set `ALLOW_OPEN_MODE` here.
4. Deploy, then add `https://YOUR-APP.streamlit.app/oauth2callback` to the
   Google client's redirect URIs.
5. If you use `LLM_PROVIDER = "litellm"`, also add `GROQ_API_KEY` (and
   `OPENAI_API_KEY` if an OpenAI fallback is listed).

Ingestion does not run on the host. The app reads the Supabase tables you
built from your own machine with `python ingest.py`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| "Login is not configured, so the app is closed" | Add `[auth]` secrets, or `ALLOW_OPEN_MODE=true` locally |
| `redirect_uri_mismatch` | The URI in secrets and in the Google client must match exactly, ending `/oauth2callback` |
| Logged in but "isn't on the approved employee list" | Add the email to `ALLOWED_EMPLOYEE_EMAILS` and reboot the app |
| Google refuses the account | Add it under **Test users** |
| "table ... is missing or empty" | Run `python ingest.py`; check `SUPABASE_DB_URL` |
| Database connection errors after idle time | Restore the paused project in Supabase |

## Known limits

- Each user has a separate answer cache, used only for the first question of a conversation.
- Chat memory and the cache are lost when the app restarts.
- Free-tier limits of Gemini, Jina and Supabase apply to all users together.
