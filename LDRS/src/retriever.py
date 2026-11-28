import math
import re
from pathlib import Path

from sentence_transformers import SentenceTransformer
import chromadb

from api_client import LegalAPIClient
from preprocess import load_and_chunk_documents

FIELD_WEIGHTS = {
    "section": 6,
    "act_name": 5,
    "title": 5,
    "domain": 3,
    "legal_provision": 4,
    "applicable_scenarios": 4,
    "landmark_case_law": 2,
    "charges_action": 3,
    "searchable_text": 2,
}
VECTOR_DB_DIR = Path(__file__).resolve().parent.parent / "vector_db"
MIN_SEMANTIC_SIMILARITY = 0.2

class LegalRetriever:
    def __init__(self):
        try:
            self.client = chromadb.PersistentClient(path=str(VECTOR_DB_DIR))
        except Exception:
            try:
                self.client = chromadb.Client()
            except Exception:
                self.client = None
        self.collection_name = "legal_docs"
        self.collection = self._load_collection()
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        self.api_client = LegalAPIClient()
        self._docs_cache = None
        self._document_embeddings = None

    def _load_collection(self):
        try:
            return self.client.get_collection(name=self.collection_name)
        except Exception:
            return None

    def _refresh_collection(self):
        self.collection = self._load_collection()
        return self.collection

    def _load_docs(self):
        if self._docs_cache is None:
            self._docs_cache = load_and_chunk_documents()
        return self._docs_cache

    @staticmethod
    def _tokenize(text):
        return [token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 2]

    @staticmethod
    def _has_query_overlap(query_tokens, text):
        lowered = text.lower()
        return any(token in lowered for token in query_tokens)

    @staticmethod
    def _get_doc_text(doc):
        return str(doc.get("text") or doc.get("raw_text") or doc.get("searchable_text") or "")

    @staticmethod
    def _get_searchable_blob(doc):
        return " ".join(
            str(doc.get(field, ""))
            for field in (
                "section",
                "domain",
                "title",
                "legal_provision",
                "applicable_scenarios",
                "landmark_case_law",
                "charges_action",
                "act_name",
                "searchable_text",
            )
        ).lower()

    @staticmethod
    def _field_tokens(value):
        return set(re.findall(r"[a-z0-9]+", str(value).lower()))

    def _score_doc(self, doc, query, query_tokens):
        searchable_blob = self._get_searchable_blob(doc)
        if not query_tokens:
            return 0.0

        score = 0.0
        matched_tokens = set()

        for token in query_tokens:
            token_score = 0.0
            for field, weight in FIELD_WEIGHTS.items():
                value = doc.get(field, "")
                if value and token in self._field_tokens(value):
                    token_score = max(token_score, float(weight))
            if token_score == 0.0 and token in searchable_blob:
                token_score = 1.0
            if token_score > 0.0:
                matched_tokens.add(token)
                score += token_score

        coverage = len(matched_tokens) / max(len(query_tokens), 1)
        score += coverage * 5.0

        query_text = " ".join(query_tokens)
        exact_phrase_match = bool(query_text and query_text in searchable_blob)
        if exact_phrase_match:
            score += 12.0

        section_value = str(doc.get("section", "")).lower()
        title_value = str(doc.get("title", "")).lower()
        act_value = str(doc.get("act_name", "")).lower()
        if query_text and (query_text in section_value or query_text in title_value or query_text in act_value):
            score += 8.0

        if len(query_tokens) >= 3 and len(matched_tokens) < 2 and not exact_phrase_match:
            return 0.0

        return score

    def _keyword_search(self, query, top_k=5):
        docs = self._load_docs()
        if not docs:
            return []

        query_tokens = self._tokenize(query)

        scored = []
        seen = set()

        for doc in docs:
            text = self._get_doc_text(doc)
            score = self._score_doc(doc, query, query_tokens)
            if score <= 0:
                continue

            key = text.strip()
            if key in seen:
                continue
            seen.add(key)
            scored.append({
                "id": doc["id"],
                "text": key,
                "source": doc.get("source", "local_index"),
                "origin": "keyword",
                "score": score,
            })

        scored.sort(key=lambda item: item.get("score", 0), reverse=True)
        return scored[:top_k]

    @staticmethod
    def _normalize_embedding(embedding):
        values = [float(value) for value in embedding]
        norm = math.sqrt(sum(value * value for value in values))
        return [value / norm for value in values] if norm else []

    def _semantic_search(self, query, top_k=5):
        docs = self._load_docs()
        if not docs:
            return []

        if self._document_embeddings is None:
            search_texts = [doc.get("search_text") or self._get_doc_text(doc) for doc in docs]
            embeddings = self.model.encode(search_texts, show_progress_bar=False)
            self._document_embeddings = [
                self._normalize_embedding(embedding)
                for embedding in embeddings.tolist()
            ]

        query_embedding = self._normalize_embedding(self.model.encode(query).tolist())
        if not query_embedding:
            return []

        scored = []
        for doc, embedding in zip(docs, self._document_embeddings):
            if len(embedding) != len(query_embedding):
                continue
            similarity = sum(query_value * doc_value for query_value, doc_value in zip(query_embedding, embedding))
            if similarity < MIN_SEMANTIC_SIMILARITY:
                continue

            scored.append({
                "id": doc["id"],
                "text": self._get_doc_text(doc).strip(),
                "source": doc.get("source", "local_index"),
                "origin": "local",
                "score": similarity * 10.0,
            })

        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]

    def _local_search(self, query, top_k=5):
        if not self.collection:
            return []

        query_embedding = self.model.encode(query).tolist()
        n_results = max(top_k * 5, 10)
        try:
            vector_results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                include=["documents", "metadatas", "distances"]
            )
        except Exception:
            self._refresh_collection()
            if not self.collection:
                return []
            try:
                vector_results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=n_results,
                    include=["documents", "metadatas", "distances"]
                )
            except Exception:
                return []

        semantic_hits = []
        seen_texts = set()
        query_tokens = self._tokenize(query)

        if vector_results and vector_results["documents"] and vector_results["documents"][0]:
            distances = vector_results.get("distances", [[]])[0] if vector_results.get("distances") else []
            for doc, meta, id_, distance in zip(
                vector_results["documents"][0],
                vector_results["metadatas"][0],
                vector_results["ids"][0],
                distances or [None] * len(vector_results["documents"][0]),
            ):
                cleaned_text = str(meta.get("raw_text") or doc).strip()
                is_close_match = distance is not None and distance <= 0.85
                has_overlap = self._has_query_overlap(query_tokens, cleaned_text)

                if not is_close_match and not has_overlap:
                    continue

                if cleaned_text not in seen_texts:
                    seen_texts.add(cleaned_text)
                    vector_score = 0.0 if distance is None else max(0.0, 1.0 - float(distance)) * 10.0
                    if has_overlap:
                        vector_score += 2.0
                    semantic_hits.append({
                        "id": id_,
                        "text": cleaned_text,
                        "source": meta.get("source", "local_index"),
                        "origin": "local",
                        "score": vector_score,
                    })

        return semantic_hits

    def _filter_api_hits(self, query, hits):
        query_tokens = self._tokenize(query)
        if not query_tokens:
            return []

        filtered = []
        seen = set()
        for hit in hits:
            text = hit.get("text", "").strip()
            if not text or text in seen:
                continue
            if not self._has_query_overlap(query_tokens, text):
                continue
            seen.add(text)
            filtered.append(hit)
        return filtered

    @staticmethod
    def _merge_hits(*hit_groups, top_k=5):
        merged = {}

        for group in hit_groups:
            for hit in group:
                text = hit.get("text", "").strip()
                if not text:
                    continue
                current = merged.get(text)
                if current is None or hit.get("score", 0) > current.get("score", 0):
                    merged[text] = hit

        ranked = sorted(merged.values(), key=lambda item: item.get("score", 0), reverse=True)
        return ranked[:top_k]

    def search(self, query, top_k=5):
        try:
            keyword_hits = self._keyword_search(query, top_k=max(top_k * 5, 10))
            local_hits = self._local_search(query, top_k=max(top_k * 5, 10))
            if len(local_hits) < top_k:
                fallback_hits = self._semantic_search(query, top_k=max(top_k * 5, 10))
                local_hits = self._merge_hits(local_hits, fallback_hits, top_k=max(top_k * 5, 10))
            combined = self._merge_hits(keyword_hits, local_hits, top_k=max(top_k * 5, 10))
        except Exception:
            self._refresh_collection()
            keyword_hits = self._keyword_search(query, top_k=max(top_k * 5, 10))
            local_hits = self._local_search(query, top_k=max(top_k * 5, 10))
            if len(local_hits) < top_k:
                fallback_hits = self._semantic_search(query, top_k=max(top_k * 5, 10))
                local_hits = self._merge_hits(local_hits, fallback_hits, top_k=max(top_k * 5, 10))
            combined = self._merge_hits(keyword_hits, local_hits, top_k=max(top_k * 5, 10))

        if len(combined) < top_k and self.api_client.enabled:
            external_hits = self.api_client.search(query, top_k=top_k - len(combined))
            external_hits = self._filter_api_hits(query, external_hits)
            for hit in external_hits:
                hit["score"] = hit.get("score", 0) + 1.0
            combined = self._merge_hits(combined, external_hits, top_k=max(top_k * 5, 10))

        return combined[:top_k]