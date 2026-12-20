# CampusDocs AI

A document question-answering web application built with Django, Retrieval-Augmented Generation (RAG), Sarvam AI, and Supabase. Users can upload PDF or TXT files, retrieve relevant passages, and ask questions grounded in those documents.

## Project links

- **Live application:** https://campusdocs-ai.onrender.com
- **Source repository:** https://github.com/devendrarongali09-jpg/campusdocs-ai
- **Document workspace:** https://campusdocs-ai.onrender.com/documents/
- **Chat interface:** https://campusdocs-ai.onrender.com/chat/

## Features

- Responsive Django website with a home page, document workspace, and chat interface.
- PDF and TXT upload with extension, empty-file, and 10 MB size validation.
- PDF/TXT text extraction, page tracking, and overlapping text chunking.
- Sarvam `embeddinggemma-2` embeddings (768 dimensions) for document chunks and user questions.
- Persistent document storage in a private Supabase Storage bucket.
- Persistent document metadata and vector chunks in Supabase PostgreSQL with pgvector.
- Similarity-based retrieval through the `match_campusdocs_chunks` database function.
- Sarvam `sarvam-105b-conversations` answer generation using retrieved passages as context.
- Source document and page details are retained with retrieved chunks.
- Refusal when retrieved document context is insufficient.
- WhiteNoise static-file serving and Gunicorn deployment on Render.
- Credentials are read from environment variables and are not included in the repository.

## Technology stack

| Layer | Technology |
|---|---|
| Web framework | Django |
| Language | Python |
| Document parsing | pypdf |
| Chunking | Custom overlapping text chunker |
| Embeddings | Sarvam AI `embeddinggemma-2` |
| Answer generation | Sarvam AI `sarvam-105b-conversations` |
| Vector database | Supabase PostgreSQL with pgvector |
| Original file storage | Private Supabase Storage bucket |
| Local fallback vector store | ChromaDB |
| Static files | WhiteNoise |
| Production application server | Gunicorn |
| Hosting | Render |

## Production RAG workflow

1. A user uploads a PDF or TXT file through `/documents/`.
2. The application validates the extension and file size (maximum 10 MB).
3. The upload is temporarily written to a working directory, then the original file is uploaded to the private Supabase Storage bucket.
4. Text is extracted. PDF page numbers are retained; TXT content is treated as page 1.
5. Text is split into chunks of approximately 1,000 characters with 150-character overlap.
6. Sarvam `embeddinggemma-2` creates a 768-dimensional vector for each chunk.
7. Document metadata is stored in `campusdocs_documents`; chunk text, page details, and vectors are stored in `campusdocs_chunks`.
8. When a user asks a question through `/chat/`, the same embedding model creates a query vector.
9. The application calls the Supabase RPC function `match_campusdocs_chunks` to retrieve the most similar chunks.
10. Retrieved passages are filtered for relevance and passed to Sarvam `sarvam-105b-conversations`.
11. The answer is displayed with retrieved source passages. When sufficient context is not found, the application returns an insufficient-information response rather than intentionally answering from outside knowledge.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the system diagram.

## Repository layout

```text
CampusDocs_AI/
├── chatbot/             # Question-answering view and routes
├── config/              # Django project settings, URLs, WSGI/ASGI
├── documents/           # Upload form, document model, upload workflow
├── rag/                 # Extraction, chunking, embeddings, retrieval, generation
├── static/
│   └── css/             # Application styles
├── templates/           # Home, document workspace, chat templates
├── .env.example         # Environment-variable names with placeholders
├── .gitignore           # Excludes secrets and local data
├── .python-version      # Python version used for deployment
├── manage.py
├── render.yaml          # Render Blueprint configuration
├── requirements.txt     # Production dependencies
└── requirements-local.txt
```

## Environment variables

Set these variables in your local `.env` file and in the hosting provider's private environment settings. Never commit real secret values.

