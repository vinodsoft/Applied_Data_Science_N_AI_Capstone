# Legal AI Assistant Frontend

## Overview

Legal AI Assistant Frontend is a React and TypeScript application for reviewing legal contracts, running AI-assisted compliance analysis, applying selected remediation patches, and administering the legal knowledgebase.

The application has two areas:

- **Workspace**: upload/select a contract, inspect PDF and extracted text, run compliance analysis, review citations and anomalies, and download a remediated document.
- **Admin dashboard**: authenticate with an administrator account and manage dashboard metrics, knowledgebase records, visitor sessions, contracts, and administrator users.

The frontend communicates with a backend under `/api/v1` and is built with Vite.

## Technology stack

### Runtime dependencies

- **React 19 / React DOM** - application UI and state management
- **TypeScript** - typed application code
- **Vite** - development server, environment loading, proxying, and production builds
- **Axios** - JSON, multipart, and file API requests
- **React-PDF / PDF.js** - PDF rendering, pages, text layer, and annotation layer
- **Tailwind CSS 4** - utility-first styling
- **Base UI** - accessible UI primitives
- **Shadcn-style project components** - local, project-adapted UI components
- **Lucide React / Tabler Icons** - icons
- **Shiki** - code rendering/highlighting support
- **@fontsource-variable/geist** - Geist web font

### Development dependencies

- Vite React plugin
- TypeScript
- ESLint and React Hooks/Refresh plugins
- Tailwind CSS Vite plugin
- PostCSS and Autoprefixer
- React and Node.js type definitions

## Project structure

```text
.
├── src/
│   ├── App.tsx                 # Global application state and workspace/dashboard routing
│   ├── main.tsx                # React entry point
│   ├── index.css               # Global Tailwind and application styles
│   ├── App.css                 # Application-specific styles
│   ├── assets/                 # Static assets
│   ├── components/             # Project components and local UI composition
│   ├── hooks/                  # Reusable React hooks
│   ├── lib/                    # Project utilities and parsing/highlighting helpers
│   └── services/               # Axios client and backend API functions
├── public/                     # Public static files, when present
├── .env.development            # Local development environment configuration
├── .env.production             # Production environment configuration
├── vite.config.ts              # Vite aliases and local API proxy
├── tsconfig.app.json           # Application TypeScript settings
├── tsconfig.node.json          # Vite/config TypeScript settings
├── components.json             # Local shadcn/Base UI configuration
└── package.json                # Scripts and dependencies
```

The `@/` import alias is configured to point to `src/`.

## Prerequisites

- Node.js 20 or newer is recommended
- npm
- A backend API available at `http://localhost:8000` by default
- A modern browser with PDF and streaming response support

## Installation

1. Clone or copy the project.

```bash
cd /var/www/html/Applied_Data_Science_N_AI_Capstone/frontend
```

2. Install dependencies.

```bash
npm install
```

For a lockfile-based, reproducible install, use:

```bash
npm ci
```

## Environment configuration

Vite variables must use the `VITE_` prefix.

### Development: `.env.development`

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api/v1/
VITE_BACKEND_TARGET=http://localhost:8000
VITE_MAX_FILE_SIZE_MB=5
VITE_ALLOWED_TYPES=application/pdf,image/jpeg,image/png
```

### Production: `.env.production`

```dotenv
VITE_API_BASE_URL=http://localhost:8000/api/v1/
VITE_MAX_FILE_SIZE_MB=5
VITE_ALLOWED_TYPES=application/pdf,image/jpeg,image/png
```

| Variable | Purpose |
| --- | --- |
| `VITE_API_BASE_URL` | Base URL used by Axios and the document-analysis streaming request. |
| `VITE_BACKEND_TARGET` | Backend origin used by the Vite development proxy. |
| `VITE_MAX_FILE_SIZE_MB` | Maximum client-side upload size shown and enforced in the upload form. |
| `VITE_ALLOWED_TYPES` | Comma-separated MIME types accepted for document upload. |

For a deployed frontend, set `VITE_API_BASE_URL` to the public backend URL or a same-origin API base such as `/api/v1/`.

> Environment values are bundled into the browser build. Do not place secrets or private API keys in `VITE_*` variables.

## Running locally

Start the backend first, then start the frontend:

```bash
npm run dev
```

Vite will print the local URL, normally `http://localhost:5173`.

