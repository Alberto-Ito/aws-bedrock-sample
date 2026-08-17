# Local development

This guide runs the UI and API on your machine using the sample local catalog and knowledge base. It does not create or deploy AWS resources such as CDK stacks, Lambda, API Gateway, S3, or CloudFront.

> Chat requests still use Amazon Bedrock. `POST /api/chat` requires valid AWS credentials, Bedrock model access, and `BEDROCK_MODEL_ID`. Without AWS, you can build the UI, run tests, and call `GET /health`, but cannot complete a real chat request.

## Requirements

- Python 3.12+
- Node.js 20+ and npm
- For chat: AWS credentials available to `boto3`, Bedrock access, and a model or inference profile ID

## Setup

From the repository root in PowerShell:

```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env

py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt

cd frontend
npm ci
cd ..
```

Set the minimum configuration in `backend/.env`:

```dotenv
KNOWLEDGE_PROVIDER=local
ALLOWED_ORIGINS=http://localhost:5173
BEDROCK_MODEL_ID=your-model-or-inference-profile-id
```

`KNOWLEDGE_PROVIDER=local` uses `backend/app/knowledge/sample_documents.json`; do not set `BEDROCK_KNOWLEDGE_BASE_ID` in this mode.

## Run

Open two terminals.

```powershell
# API
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
# UI
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://localhost:5173`. The API is available at `http://localhost:8000`, with interactive documentation at `http://localhost:8000/docs`.

## Checks without AWS

```powershell
cd frontend
npm run typecheck
npm run build

cd ..\backend
.\.venv\Scripts\Activate.ps1
$env:BEDROCK_MODEL_ID = "test-model-id"
$env:KNOWLEDGE_PROVIDER = "local"
pytest -q

Invoke-RestMethod http://localhost:8000/health
```

Tests mock Bedrock calls, so they do not require an AWS account.