| Variable | Required | Purpose |
|---|---:|---|
| `SARVAM_API_KEY` | Yes for `sarvam` mode | Server-side Sarvam API credential |
| `RAG_MODE` | Yes | `sarvam` for the real Sarvam + Supabase workflow; `offline` for the local fallback |
| `SUPABASE_URL` | Yes for `sarvam` mode | Supabase project URL |
| `SUPABASE_SECRET_KEY` | Yes for `sarvam` mode | Server-side Supabase secret key |
| `SUPABASE_BUCKET` | Yes for `sarvam` mode | Private Storage bucket name; this project uses `campusdocs-documents` |
| `DJANGO_SECRET_KEY` | Yes in production | Django signing key; Render generates this through the Blueprint |
| `DJANGO_DEBUG` | Yes in production | `False` on Render; use `True` for local development |
| `DJANGO_ALLOWED_HOSTS` | Optional | Comma-separated extra allowed hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Optional | Comma-separated extra trusted origins, including scheme |

The repository includes `.env.example` with placeholder values only. Copy it to `.env` and replace placeholders locally. Do not paste secrets into source code, screenshots, issue trackers, or public repositories. The `.env` file is excluded by `.gitignore`.

## Local setup (Windows PowerShell)

### 1. Clone the repository

```powershell
git clone https://github.com/devendrarongali09-jpg/campusdocs-ai.git
cd campusdocs-ai
```

### 2. Create and activate a virtual environment

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation in the current terminal session, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

For the full local setup, including the optional ChromaDB fallback:

```powershell
python -m pip install --upgrade pip
pip install -r requirements-local.txt
```

### 4. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Edit `.env` and configure the values.

For the same full RAG workflow as production, set:

```env
RAG_MODE=sarvam
DJANGO_DEBUG=True
```

Also provide valid `SARVAM_API_KEY`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `SUPABASE_BUCKET` values.

### 5. Apply Django migrations

```powershell
python manage.py migrate
```

### 6. Start the development server

```powershell
python manage.py runserver
```

Open:

- Home: http://127.0.0.1:8000/
- Documents: http://127.0.0.1:8000/documents/
- Chat: http://127.0.0.1:8000/chat/

## RAG modes

### `RAG_MODE=sarvam` (recommended; production mode)

Uses Sarvam embeddings and generation, Supabase Storage, and Supabase pgvector. This is the mode used by the deployed application and should be used locally when verifying feature parity with production. It requires the environment variables listed above and network access to the services.

### `RAG_MODE=offline` (local fallback only)

Uses local ChromaDB and deterministic hashed lexical feature vectors. It is useful for exercising a local workflow without calling Sarvam or Supabase, but it is **not equivalent to semantic embeddings** and should not be presented as the production RAG implementation.

## Supabase production data setup

The production application expects:

- A private Storage bucket named `campusdocs-documents`.
- A `campusdocs_documents` table for document metadata and processing status.
- A `campusdocs_chunks` table for chunk text, page information, and 768-dimensional vectors.
- The pgvector extension.
- The RPC function `match_campusdocs_chunks`, which returns the best matching processed chunks and similarity information.

The deployed project was configured with the schema, RPC function, and vector index before production testing. Do not expose the Supabase secret key in client-side code.

If you already have processed local documents that need to be copied to the configured Supabase project, the repository contains the management command:

```powershell
python manage.py migrate_to_supabase
```

Run this only when the local source documents exist and the Supabase environment is configured. The command is intended for migration; avoid running it repeatedly without checking for existing records.

## Deployment (Render)

The repository root contains `render.yaml`. The Render Blueprint configures a Python web service using:

- Build: install `requirements.txt`, collect static files, and apply migrations.
- Start: Gunicorn serving `config.wsgi:application`.
- Static assets: WhiteNoise.
- RAG mode: `sarvam`.
- Region/plan: Singapore / Free (as configured in the Blueprint).

Create a Blueprint in Render and connect this repository's `main` branch. Set the private values for `SARVAM_API_KEY`, `SUPABASE_URL`, and `SUPABASE_SECRET_KEY` when prompted. The Blueprint generates `DJANGO_SECRET_KEY`; the other non-secret values are in `render.yaml`.

After deployment, verify the service is Live and test the public application. Render's free web service can spin down when idle, so the first request after inactivity may be delayed. Production user documents and vectors are stored in Supabase rather than relying on Render's ephemeral local filesystem.

