# Strands Chat MVP

A small product-support chat MVP built with React, FastAPI, the Strands Agents SDK, and Amazon Bedrock. The agent searches product knowledge, builds a safe API request, retrieves product data, and validates its answer.

## Stack

- **Frontend:** React, Vite, and TypeScript
- **Backend:** FastAPI, Strands Agents SDK, and Amazon Bedrock
- **Infrastructure:** AWS CDK (Python), Lambda, API Gateway, CloudFront, and S3
- **Knowledge:** local sample documents by default; optional Bedrock Knowledge Base

## Quick start

Requirements: Python 3.12+, Node.js 20+, npm, AWS credentials with Bedrock model access, and a valid `BEDROCK_MODEL_ID`.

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

Set these values in `backend/.env`:

```dotenv
KNOWLEDGE_PROVIDER=local
ALLOWED_ORIGINS=http://localhost:5173
BEDROCK_MODEL_ID=your-model-or-inference-profile-id
```

Run the backend and frontend in separate terminals:

```powershell
# Backend
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Frontend
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://localhost:5173`. The API documentation is at `http://localhost:8000/docs`.

For a fuller local guide, including checks that do not invoke Bedrock, see [README_LOCAL.md](README_LOCAL.md).

## Docker

```bash
export BEDROCK_MODEL_ID="your-model-or-inference-profile-id"
docker compose up --build
```

The frontend runs on port 5173 and the backend on port 8000. Host AWS credentials are passed to the backend when available.

## Tests and build

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
$env:BEDROCK_MODEL_ID = "test-model-id"
$env:KNOWLEDGE_PROVIDER = "local"
pytest -q

cd ..\frontend
npm run typecheck
npm run build
```

Infrastructure tests can be run from `infrastructure` after installing `requirements-dev.txt` with `PYTHONPATH=.`.

## Deployment

Install the AWS CDK CLI, build the frontend, then deploy from `infrastructure`:

```bash
cd frontend && npm run build && cd ../infrastructure
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cdk bootstrap
cdk deploy -c bedrockModelId=$BEDROCK_MODEL_ID -c knowledgeProvider=local
```

Docker must be running because the backend is deployed as a Lambda container image. Deployment creates billable AWS resources; use `cdk destroy` when finished.

## Configuration

| Variable | Purpose |
|---|---|
| `BEDROCK_MODEL_ID` | Required Bedrock model or inference profile ID |
| `KNOWLEDGE_PROVIDER` | `local` or `bedrock` |
| `BEDROCK_KNOWLEDGE_BASE_ID` | Required when using the Bedrock provider |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins |
| `EXTERNAL_API_BASE_URL` | Optional external product API |
| `VITE_API_BASE_URL` | Frontend API URL; defaults to `http://localhost:8000` |

Never commit credentials or local `.env` files.

## MVP limitations

- Chat sessions do not retain conversation history.
- The local catalog is sample data only.
- External API queries are GET-only and allowlisted.
- The frontend API URL is set at build time.

## License

Sample code for demonstration purposes.
