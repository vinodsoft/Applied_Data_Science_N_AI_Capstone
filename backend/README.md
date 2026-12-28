---
title: Legal AI Backend
emoji: ⚖️
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 5.20.0
python_version: "3.12"
app_file: app.py 
short_description: FastAPI backend for Legal AI Assistant
pinned: false
---

# Legal AI Assistant

## 1. Project Overview
The Legal AI Assistant is a FastAPI backend for ingesting, structuring, searching,
and analyzing legal documents. It supports PDF, DOC/DOCX, text, and image-based
contracts and uses an LLM to identify legal structure, clauses, provisions, and
required revisions.

Main capabilities:
- Ingest and process legal source documents.
- Split contracts into hierarchical chunks.
- Extract text from PDFs and images using PyMuPDF, OCR, and `Tesseract`.
- Generate embeddings and store vectors in a local Qdrant database.
- Store document metadata and sessions in SQLite.
- Analyze contracts against the legal knowledge base.
- Generate remediation patches and revised DOCX documents.
- Provide per-session model selection and cancellation support.
- Expose REST API endpoints for administration, upload, analysis, and download.

The API entry point is `src/main.py`. It starts at:
- `http://<HOST>:<PORT>/`
- API routes: `http://<HOST>:<PORT>/api/v1/...`

Interactive API documentation is available at:
- http://localhost:8000/docs
- http://localhost:8000/redoc


## 2. System Requirements
Required:
- Linux is recommended and is the environment used for development.
- Python 3.12 or newer. The project declares requires-python >=3.12.
- Poetry 2.0 or newer for the recommended dependency installation method.
- Internet access during initial setup for package and LLM model downloads.
- `Tesseract` OCR executable.
- At least 8 GB of RAM for development with Ollama. 16 GB or more is recommended
  for the default qwen3:4b model and embedding model.
- Approximately 10 GB of free disk space is recommended:
  - Python dependencies and virtual environment.
  - Ollama model storage.
  - Document uploads.
  - SQLite and local Qdrant data.
- One of the following providers:
  - Ollama running locally, or
  - Groq through an OpenAI-compatible API.
  - The code default provider is `hybrid`. It behaves like Ollama for chat unless `LLM_PROVIDER` is exactly `groq` and a Groq API key/client is configured.
- Embeddings are generated locally by `SentenceTransformer` using `EMBEDDING_MODEL`.

Optional:
- NVIDIA GPU with a supported Ollama runtime for faster local LLM inference.
- LibreOffice or another DOCX/PDF rendering tool if extending export features.

The project does not require an external database server. Qdrant local-mode storage
and SQLite are used through files in the project directory.


## 3. Software Dependencies
Python dependencies declared by `pyproject.toml`:
- dotenv 0.9.9
- PyMuPDF 1.28.2
- FastAPI 0.142.2
- Uvicorn 0.54.0
- sentence-transformers 6.1.0
- qdrant-client 1.19.1
- pytesseract 0.3.13
- docx 0.2.4
- python-multipart 0.0.32
- python-docx 1.2.0
- ollama 0.6.3
- openai 3.28.0
- pypdf 7.0.1
- pdf2docx 0.5.13
- pandas 3.1.1

Poetry.lock provides the locked transitive dependency set. The exact package
versions in `pyproject.toml` and `poetry.lock` should be preferred over installing
packages by name with pip.

System dependencies:
- `Tesseract` OCR for image and scanned-document text extraction.
- Poppler or other PDF utilities may be useful where system PDF conversion tools
  are used, although they are not declared as direct Python dependencies.
- Build tools and shared libraries may be required by native dependencies. On
  Debian/Ubuntu, python3-dev, build-essential, and libgl1 are commonly useful.


## 4. Installing System Packages
Ubuntu/Debian:

```bash
sudo apt update
sudo apt install -y python3 python3-dev python3-venv build-essential \
    tesseract-ocr tesseract-ocr-eng libgl1
```

Do not omit tesseract-ocr: OCR processing calls the "tesseract" executable.
Verify it is available:

```bash
tesseract --version
```

Fedora/RHEL:

```bash
sudo dnf install python3 python3-devel gcc gcc-c++ make tesseract
```

Arch Linux:

```bash
sudo pacman -S python base-devel tesseract
```

macOS:

```bash
brew install python@3.12 tesseract
```

