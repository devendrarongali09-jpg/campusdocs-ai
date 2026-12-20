# CampusDocs AI — Architecture

## Production architecture diagram

```mermaid
flowchart TB
    U["User browser"]
    R["Render HTTPS web service"]
    W["Gunicorn + Django"]
    UI["Django pages and views<br/>Home · Documents · Chat"]
    V["WhiteNoise<br/>Static CSS/assets"]

    U -->|HTTP request| R
    R --> W
    W --> UI
    W --> V
    V -->|CSS and static assets| U

    subgraph UPLOAD["Document upload path"]
        D1["PDF or TXT upload<br/>max 10 MB"]
        D2["Validate file<br/>extension, size, empty content"]
        D3["Temporary working file"]
        D4["Extract text and page numbers<br/>pypdf / TXT reader"]
        D5["Chunk text<br/>~1,000 chars · 150 overlap"]
        E1["Sarvam EmbeddingGemma 2<br/>768-dimensional vectors"]
        S1[("Supabase private Storage<br/>original PDF/TXT")]
        P1[("Supabase PostgreSQL<br/>campusdocs_documents")]
        P2[("campusdocs_chunks<br/>content · page · vector(768)")]

        D1 --> D2 --> D3 --> D4 --> D5 --> E1
        D3 --> S1
        D2 --> P1
        E1 --> P2
        D5 --> P2
        P1 -->|document_id| P2
    end

    UI -->|Upload| D1

    subgraph QUERY["Question answering path"]
        Q1["User question"]
        Q2["Sarvam EmbeddingGemma 2<br/>query vector · 768 dimensions"]
        Q3["Supabase RPC<br/>match_campusdocs_chunks"]
        Q4["Filter relevant matches<br/>similarity threshold + deduplication"]
        Q5["Sarvam 105B Conversations<br/>answer from retrieved context"]
        Q6["Answer + source passages<br/>or insufficient-context response"]
        Q1 --> Q2 --> Q3 --> Q4 --> Q5 --> Q6
    end

    UI -->|Question| Q1
    P2 --> Q3
    Q6 -->|Answer and sources| U

    ENV["Render private environment variables<br/>Sarvam key · Supabase URL/key · Django key"]
    ENV -.-> W
    ENV -.-> E1
    ENV -.-> Q2
    ENV -.-> Q5
```

## Component responsibilities

| Component | Responsibility |
|---|---|
| Django (`config`, `documents`, `chatbot`) | Routes, pages, upload workflow, chat request handling, validation, and error messages |
| `rag/services.py` | PDF/TXT extraction, page tracking, chunk creation |
| `rag/embeddings.py` | Calls Sarvam `embeddinggemma-2` for document and query vectors |
| `rag/supabase_store.py` | Private Storage uploads, metadata/chunk writes, and vector search RPC |
| Supabase Storage | Persistent original document files |
| Supabase PostgreSQL + pgvector | Document metadata, text chunks, 768D vectors, similarity retrieval |
| `rag/generation.py` | Calls Sarvam `sarvam-105b-conversations` with retrieved context |
| WhiteNoise | Serves collected static assets |
| Gunicorn | Runs the Django WSGI application in production |
| Render | Hosts the deployed Django service and injects private environment variables |

## Production upload sequence

1. The browser submits a PDF/TXT file to `/documents/`.
2. Django validates extension, file size, and empty-file status.
3. The file is temporarily saved for parsing and uploaded to the private Supabase Storage bucket.
4. The application extracts text and page metadata.
5. The text is divided into overlapping chunks.
6. Sarvam generates one 768-dimensional embedding per chunk.
7. Document metadata and chunk vectors are persisted in Supabase.
8. The document status is updated to `processed` only after successful indexing.

## Production question sequence

1. The browser submits a question to `/chat/`.
2. Sarvam generates a 768-dimensional query vector.
3. Django calls `match_campusdocs_chunks` in Supabase.
4. Results are filtered using the production similarity threshold and duplicate passages are removed.
5. If no sufficiently relevant passages remain, the UI returns an insufficient-information message.
6. Otherwise, Django sends the question and retrieved passages to Sarvam's `sarvam-105b-conversations` model.
7. The generated answer and retrieved source passages are rendered to the user.

## Local fallback

When `RAG_MODE=offline`, the project can use ChromaDB with deterministic hashed lexical feature vectors. This fallback avoids external embedding calls but is not semantic embedding retrieval. The full assignment workflow and the deployed service use `RAG_MODE=sarvam`.
