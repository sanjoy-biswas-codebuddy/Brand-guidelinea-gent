# Brand AI Agent

`brand-ai-agent` is a production-ready Python project that uses the Agno framework, OpenAI models, and ReportLab to generate a brand guideline PDF from project inputs.

## Project Structure

```text
brand-ai-agent/
├── agents/
│   ├── requirement_analyzer.py
│   ├── competitor_research.py
│   ├── brand_strategy.py
│   └── design_system.py
├── tools/
│   └── pdf_generator.py
├── api/
│   └── main.py
├── app.py
├── requirements.txt
├── .env.example
└── README.md
```

## What Each File Does

- `agents/requirement_analyzer.py`: extracts a structured project summary from BRD, SRS, and custom requirements.
- `agents/competitor_research.py`: analyzes competitor brands and identifies whitespace opportunities.
- `agents/brand_strategy.py`: creates the brand overview, target audience, brand personality, voice, and positioning.
- `agents/design_system.py`: creates the design system recommendations including color, typography, logo, UI, iconography, and principles.
- `tools/pdf_generator.py`: generates `brand_guideline.pdf` using ReportLab.
- `api/main.py`: exposes the FastAPI service and `POST /generate-brand`.
- `app.py`: orchestrates the agent workflow end-to-end.
- `requirements.txt`: Python dependencies.
- `.env.example`: required environment variables.

## Setup With UV

Install UV:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Create a virtual environment:

```powershell
cd C:\sanjoy\Brand-guidelinea-gent\brand-ai-agent
uv venv --python 3.12
```

Activate the environment:

```powershell
.venv\Scripts\activate
```

Install dependencies:

```powershell
uv pip install -r requirements.txt
```

## Environment Variables

Create a `.env` file from `.env.example` and set:

```env
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4.1-mini
```

## Run From Terminal

Example run:

```powershell
cd C:\sanjoy\Brand-guidelinea-gent\brand-ai-agent
python app.py
```

This runs the orchestrator step by step:

1. Requirement Analyzer
2. Competitor Research
3. Brand Strategy
4. Design System
5. PDF generation

The output PDF is saved as `brand_guideline.pdf`.

## Example Python Run Script

You can also run the orchestrator directly in Python:

```python
from app import BrandInput, generate_brand_guideline

request = BrandInput(
    project_name="Nova Health",
    target_users="Busy professionals looking for quick digital health support",
    competitors=["Headspace", "Calm", "betterhelp.com"],
    goal="Create a trustworthy and premium digital health brand",
    brd="Nova Health is a digital health platform focused on trust and speed.",
    srs="The product should support onboarding, personalization, and engagement.",
    custom_requirements="The brand should feel calm, premium, and modern.",
)

result = generate_brand_guideline(request)
print(result["message"])
print(result["pdf_file"])
```

## Run The API

Start the FastAPI server:

```powershell
cd C:\sanjoy\Brand-guidelinea-gent\brand-ai-agent
uvicorn api.main:app --reload
```

API endpoint:

- `POST /generate-brand`

Request body:

```json
{
  "project_name": "Nova Health",
  "target_users": "Busy professionals looking for quick digital health support",
  "competitors": ["Headspace", "Calm", "betterhelp.com"],
  "goal": "Create a trustworthy and premium digital health brand"
}
```

Response:

```json
{
  "message": "Brand guideline generated",
  "pdf_file": "C:\\sanjoy\\Brand-guidelinea-gent\\brand-ai-agent\\brand_guideline.pdf"
}
```

## Notes

- The project uses `Agent` from Agno and `OpenAIResponses` for each specialized agent.
- OpenAI credentials are loaded through environment variables.
- The code is organized so each agent has a single responsibility and can be tested independently.