Windows:
- Install Python 3.12 or newer from python.org or the Windows Store.
- Install `Tesseract` and add its executable directory to PATH.
- Run commands from PowerShell or Command Prompt.
- Ollama must be installed separately and must be reachable at the configured URL.


## 5. Installing Poetry
Ubuntu/macOS/Windows (user installation):

```bash
python3 -m pip install --user poetry
```

Verify:

```bash
poetry --version
```

Alternative official installer:

```bash
curl -sSL https://install.python-poetry.org | python3 -
```

Make sure the Poetry executable is in PATH.


## 6. Installing Project Dependencies
From the project root:

```bash
cd /var/www/html/Applied_Data_Science_N_AI_Capstone/backend
poetry env use python3.12
poetry install
```

For a standard virtual environment instead of Poetry's environment:

```bash
python3.12 -m venv .venv
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```bash
.venv\Scripts\Activate.ps1
```

Install all locked dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install poetry
poetry install
```

The Poetry lock file is the preferred reproducible installation source. If the
lock file is rejected due to a Python version mismatch, change to Python 3.12
and run poetry install again.


## 7. LLM Requirements
The application supports two configured providers:
- Ollama, using an OpenAI-compatible endpoint.
- Groq, using an OpenAI-compatible endpoint.

The provider is selected with `LLM_PROVIDER` in `.env`.

Recommended Ollama setup:
1. Install Ollama from https://ollama.com/download.
2. Start Ollama. The default URL is http://localhost:11434.
3. Pull the configured chat model:

```bash
ollama pull qwen3:4b
```

4. Confirm the chat model is available:

```bash
ollama list
```

The embedding model is critical. It must return 1024-dimensional vectors because
vector collections are currently created with vector_size=1024.
- Default chat model: qwen3:4b
- Code default embedding model: BAAI/bge-m3, loaded locally by `SentenceTransformer`
- Example `.env` value: EMBEDDING_MODEL=BAAI/bge-m3
- No `ollama pull BAAI/bge-m3` command is required for embeddings
- Ollama API: http://localhost:11434/v1
- Ollama API key placeholder: ollama
- The embedding model is downloaded and cached by Sentence Transformers/Hugging Face on first use

LLM requirements for usable analysis:
- The model must support an OpenAI-compatible chat-completions endpoint.
- The model should follow JSON instructions for document chunking and analysis.
- Larger models produce more reliable legal structure output.
- The chat model is not used for embeddings. The configured embedding model is.
- The embedding dimensions must match the collection dimensions (1024).

Switch to Groq:
- Set LLM_PROVIDER=groq.
- Set GROQ_API_KEY to a valid Groq API key.
- Set GROQ_BASE_URL and GROQ_DEFAULT_MODEL.
- Groq mode only changes the chat provider. Embeddings remain local and are generated by
  the `SentenceTransformer` model configured by `EMBEDDING_MODEL`.

Do not commit real API keys to source control. Before deployment, replace any
sample or live key in `.env` with an environment-injected secret.


## 8. Database Requirements
No separate database server is required.

SQLite:
- Stores sessions, document metadata, contract chunks, revisions, and admin users.
- Database file: `data/sqlitedb/legal_ai_assistant.db`
- Python's built-in sqlite3 module creates the database and tables automatically.
- Ensure the process has read/write access to `data/sqlitedb`.
- Back up this file and `data/uploads` before migration or reinstall.

The first server startup creates missing tables and a default administrator:
- Username: admin
- Password: Admin@123

Change the default password immediately after deployment. The password is only
appropriate for local setup and test environments.

Qdrant:
- Runs in local-file mode through qdrant-client.
- Vector storage path: `data/vectordb`
- Collection name: legal_knowledgebase
- Collection distance: cosine
- Vector size: 1024
- No separate Qdrant server process is required for the default setup.
- Ensure the process has read/write access to `data/vectordb`.
- Delete or recreate the collection after changing vector dimensions or embedding
  models, because old vectors may be incompatible with a different model.

Project directories created automatically at startup:
- `data/raw/acts`
- `data/raw/judgments`
- `data/raw/constitution`
- `data/processed/acts`
- `data/processed/judgments`
- `data/processed/constitution`
- `data/embedding/acts`
- `data/embedding/judgments`
- `data/embedding/constitution`
- `data/uploads`
- `data/vectordb`
- `data/sqlitedb`
- `logs`


