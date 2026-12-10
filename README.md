# Legal AI Assistant — Applied Data Science & AI Capstone

An end-to-end, privacy-first **Legal Contract Auditor and Compliance Assistant**. Users can upload legal documents (PDFs or scanned images) without creating an account. The system extracts text via OCR, vectorizes clauses into Qdrant, audits them against a legal knowledge base using a local Ollama LLM (`llama3.2`), flags compliance risks, and regenerates a compliant contract draft.

---

## 🏗️ System Architecture

```text
[ React Frontend ]  --->  [ FastAPI Backend ]
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
[ SQLite Cache ]       [ PyTesseract OCR ]     [ Local Ollama LLM ]
(Session & Metadata)            │                (Llama 3.2 Audit)
                                ▼                       ▲
                       [ Qdrant Vector DB ] ────────────┘
                 (Contract Chunks + Legal KB)
```

---

## 📂 Repository Structure

```text
Applied_Data_Science_N_AI_Capstone/
├── backend/          # Python FastAPI server, OCR pipeline, Qdrant & Ollama integration
│   └── README.md     # Detailed backend setup & API documentation
├── frontend/         # React web application (User Portal & Admin Vector Inspector)
│   └── README.md     # Detailed frontend setup & UI documentation
└── README.md         # Project overview & quick-start guide (this file)
```

---

## ⚙️ System-Level Prerequisites

Before running the backend or frontend, ensure the following core tools are installed on your machine:

1. **Python 3.10+ & Poetry** (for backend dependency management)
2. **Node.js 18+ & npm** (for React frontend)
3. **Tesseract-OCR Binary** (for extracting text from scanned PDFs/images):
   * **Ubuntu/Debian:** `sudo apt-get update && sudo apt-get install -y tesseract-ocr tesseract-ocr-eng`
   * **macOS:** `brew install tesseract`
   * **Windows:** Install from [UB-Mannheim Tesseract Wiki](https://github.com) and add to System PATH.
4. **Ollama (Local LLM Engine):**
   * Install from [ollama.com](https://ollama.com)
   * Pull the required model:
     ```bash
     ollama pull llama3.2
     ```

---

## 🚀 Quick Start Execution

### 1. Start the Backend Server
See [`backend/README.md`](./backend/README.md) for full configuration details.
```bash
cd backend
poetry install
poetry run uvicorn src.main:app --reload --port 8000
```
* **API Base URL:** `http://localhost:8000`
* **Swagger API Docs:** `http://localhost:8000/docs`

### 2. Start the Frontend Application
Open a new terminal window and see [`frontend/README.md`](./frontend/README.md) for details.
```bash
cd frontend
npm install
npm start
```
* **Web App URL:** `http://localhost:3000`

---

## ✨ Key Features

* **No-Login Session Isolation:** Tracks anonymous user sessions securely via IP + Browser User-Agent SHA-256 hashing.
* **OCR & Vector Pipeline:** Extracts clauses via `pytesseract`, generates embeddings, and stores them in per-document Qdrant collections.
* **Strict Rule-Based Legal Auditing:** Cross-references contract clauses against `legal_knowledgebase` using pre-computed vectors and returns structured JSON violation reports.
* **Admin Vector Inspector:** Displays human-readable text chunks alongside collapsible raw vector embeddings for transparency.
* **Automated Contract Regeneration:** Rewrites flagged clauses to generate a compliant legal draft.