## Verification and test evidence

The following tests and checks were completed:

| Test | Result |
|---|---|
| Django system check | Passed |
| Automated tests | 32 passed |
| Production document question | Correct 8 PM answer |
| Unsupported question | Insufficient-information response |
| Invalid CSV upload | Rejected with clear error |
| Production TXT upload | Processed and indexed |
| Retrieval after Render restart | Passed |
| Render deployment | Live |
| Local homepage | Verified |

### Screenshots

Ten screenshots are included in `evidence/screenshots/`.

They demonstrate the homepage, document upload, processed documents, grounded answer, retrieved sources, unsupported-question refusal, invalid-file rejection, automated tests, Render deployment, and local homepage.

## Screenshots included in evidence

- [x] 01 Homepage
- [x] 02 Document upload interface
- [x] 03 Processed documents list
- [x] 04 Grounded RAG answer
- [x] 05 Retrieved source passages
- [x] 06 Unsupported-question refusal
- [x] 07 Invalid-file rejection
- [x] 08 Automated tests (32 passed)
- [x] 09 Render deployment
- [x] 10 Local homepage

| Test | Observed result |
|---|---|
| Local Django system check | `python manage.py check` reported no issues |
| Static collection | `collectstatic` completed successfully (132 files copied and 394 post-processed at the time of testing) |
| Production document question | “What time does campus library close?” returned “The campus library closes at 8 PM.” |
| Production unsupported question | “What is the weather in London?” returned an insufficient-information response |
| Production TXT upload | `production_test.txt` was shown as Processed with 1 indexed chunk |
| Production help-desk question | “What are student help desk operating hours?” returned 10 AM to 4 PM and identified `production_test.txt` as a source |
| Persistence after service restart | The help-desk question still retrieved the `production_test.txt` content after the Render service restart |
| Production deployment | Render displayed the service as Live |

### Tests still to record before final submission

The assignment asks for an invalid/unsupported file test and a missing/invalid API-configuration test. Do not claim these are passed unless you run them and keep evidence.

Suggested safe checks:

- Try uploading a clearly unsupported file type (for example `.csv`) through the upload page. Confirm that the form displays a clear validation error and the service remains available.
- Test missing/invalid API configuration only in a separate local test environment or temporary staging service—not by breaking the live production credentials. Confirm the application shows a useful error and does not display credentials.

## Known limitations

- The offline fallback uses hashed lexical vectors, not a trained semantic embedding model. Use `RAG_MODE=sarvam` for the full assignment workflow.
- The production application relies on the configured Sarvam and Supabase services and valid credentials.
- Render's free service can spin down after inactivity.
- Scanned/image-only PDFs may not yield extractable text; password-protected PDFs are rejected.
- The current upload workflow supports PDF and TXT files up to 10 MB.

## Possible future improvements

- Add automated unit and integration tests for parsing, chunking, retrieval thresholds, upload failures, and missing credentials.
- Add authentication, user-level document ownership, and deletion controls.
- Add OCR for scanned PDFs.
- Add document-level access controls and audit logging.
- Add background processing for large document uploads.
- Tune retrieval thresholds using a larger evaluation set and add citation-level answer evaluation.

## Assignment submission checklist

- [x] Source-code repository: https://github.com/devendrarongali09-jpg/campusdocs-ai
- [x] Live website: https://campusdocs-ai.onrender.com
- [x] README with setup and run instructions
- [x] Environment-variable names documented without secret values
- [x] Architecture explanation and diagram: [ARCHITECTURE.md](ARCHITECTURE.md)
- [x] Add final screenshots or a short demo video to the submission
- [x] Evidence of the main workflow locally and after deployment
- [x] Record the invalid-file test
- [x] Local RAG workflow tested successfully.


## Conclusion

CampusDocs AI is a Django-based document assistant that uses Sarvam AI to generate document and query embeddings, Supabase pgvector to retrieve relevant passages, and Sarvam's chat model to generate grounded answers. The original documents and vector records are stored in Supabase, allowing the deployed application to retain its document library across Render service restarts.
