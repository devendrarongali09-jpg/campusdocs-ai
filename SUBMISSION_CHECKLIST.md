# CampusDocs AI — Final Submission Evidence Checklist

## Project links

- GitHub: https://github.com/devendrarongali09-jpg/campusdocs-ai
- Live site: https://campusdocs-ai.onrender.com
- Documents: https://campusdocs-ai.onrender.com/documents/
- Chat: https://campusdocs-ai.onrender.com/chat/

## Screenshots to include

- [ ] Homepage on local machine
- [ ] Document upload page on local machine
- [ ] Local chat: a document-grounded answer
- [ ] Local chat: an unsupported question refusal
- [ ] Render service showing Live status and deployed commit
- [ ] Production document list showing a processed PDF/TXT and chunk count
- [ ] Production chat answer with source passage visible
- [ ] Production unsupported-question refusal
- [ ] Production persistence test after service restart

## Assignment-required tests

- [x] In-scope question answered from a document (8 PM library answer)
- [x] Unsupported question refused (London weather)
- [x] Production TXT upload processed and indexed
- [x] Production retrieval still worked after Render service restart
- [ ] Invalid/unsupported file produces a clear validation error
- [ ] Missing/invalid Sarvam configuration is handled without exposing credentials (test only in a safe local/staging environment)

## Submission text

**Project:** CampusDocs AI — AI-powered document question-answering application using RAG.

**Repository:** https://github.com/devendrarongali09-jpg/campusdocs-ai

**Live URL:** https://campusdocs-ai.onrender.com

**Technology stack:** Python, Django, Sarvam AI, Supabase PostgreSQL/pgvector, Supabase Storage, WhiteNoise, Gunicorn, and Render.

**RAG summary:** PDF/TXT files are validated, extracted, and split into overlapping chunks. Sarvam `embeddinggemma-2` generates 768-dimensional embeddings. Supabase pgvector retrieves relevant passages for a user question. Sarvam `sarvam-105b-conversations` generates a response from the retrieved context. The application refuses questions when the available document context is insufficient.

**Storage and deployment:** Uploaded source files and vector data are persisted in Supabase. The Django application is deployed on Render with private environment variables.

## Final security review

- [ ] Confirm `.env` is not tracked by Git.
- [ ] Confirm no API keys or Supabase secrets appear in screenshots, README, or commit history.
- [ ] Confirm only placeholder values are present in `.env.example`.
- [ ] Keep the replacement Sarvam API key private.