The development server proxies `/api/v1` to `VITE_BACKEND_TARGET` (default `http://localhost:8000`). Proxy behavior is defined in `vite.config.ts`.

## Build and validation

Build the production bundle:

```bash
npm run build
```

Preview the production bundle:

```bash
npm run preview
```

Run the configured lint checks:

```bash
npm run lint
```

## Global configuration

### API client

[src/services/ApiClient.ts](src/services/ApiClient.ts) creates one Axios instance with:

- `VITE_API_BASE_URL` or `http://localhost:8000/api/v1/` as the base URL
- `application/json` as the default content type
- `Authorization: <token>` for requests when `token` exists in browser local storage
- `ai-model: <model>` for requests when `selected_ai_model` exists in local storage

The analysis stream is opened directly with `fetch` instead of Axios so server-sent stream messages can be read progressively.

### Browser local-storage state

The frontend uses browser local storage for session and preference state:

| Key | Purpose |
| --- | --- |
| `token` | Administrator authentication token. |
| `admin_id` | Logged-in administrator ID. |
| `admin_name` | Display name for the admin dashboard. |
| `selected_ai_model` | Selected AI model sent to the backend. |

Active dashboard navigation is also saved in browser `sessionStorage` under `admin_active_menu` and is cleared on logout.

Clearing these values logs the administrator out or resets model selection.

### Vite aliases and proxy

[vite.config.ts](vite.config.ts) defines:

- `@` as an alias for `src/`
- `/api/v1` proxy forwarding to the configured backend target during development
- origin rewriting and disabled backend TLS verification for local development

### PDF.js

The left document panel sets the PDF.js worker to `pdfjs-dist/build/pdf.worker.min.mjs` through `pdfjs.GlobalWorkerOptions.workerSrc`.

## Backend API

The default API origin is `http://localhost:8000/api/v1/`.

API methods are centralized in [src/services/FileService.ts](src/services/FileService.ts).

### Authentication and administration

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/admin/login` | Log in an administrator. |
| POST | `/admin/logout` | End an administrator session. |
| GET | `/admin/dashboard` | Fetch dashboard counts and active LLM configuration. |
| POST | `/admin/llm-provider/api-key` | Update a provider API key using `{ name, api_key }`; refresh the dashboard after success. |
| POST | `/admin/llm-provider/activate` | Activate an LLM provider using `{ name }`; refresh the dashboard after success. |
| POST | `/admin/knowledgebase` | Fetch paginated knowledgebase source metadata. |
| POST | `/admin/knowledgebase/ingest` | Stream knowledgebase ingestion progress for selected document IDs. |
| POST | `/admin/knowledgebase/chunks` | Fetch paginated chunks for a knowledgebase document. |
| POST | `/admin/usersessions` | Fetch paginated visitor sessions. |
| POST | `/admin/users` | Fetch paginated administrator users. |
| POST | `/admin/users/add` | Add an administrator user. |
| POST | `/admin/users/update` | Update an administrator user. |
| POST | `/admin/contracts` | Fetch uploaded contract records. |
| POST | `/admin/contracts/vectors` | Fetch paginated contract vector records. |

### Workspace and AI

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/aimodels` | Retrieve available model providers and models. |
| POST | `/set_model` | Set the active AI model. |
| POST | `/upload` | Upload a PDF or accepted image file. |
| GET | `/doclist` | Retrieve documents available to the current session. |
| GET | `/mydocs/{fileName}` | Download a document as a browser blob. |
| GET | `/doc-content/{documentId}?page={page}` | Retrieve extracted content for a document page. |
| POST | `/analyze` | Run or stream document analysis; Axios and streaming variants are implemented in `FileService`. |
| POST | `/apply_remidiation` | Apply selected remediation patches. |
| POST | `/apply_download` | Generate the remediated downloadable document. |
| POST | `/stop` | Stop document analysis or remediation processing. |

