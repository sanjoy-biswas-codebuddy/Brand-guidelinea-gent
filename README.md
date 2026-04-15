# Brand Guidelines

FastAPI app in **`brand-ai-agent/`** serves the UI and API on one origin:

- **`http://127.0.0.1:8010/`** — static HTML UI (`static/index.html`)
- **`POST /generate-brand`** — URL or document → structured JSON + PDF
- **`POST /generate-brand-legacy`** — older multi-field form flow
- **`GET /download-pdf/{id}`** — PDF download after generation

## Run

```powershell
cd brand-ai-agent
pip install -r requirements.txt
python -m playwright install chromium
python -m uvicorn api.main:app --reload --host 127.0.0.1 --port 8010
```

Open **http://127.0.0.1:8010** in your browser.

Set `OPENAI_API_KEY` in `brand-ai-agent/.env`.

If you still see a `web/` folder with a few locked files under `node_modules`, close editors using it and delete the folder manually (the Next.js app was removed from this repo).
