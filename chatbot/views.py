
import logging
import re

from django.shortcuts import render

from rag.configuration import get_rag_mode



logger = logging.getLogger(__name__)

# Tune this threshold against your retrieval test examples.
MIN_PRODUCTION_SIMILARITY = 0.50
MIN_OFFLINE_SIMILARITY = 0.05


STOP_WORDS = {
    "what", "is", "the", "a", "an", "in", "on", "at",
    "to", "of", "for", "and", "or", "does", "do",
    "did", "how", "when", "where", "which", "who",
    "why", "can", "could", "would", "should", "i",
    "we", "you", "it", "my", "your", "me", "from",
    "about", "please", "tell", "show", "give", "are",
    "was", "were", "be", "been", "being", "there",
    "this", "that", "these", "those", "with",
}


def meaningful_words(text):
    """Extract meaningful words and normalize simple plurals."""

    words = re.findall(r"[a-z0-9]+", text.lower())

    result = set()

    for word in words:

        if word in STOP_WORDS or len(word) < 3:
            continue

        if len(word) > 4 and word.endswith("s"):
            word = word[:-1]

        result.add(word)

    return result


def has_keyword_overlap(question, passage):
    """Additional relevance check for offline lexical retrieval."""

    query_terms = meaningful_words(question)
    passage_terms = meaningful_words(passage)

    return bool(query_terms.intersection(passage_terms))


def prepare_production_matches(results):
    """
    Convert Supabase RPC results into the format
    expected by the chatbot template and Sarvam generator.

    Also removes identical passages from duplicate uploads.
    """

    matches = []
    seen_passages = set()

    for result in results:

        content = (result.get("content") or "").strip()

        similarity = float(result.get("similarity", 0))

        if not content:
            continue

        if similarity < MIN_PRODUCTION_SIMILARITY:
            continue

        # Normalize text to detect duplicate document passages.
        passage_key = re.sub(
            r"\s+",
            " ",
            content
        ).strip().casefold()

        if passage_key in seen_passages:
            continue

        seen_passages.add(passage_key)

        matches.append({
            "chunk_id": result["chunk_id"],
            "document_id": result["document_id"],
            "document_title": result["document_title"],
            "page_number": result["page_number"],
            "text": content,
            "distance": result["distance"],
            "similarity": similarity,
        })

    return matches


def prepare_offline_matches(question, results):
    """Preserve the existing local ChromaDB workflow."""

    matches = []

    for result in results:

        if result["similarity"] < MIN_OFFLINE_SIMILARITY:
            continue

        if not has_keyword_overlap(
            question,
            result["text"],
        ):
            continue

        matches.append(result)

    return matches


def chat(request):
    """Document question answering using the selected RAG backend."""

    question = ""
    matches = []
    answer = None
    error = None
    searched = False
    mode = "offline"

    try:
        mode = get_rag_mode()
    except Exception:
        logger.exception("RAG configuration failed.")
        error = "Application configuration error."

    if request.method == "POST" and error is None:

        question = request.POST.get(
            "question", ""
        ).strip()

        if not question:
            error = "Please enter a question."

        elif len(question) > 500:
            error = "Your question must be 500 characters or fewer."

        else:
            searched = True

            try:
                # Step 1: Generate the query embedding.
                if mode == "sarvam":

                    from rag.embeddings import embed_query
                    from rag.supabase_store import search_chunks

                    query_vector = embed_query(question)

                    # Step 2: Search production Supabase pgvector.
                    results = search_chunks(
                        query_embedding=query_vector,
                        match_count=5,
                    )

                    # Step 3: Prepare and filter source passages.
                    matches = prepare_production_matches(
                        results
                    )

                else:

                 from rag.offline_embeddings import embed_query
                 from rag.vector_store import search_similar_chunks

                 query_vector = embed_query(question)
                 results = search_similar_chunks(
                        query_vector,
                        n_results=5,
                        mode="offline",
                    )

                                # Step 1: Generate the query embedding.
                if mode == "sarvam":

                    from rag.embeddings import embed_query
                    from rag.supabase_store import search_chunks

                    query_vector = embed_query(question)

                    # Step 2: Search production Supabase pgvector.
                    results = search_chunks(
                        query_embedding=query_vector,
                        match_count=5,
                    )

                    # Step 3: Prepare production passages.
                    matches = prepare_production_matches(results)

                else:

                    from rag.offline_embeddings import embed_query
                    from rag.vector_store import search_similar_chunks

                    query_vector = embed_query(question)

                    results = search_similar_chunks(
                        query_vector,
                        n_results=5,
                        mode="offline",
                    )

                    # Prepare offline passages only.
                    matches = prepare_offline_matches(
                        question,
                        results,
                    )

                # Step 4: Generate an answer only when
                # sufficiently relevant document context exists.
                if not matches:

                    error = (
                        "I couldn't find sufficiently relevant "
                        "information in your uploaded documents."
                    )

                elif mode == "sarvam":

                    from rag.generation import generate_answer

                    answer = generate_answer(
                        question,
                        matches,
                    )

            except Exception as exc:
                # Never log exception messages because they may contain
                # authorization headers or API credentials.
                logger.error(
                    "CampusDocs question answering failed. "
                    "Exception type: %s",
                    type(exc).__name__,
                )

                cause = exc.__cause__ or exc.__context__
                seen = set()

                while cause is not None and id(cause) not in seen:
                    seen.add(id(cause))

                    # Log only the exception class, never its message.
                    logger.error(
                        "RAG underlying exception type: %s",
                        type(cause).__name__,
                    )

                    cause = cause.__cause__ or cause.__context__

                error = (
                    "Question answering encountered an error. "
                    "Please try again or check the server logs."
                )

                while cause is not None and id(cause) not in seen:
                    seen.add(id(cause))

                    logger.error(
                        "RAG underlying exception: %s: %s",
                        type(cause).__name__,
                        str(cause),
                    )

                    cause = cause.__cause__ or cause.__context__

                error = (
                    "Question answering encountered an error. "
                    "Please try again or check the server logs."
                )

    return render(
        request,
        "chatbot/chat.html",
        {
            "question": question,
            "matches": matches,
            "answer": answer,
            "error": error,
            "searched": searched,
            "mode": mode,
        },
    )