The streamed `/analyze` request carries `Accept: text/event-stream`, `document_id` in the JSON body, and `ai-model` from local storage when available.

## Component purposes

The components in `src/components/` are project-created components. They compose the workspace and administration features; reusable UI primitives under `src/components/ui/` are excluded from this list.

### Application shell

- **App** - Holds workspace/dashboard selection, selected document, analysis citations, patch selection, login state, and administrator identity.
- **Header** - Displays the workspace header and login/logout entry points.
- **Footer** - Hosts the AI model selector and bulk remediation actions.
- **FooterAction** - Applies selected patches and downloads the remediated contract.
- **LoginDialog** - Collects administrator credentials and stores the returned authentication state.

### Contract workspace

- **LeftPanel** - Lists uploaded documents, renders the PDF or extracted page content, and handles raw/PDF view and document/page navigation.
- **UploadDocumentForm** - Validates and uploads PDF or image documents using the configured size and MIME settings.
- **CurrentDocumentView** - Provides document-current-view presentation used by the workspace.
- **RightHeader** - Starts/stops streaming analysis, displays severity counters, captures citation events, and opens the compliance report.
- **RightPanel** - Displays filtered compliance anomalies, clauses, risks, evidence, and patch-selection controls.
- **SelectedPatch** - Represents or renders remediation information for a selected patch.
- **LegalReasoningPopover** - Shows streaming analysis/progress reasoning messages.
- **StatusAlert** - Presents status or operation feedback.
- **TaskForm** - Provides task/input controls for the contract workflow.
- **ModelSelector** - Retrieves model choices and saves the selected model in local storage.
- **ComplianceReportDialog** - Displays the complete compliance report returned by analysis.
- **CompliancePdfDownload** - Provides the PDF-oriented compliance report download action.

### Administration

- **Dashboard** - Switches among administrator dashboard sections and provides the admin layout.
- **Sidebar** - Provides the dashboard navigation menu and administrator identity context.
- **AdminHeader** - Displays the active admin section and admin header controls.
- **AdminDashboard** - Displays knowledgebase, sessions, uploads, users, LLM provider, and model summary cards. The LLM details table allows API-key updates and provider activation, then refreshes dashboard data after successful operations.
- **AdminKnowledgebase** - Lists knowledgebase records, inspects document chunks, and ingests selected documents through the paginated admin table.
- **AdminVisitors** - Lists visitor/session activity through the paginated admin table.
- **AdminContracts** - Lists uploaded contracts and can open contract vector details.
- **AdminUsers** - Lists administrator users and opens add/edit controls.
- **AddAdminUserDialog** - Adds or updates an administrator user.
- **admin-table** - Shared project pagination/data-table implementation for admin screens.
- **admin-table-config** - Defines admin table columns, formatting, and pagination options.

### Services and hooks

- **ApiClient** - Shared configured Axios client and request interceptors.
- **FileService** - Typed API contract and all backend request methods.
- **useApi** - Tracks loading/error/upload progress while executing an Axios API function.
- **use-highlighted-code** - Provides code-highlight state or behavior for project rendering.

## Main application flow

1. The app starts in the workspace unless an administrator token exists in local storage.
2. The user uploads or selects a document.
3. The left panel retrieves document metadata, page text, and the PDF file.
4. The user runs analysis for the selected document.
5. The frontend reads `/analyze` stream messages incrementally.
6. Citation messages populate severity counters and the right panel anomaly cards.
7. The user selects remediation patches.
8. `FooterAction` sends selected patches to the backend and can download the generated document.
9. Administrators can log in to the dashboard to inspect records and system statistics.
10. From the LLM details table, administrators can update a provider API key or activate a provider; successful actions reload the dashboard data.

## Notes

- The backend must allow browser CORS or be routed through the Vite proxy/same-origin deployment.
- `.env.production` currently points to the backend through `localhost:8000`; update it for the actual production API host.
- Uploaded document metadata, authentication, AI-model selection, and session state are expected to come from the backend.
- Restart Vite after changing `.env.development` or `.env.production` files.
