# CampusDocs AI — Final Submission Evidence Checklist

## Project links

- GitHub: https://github.com/devendrarongali09-jpg/campusdocs-ai
- Live site: https://campusdocs-ai.onrender.com
- Documents: https://campusdocs-ai.onrender.com/documents/
- Chat: https://campusdocs-ai.onrender.com/chat/

## Screenshots to include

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

## Assignment-required tests

- [x] In-scope question answered from a document (8 PM library answer)
- [x] Unsupported question refused (London weather)
- [x] Production TXT upload processed and indexed
- [x] Production retrieval still worked after Render service restart
- [x] Invalid/unsupported file produces a clear validation error

## Submission text

**Project:** CampusDocs AI — AI-powered document question-answering application using RAG.

**Repository:** https://github.com/devendrarongali09-jpg/campusdocs-ai

**Live URL:** https://campusdocs-ai.onrender.com

**Technology stack:** Python, Django, Sarvam AI, Supabase PostgreSQL/pgvector, Supabase Storage, WhiteNoise, Gunicorn, and Render.

**RAG summary:** PDF/TXT files are validated, extracted, and split into overlapping chunks. Sarvam `embeddinggemma-2` generates 768-dimensional embeddings. Supabase pgvector retrieves relevant passages for a user question. Sarvam `sarvam-105b-conversations` generates a response from the retrieved context. The application refuses questions when the available document context is insufficient.

**Storage and deployment:** Uploaded source files and vector data are persisted in Supabase. The Django application is deployed on Render with private environment variables.

## Final security review

- [x] Confirm `.env` is not tracked by Git.
- [x] Confirm no API keys or Supabase secrets appear in screenshots, README, or commit history.
- [x] Confirm only placeholder values are present in `.env.example`.
- [x] Keep the replacement Sarvam API key private.