## 9. Environment Configuration
Create or update the `.env` file in the project root.

Required local configuration:

```dotenv
PORT=8000
HOST=0.0.0.0
ENV_MODE=development
```

```dotenv
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_API_KEY=ollama
OLLAMA_DEFAULT_MODEL=qwen3:4b
EMBEDDING_MODEL=BAAI/bge-m3
```

```dotenv
MAX_CONVERSATION_HISTORY=6
DB_COLLECTION_NAME=legal_knowledgebase
LLM_PROVIDER=ollama
```

Groq configuration, when used:

```dotenv
LLM_PROVIDER=groq
GROQ_BASE_URL=https://api.groq.com/openai/v1
GROQ_API_KEY=<your-groq-api-key>
GROQ_DEFAULT_MODEL=openai/gpt-oss-20b
```

Configuration notes:
- HOST=0.0.0.0 exposes the server on all interfaces. Use 127.0.0.1 for local-only
  access or place the server behind a firewall/reverse proxy.
- BASE_URL is optional; it defaults to http://localhost:8000/api/v1.
- APP_VERSION is optional; it defaults to 1.
- settings loads `.env` from the process working directory/environment. Start the
  application from the project root to ensure a consistent file location.
- Never publish live Groq, Hugging Face, or other credentials.


## 10. Starting the Application
Activate the environment:

```bash
cd /var/www/html/Applied_Data_Science_N_AI_Capstone/backend
source .venv/bin/activate
```

Start Ollama if it is not already running:

```bash
ollama serve
```

Start the API:

```bash
python src/main.py
```

Or run Uvicorn explicitly:

```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
```

Do not use --reload in production. A production example is:

```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000 --workers 1
```

A browser health check:

```bash
curl http://localhost:8000/
```

Expected success: JSON containing {"success": true, ...}. Exact fields may change
with implementation, but the route should return HTTP 200.


## 11. Basic API Usage
All routes start with /api/v1 when APP_VERSION is 1.

Health:

```bash
curl http://localhost:8000/
```

Admin login:

```bash
curl -X POST http://localhost:8000/api/v1/admin/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"Admin@123"}'
```

List available models:

```bash
curl http://localhost:8000/api/v1/aimodels
```

Upload a document:

```bash
curl -X POST http://localhost:8000/api/v1/upload \
  -F 'file=@/absolute/path/to/contract.pdf'
```

Use valid `session_id` and `document_id` values returned by the API in subsequent
analysis and download requests.

Update an LLM provider API key:

```bash
curl -X POST http://localhost:8000/api/v1/admin/llm-provider/api-key \
  -H 'Content-Type: application/json' \
  -H 'token: <admin-token>' \
  -d '{"name":"groq","api_key":"<groq-api-key>"}'
```

The request body must contain `api_key`. Identify the provider with either `id`
(a positive integer) or `name` (`ollama` or `groq`).

Activate an LLM provider:

```bash
curl -X POST http://localhost:8000/api/v1/admin/llm-provider/activate \
  -H 'Content-Type: application/json' \
  -H 'token: <admin-token>' \
  -d '{"name":"groq"}'
```

The request body must contain either `id` or `name`. Activating one provider
automatically sets every other LLM provider to status `0`, so only one provider
has status `1` at a time.

Main route groups:
- Administration: `/api/v1/admin/login`, `/admin/logout`, `/admin/dashboard`,
  `/admin/knowledgebase`, `/admin/knowledgebase/chunks`, `/admin/knowledgebase/ingest`,
  `/admin/usersessions`, `/admin/contracts`, `/admin/contracts/vectors`,
  `/admin/users/add`, `/admin/users/update`, `/admin/users`,
  `/admin/llm-provider/api-key`, and `/admin/llm-provider/activate`.
- Documents: `/api/v1/doclist`, `/doc-content/{document_id}`, `/upload`, and
  `/api/v1/mydocs` plus `/api/v1/files` static mounts.
- Analysis and export: `/api/v1/analyze`, `/apply_remidiation`,
  `/apply_download`, and `/stop`.
- Model selection: `/api/v1/aimodels` and `/api/v1/set_model`.

Review `src/main.py` for complete request and response schemas.


## 12. Ingesting Knowledge-Base Sources
Place source documents under:

```
`data/raw/acts`
`data/raw/judgments`
`data/raw/constitution`
```

The ingestion process can be triggered through the /api/v1/ingest endpoint.
The pipeline processes documents, creates chunks, generates embeddings locally with
`SentenceTransformer`, writes JSON output in `data/processed` and `data/embedding`,
and stores vectors in the local Qdrant collection.

This operation can be slow and is I/O and model dependent. Allow enough disk
space for the Sentence Transformers model cache and confirm the configured
`EMBEDDING_MODEL` is available on first ingestion.


## 13. Logging and Troubleshooting
Logs are written below the `logs` directory, generally in:
- `logs/main.log`
- `logs/user_doc_pipeline.log`
- `logs/analyser.log`
- `logs/chunker.log`
- provider-specific or module-specific log files

Common issues:

"`Tesseract` is not installed or is not on PATH"
- Install `Tesseract`.
- Run tesseract --version.
- Restart the application after changing PATH.

"Connection refused" to Ollama
- Start Ollama with ollama serve.
- Verify http://localhost:11434/v1 in a browser or API client.
- Verify OLLAMA_BASE_URL points to the running service.

"Model not found"
- Run `ollama pull qwen3:4b` if the chat model is missing.
- Run `ollama list` to verify Ollama chat models.
- For embeddings, verify internet access or the local Hugging Face cache for
  `BAAI/bge-m3`; do not use `ollama pull` for this model.

"Invalid or no vector results"
- Confirm DB_COLLECTION_NAME exists.
- Confirm vector dimensions are 1024.
- Re-run ingestion after changing embedding models.

"Database locked" or file permission errors
- Make `data/sqlitedb` writable by the application user.
- Stop duplicate server processes before database migration or backup.

"Cannot open DOCX/PDF"
- Confirm the file is not corrupt and that python-magic/PyMuPDF supported
  extraction dependencies are available.
- Scanned PDFs require OCR. Page-level OCR quality may require better scans or
  language data.


## 14. Security and Deployment Notes
- CORS is currently configured to allow all origins. Restrict this for production.
- Authentication and session data should be reviewed before internet deployment.
- Change the default admin password.
- Replace every live API key in `.env` with an environment secret.
- Add a reverse proxy (Nginx/Caddy) with HTTPS for internet-facing deployments.
- Do not upload confidential documents to a third-party Groq account unless the
  organization's data policy allows it. Ollama keeps inference local.
- Back up `data/sqlitedb`, `data/vectordb`, `data/uploads`, and `data/processed` regularly.
- Do not expose `data/uploads`, `data/raw`, or `data/vectordb` as public web directories.
- Run the server under a dedicated OS account with least-necessary permissions.


## 15. Directory Map
```text
src/
  main.py                FastAPI entry point and API routes
  config.py              Environment and directory settings
  llm.py                 Ollama and Groq LLM client integration
  pipeline.py            Knowledge-base ingestion pipeline
  user_doc_pipeline.py   Uploaded document parsing pipeline
  contract_chunker.py    Legal document/chunk structure processing
  analyser.py            Contract analysis and remediation
  document_revisions.py  Revised document generation
  document_validator.py  Document validity checks
  db.py                  SQLite metadata and sessions
  vectordb.py            Local Qdrant operations
  ocr.py                 `Tesseract` OCR helper
  admin.py               Admin account/dashboard operations
  logger.py              Logging setup
```

Tests:
- `tests/test_chunker.py` covers chunk generation and document-ID handling.
- `tests/test_pipeline.py` covers cached chunk repair and selected-source ingestion.
- Run the focused unit tests with:

```bash
.venv/bin/python -m unittest tests.test_chunker tests.test_pipeline
```


## 16. Quick Start Summary
```bash
sudo apt update
sudo apt install -y python3-dev python3-venv build-essential tesseract-ocr
```

```bash
cd /var/www/html/Applied_Data_Science_N_AI_Capstone/backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install poetry
poetry install
```

```bash
ollama serve
ollama pull qwen3:4b
# BAAI/bge-m3 is downloaded automatically by SentenceTransformer on first use
```

Create `.env` in the project root using the configuration section above. Then edit it
with the correct provider and credentials:

```bash
python src/main.py
```

Open:
- API: http://localhost:8000/
- Swagger: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Legal Notice
This software assists with document processing and legal analysis. It does not
replace a qualified legal professional. Results should be independently reviewed
for accuracy, completeness, and jurisdiction-specific requirements.
