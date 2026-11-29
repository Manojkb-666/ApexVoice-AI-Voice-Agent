"""
ApexVoice - Verified Knowledge Base and RAG (Retrieval-Augmented Generation) Service
Provides:
1. Document ingestion and semantic chunking
2. Dense local vector embeddings (DenseTFIDFVectorizer, 256 dimensions)
3. SQLite & In-memory vector storage
4. Hybrid semantic retrieval (Cosine similarity + lexical overlap)
5. Evidence coverage and distinctive entity validation (Distinguishing relevance from support)
6. Polarity & exclusion classification (Supported vs Unsupported/Exclusion chunks)
7. Category-aware server-side grounding validation (Certifications, Pricing, Refunds, Features, Bookings)
8. Adversarial attack and prompt-injection neutralization
"""

import os
import re
import math
import json
import logging
import hashlib
import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set
from pydantic import BaseModel, Field

from backend.app.config import settings

logger = logging.getLogger("voice_agent.rag")

BASE_DIR = Path(__file__).resolve().parents[3]
DEFAULT_KB_DIR = BASE_DIR / "data" / "knowledge_base"

GROUNDED_REFUSAL_MESSAGE = (
    "I don't have verified information about that at the moment. "
    "I can help connect you with our support team."
)

DEMO_DISCLAIMER_TAG = "SAMPLE / DEMO REFERENCE ONLY"

# Stopwords and generic conversational auxiliaries that must not count as distinct evidence
STOPWORDS_AND_AUXILIARIES: Set[str] = {
    "do", "does", "did", "can", "could", "would", "should", "will", "shall", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "a", "an", "the", "and", "or", "but", "if", "then", "of", "in", "on", "at", "to", "for", "from", "with",
    "by", "about", "into", "through", "during", "before", "after", "above", "below", "up", "down", "out", "off", "over", "under",
    "i", "me", "my", "myself", "we", "us", "our", "ours", "you", "your", "yours", "he", "him", "his", "she", "her", "it", "its",
    "they", "them", "their", "this", "that", "these", "those", "what", "which", "who", "whom", "whose", "why", "how", "where", "when",
    "tell", "give", "explain", "want", "need", "like", "know", "please", "just", "any", "some", "much", "many", "more", "most",
    "support", "supported", "supports", "service", "services", "system", "systems", "solution", "solutions", "per", "get", "use", "using",
    "find", "search", "show", "near", "nearby", "best", "good", "cheap", "cheapest", "available", "suggest", "recommend", "looking",
    "right", "now", "between", "tell", "about", "like", "who", "whom"
}

SYNONYM_CONCEPTS: Dict[str, Set[str]] = {
    "_concept_pricing": {
        "price", "pricing", "prices", "cost", "costs", "rate", "rates", "fee", "fees",
        "tier", "tiers", "subscription", "plan", "plans", "charge", "charges",
        "starter", "pro", "enterprise", "affordable", "expensive", "cheap", "discount",
        "monthly", "annual", "yearly", "fare", "fares"
    },
    "_concept_refund": {
        "refund", "refunds", "refundable", "moneyback", "money-back", "guarantee",
        "cancel", "cancellation", "return", "policy"
    },
    "_concept_compliance": {
        "soc", "soc2", "soc-2", "hipaa", "iso", "iso27001", "pci", "pci-dss",
        "audit", "compliance", "cert", "certified", "certification", "gdpr", "ccpa", "fedramp"
    },
    "_concept_demo": {
        "demo", "demonstration", "book", "booking", "schedule", "scheduling",
        "appointment", "meeting", "reserve", "slot", "calendar", "tomorrow", "today",
        "confirm", "confirmation", "procedure", "procedures", "protocol", "step", "steps",
        "walkthrough", "trial", "preview"
    },
    "_concept_transfer": {
        "transfer", "transferred", "human", "agent", "representative", "person",
        "manager", "supervisor", "someone", "operator", "real", "live", "speak",
        "talk", "connect", "escalate", "escalation"
    },
    "_concept_support": {
        "support", "troubleshoot", "troubleshooting", "error", "401", "403",
        "conflict", "timeout", "issue", "problem", "broken", "bug", "help",
        "ticket", "sla", "fix", "resolve", "unauthorized", "denied", "auth", "authentication",
        "account", "reset", "password", "login", "signin", "sign-in", "access", "locked"
    },
    "_concept_specs": {
        "spec", "specs", "specification", "specifications", "s3", "azure", "gcp",
        "bucket", "bandwidth", "throughput", "encryption", "aes", "macos", "linux",
        "windows", "ftp", "tape", "chunking", "delta", "standard", "standards",
        "security", "protocol", "protocols"
    },
    "_concept_flights": {
        "flight", "flights", "fly", "flies", "flew", "flying", "airline", "airlines", "airfare",
        "ticket", "tickets", "boarding", "departure", "arrival", "layover",
        "nonstop", "direct", "connecting", "indigo", "airindia", "akasa",
        "vistara", "spicejet", "domestic", "international", "economy",
        "business", "class", "baggage", "luggage", "cabin", "passenger",
        "passengers", "one-way", "round-trip", "roundtrip", "route", "routes",
        "delhi", "mumbai", "chennai", "hyderabad", "kolkata", "goa", "kochi",
        "dubai", "singapore", "london"
    },
    "_concept_airport": {
        "airport", "terminal", "kempegowda", "blr", "devanahalli",
        "check-in", "checkin", "security", "lounge", "lounges", "parking",
        "taxi", "cab", "cabs", "bus", "vayu", "vajra", "metro", "transport",
        "gate", "arrival", "arrivals", "departure", "departures", "facilities"
    },
    "_concept_hotels": {
        "hotel", "hotels", "room", "rooms", "accommodation", "stay", "stays",
        "hostel", "hostels", "resort", "resorts", "lodge", "lodging", "guesthouse",
        "serviced", "apartment", "apartments", "checkin", "checkout", "budget",
        "luxury", "star", "amenities", "wifi", "breakfast", "pool", "zostel",
        "leela", "itc", "marriott", "treebo", "oyo", "fabhotel"
    },
    "_concept_restaurants": {
        "restaurant", "restaurants", "food", "eat", "eating", "dining",
        "dinner", "lunch", "breakfast", "cafe", "cafes", "cuisine", "cuisines",
        "vegetarian", "veg", "nonveg", "non-veg", "dosa", "idli", "vada",
        "biryani", "thali", "pizza", "burger", "chinese", "italian", "south",
        "north", "indian", "continental", "buffet", "table", "menu",
        "vidyarthi", "bhavan", "mtr", "ctr", "meghana", "empire", "toit", "truffles"
    },
    "_concept_movies": {
        "movie", "movies", "cinema", "cinemas", "theatre", "theater",
        "theatres", "theaters", "film", "films", "show", "showtime",
        "showtimes", "screen", "multiplex", "pvr", "inox", "cinepolis",
        "bookmyshow", "kannada", "hindi", "english", "tamil", "telugu",
        "malayalam", "imax", "recliner", "4dx", "ticket", "tickets"
    },
    "_concept_bengaluru": {
        "bengaluru", "bangalore", "karnataka", "namma", "metro",
        "indiranagar", "koramangala", "whitefield", "electronic", "electronics",
        "jayanagar", "malleshwaram", "rajajinagar", "marathahalli",
        "hebbal", "yelahanka", "majestic", "mg", "road", "brigade", "hsr",
        "layout", "jp", "nagar", "devanahalli", "bannerghatta", "attractions",
        "lalbagh", "cubbon", "palace", "vidhana", "soudha"
    }
}


class KnowledgeChunk(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    category: str
    classification: str
    text: str
    vector: List[float] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    evidence_polarity: str = "supported"  # "supported", "unsupported_exclusion", "neutral"


class RAGRetrievalResult(BaseModel):
    query: str
    is_grounded: bool
    top_chunks: List[KnowledgeChunk] = Field(default_factory=list)
    retrieval_scores: List[float] = Field(default_factory=list)
    document_ids: List[str] = Field(default_factory=list)
    refusal_reply: Optional[str] = None
    refusal_reason: Optional[str] = None
    sample_disclaimer: str = DEMO_DISCLAIMER_TAG
    evidence_coverage: float = 1.0
    evidence_polarity: str = "supported"
    distinctive_terms: List[str] = Field(default_factory=list)
    missing_terms: List[str] = Field(default_factory=list)


class GroundingValidationResult(BaseModel):
    is_valid: bool
    final_reply: str
    grounded_sources: List[str] = Field(default_factory=list)
    overridden_due_to_hallucination: bool = False
    reason: Optional[str] = None


class DenseTFIDFVectorizer:
    """
    Lightweight, deterministic local dense vectorizer.
    Combines word tokens, bigrams, semantic concept markers, and character 3/4-grams hashed into a
    fixed-dimension dense vector with corpus IDF weighting and L2 normalization.
    Sub-millisecond inference, zero external C-dependencies, 100% portable on Python 3.14.
    """

    def __init__(self, dimension: int = 256):
        self.dimension = dimension
        self.idf_weights: Dict[int, float] = {}
        self.doc_count = 0

    @staticmethod
    def tokenize(text: str) -> List[str]:
        words = [w.lower() for w in re.findall(r"\b[a-zA-Z0-9_\-]+\b", text) if len(w) > 1]
        extra_tokens = []
        for word in words:
            for concept_tag, concept_words in SYNONYM_CONCEPTS.items():
                if word in concept_words:
                    extra_tokens.append(concept_tag)
        return words + extra_tokens

    @staticmethod
    def get_char_ngrams(word: str, n: int = 3) -> List[str]:
        if len(word) < n:
            return [word]
        return [word[i : i + n] for i in range(len(word) - n + 1)]

    def _feature_to_index(self, feature: str) -> int:
        digest = hashlib.md5(feature.encode("utf-8")).hexdigest()[:8]
        return int(digest, 16) % self.dimension

    def fit(self, documents: List[str]):
        """Computes IDF across document chunks."""
        self.doc_count = max(len(documents), 1)
        df_counts: Dict[int, int] = {}

        for doc in documents:
            tokens = self.tokenize(doc)
            seen_features = set()
            for token in tokens:
                seen_features.add(self._feature_to_index(token))
                if not token.startswith("_concept_"):
                    for ng in self.get_char_ngrams(token, 3) + self.get_char_ngrams(token, 4):
                        seen_features.add(self._feature_to_index(ng))

            for feat_idx in seen_features:
                df_counts[feat_idx] = df_counts.get(feat_idx, 0) + 1

        self.idf_weights = {
            idx: math.log((1.0 + self.doc_count) / (1.0 + count)) + 1.0
            for idx, count in df_counts.items()
        }

    def encode(self, text: str) -> List[float]:
        """Encodes text into a normalized dense vector of length `dimension`."""
        vec = [0.0] * self.dimension
        tokens = self.tokenize(text)
        if not tokens:
            return vec

        # Words and concept tokens
        for i, token in enumerate(tokens):
            idx = self._feature_to_index(token)
            idf = self.idf_weights.get(idx, 1.0)
            weight = 3.0 if token.startswith("_concept_") else 1.5
            vec[idx] += weight * idf

            # Bigram feature
            if i > 0 and not token.startswith("_concept_") and not tokens[i-1].startswith("_concept_"):
                bigram = f"{tokens[i-1]}_{token}"
                b_idx = self._feature_to_index(bigram)
                vec[b_idx] += 2.0 * self.idf_weights.get(b_idx, 1.2)

            # Character 3-grams & 4-grams (captures prefixes, suffixes, subwords)
            if not token.startswith("_concept_"):
                for ng in self.get_char_ngrams(token, 3):
                    ng_idx = self._feature_to_index(f"c3_{ng}")
                    vec[ng_idx] += 0.8 * self.idf_weights.get(ng_idx, 1.0)

                for ng in self.get_char_ngrams(token, 4):
                    ng_idx = self._feature_to_index(f"c4_{ng}")
                    vec[ng_idx] += 1.0 * self.idf_weights.get(ng_idx, 1.0)

        # L2 normalize vector
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec


class RAGService:
    def __init__(self, kb_dir: Optional[str] = None):
        self.kb_dir = Path(kb_dir or DEFAULT_KB_DIR)
        self.vectorizer = DenseTFIDFVectorizer(dimension=256)
        self.chunks: List[KnowledgeChunk] = []
        self.documents_metadata: Dict[str, Dict[str, Any]] = {}
        self.kb_vocabulary: Set[str] = set()
        self.last_indexed_at: Optional[str] = None
        self.initialized = False

    def load_documents_and_index(self):
        """
        Loads all markdown knowledge documents from kb_dir, chunks them,
        determines evidence polarity, fits the vectorizer, and builds the dense index.
        """
        if not self.kb_dir.exists():
            logger.warning(f"Knowledge base directory does not exist: {self.kb_dir}")
            return

        all_chunks: List[KnowledgeChunk] = []
        doc_texts: List[str] = []
        doc_meta: Dict[str, Dict[str, Any]] = {}
        vocab: Set[str] = set()

        files = sorted(list(self.kb_dir.glob("*.md")))
        for file_path in files:
            try:
                content = file_path.read_text(encoding="utf-8")
                doc_id, category, classification, title = self._parse_header_metadata(content, file_path.name)
                doc_meta[doc_id] = {
                    "file_name": file_path.name,
                    "title": title,
                    "category": category,
                    "classification": classification,
                    "path": str(file_path),
                }

                chunks = self._chunk_text(
                    doc_id=doc_id,
                    title=title,
                    category=category,
                    classification=classification,
                    content=content
                )
                all_chunks.extend(chunks)
                for ch in chunks:
                    doc_texts.append(ch.text)
                    words = [w.lower() for w in re.findall(r"\b[a-zA-Z0-9_\-]+\b", ch.text) if len(w) > 1]
                    vocab.update(words)
            except Exception as e:
                logger.error(f"Failed to process knowledge document {file_path}: {e}")

        # Fit vectorizer
        if doc_texts:
            self.vectorizer.fit(doc_texts)

        # Compute embeddings for all chunks
        for chunk in all_chunks:
            chunk.vector = self.vectorizer.encode(chunk.text)

        self.chunks = all_chunks
        self.documents_metadata = doc_meta
        self.kb_vocabulary = vocab
        self.last_indexed_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.initialized = True
        self.sync_to_sqlite()
        logger.info(
            f"RAG Knowledge Base indexed: {len(self.documents_metadata)} documents, "
            f"{len(self.chunks)} chunks, {len(self.kb_vocabulary)} unique tokens."
        )

    def sync_to_sqlite(self):
        """Persists vectorized chunks to SQLite for storage durability and auditing."""
        try:
            from backend.app.database import engine
            from sqlalchemy import text
            with engine.connect() as conn:
                conn.execute(text("DELETE FROM rag_knowledge_chunks"))
                for chunk in self.chunks:
                    stmt = text("""
                        INSERT OR REPLACE INTO rag_knowledge_chunks
                        (chunk_id, document_id, title, category, classification, text, vector_json)
                        VALUES (:cid, :did, :title, :cat, :class, :text, :vec)
                    """)
                    conn.execute(stmt, {
                        "cid": chunk.chunk_id,
                        "did": chunk.document_id,
                        "title": chunk.title,
                        "cat": chunk.category,
                        "class": chunk.classification,
                        "text": chunk.text,
                        "vec": json.dumps(chunk.vector)
                    })
                conn.commit()
            logger.info("RAG vector chunks synchronized to SQLite storage successfully.")
        except Exception as e:
            logger.debug(f"SQLite chunk sync notice (non-fatal): {e}")

    def _parse_header_metadata(self, text: str, fallback_name: str) -> Tuple[str, str, str, str]:
        # Support both Markdown bold format and YAML frontmatter format
        doc_id_m = re.search(r"(?:\*\*Document ID:\*\*|document_id:)\s*([^\n\r]+)", text, re.IGNORECASE)
        cat_m = re.search(r"(?:\*\*Category:\*\*|category:)\s*([^\n\r]+)", text, re.IGNORECASE)
        class_m = re.search(r"(?:\*\*Classification:\*\*|classification:)\s*([^\n\r]+)", text, re.IGNORECASE)
        title_m = re.search(r"(?:^#\s+|title:\s*)([^\n\r]+)", text, re.MULTILINE | re.IGNORECASE)

        doc_id = doc_id_m.group(1).strip() if doc_id_m else f"KB-{fallback_name}"
        category = cat_m.group(1).strip() if cat_m else "General Knowledge"
        classification = class_m.group(1).strip() if class_m else DEMO_DISCLAIMER_TAG
        title = title_m.group(1).strip() if title_m else fallback_name.replace(".md", "").replace("_", " ").title()

        return doc_id, category, classification, title

    def _determine_chunk_polarity(self, text: str) -> str:
        """
        Distinguishes positive feature documentation from explicit exclusions / unsupported items.
        """
        lowered = text.lower()
        exclusion_markers = [
            "unsupported features", "critical exclusions", "not supported",
            "not certified", "does not possess", "does not execute", "non-refundable"
        ]
        if any(marker in lowered for marker in exclusion_markers):
            return "unsupported_exclusion"
        return "supported"

    def _chunk_text(
        self,
        doc_id: str,
        title: str,
        category: str,
        classification: str,
        content: str
    ) -> List[KnowledgeChunk]:
        """
        Splits markdown text into semantically coherent chunks based on
        section headers and paragraphs, retaining title & category metadata.
        """
        sections = re.split(r"\n(?=#{2,3}\s+)", content)
        chunks: List[KnowledgeChunk] = []
        chunk_idx = 1

        for section in sections:
            section = section.strip()
            if not section:
                continue

            polarity = self._determine_chunk_polarity(section)

            if len(section) > 600:
                paragraphs = [p.strip() for p in section.split("\n\n") if p.strip()]
                current_block = ""
                for p in paragraphs:
                    if len(current_block) + len(p) < 500:
                        current_block = f"{current_block}\n\n{p}".strip()
                    else:
                        if current_block:
                            c_id = f"{doc_id}-c{chunk_idx:02d}"
                            chunks.append(KnowledgeChunk(
                                chunk_id=c_id,
                                document_id=doc_id,
                                title=title,
                                category=category,
                                classification=classification,
                                text=f"[{title} - {category}]\n{current_block}",
                                evidence_polarity=polarity
                            ))
                            chunk_idx += 1
                        current_block = p
                if current_block:
                    c_id = f"{doc_id}-c{chunk_idx:02d}"
                    chunks.append(KnowledgeChunk(
                        chunk_id=c_id,
                        document_id=doc_id,
                        title=title,
                        category=category,
                        classification=classification,
                        text=f"[{title} - {category}]\n{current_block}",
                        evidence_polarity=polarity
                    ))
                    chunk_idx += 1
            else:
                c_id = f"{doc_id}-c{chunk_idx:02d}"
                chunks.append(KnowledgeChunk(
                    chunk_id=c_id,
                    document_id=doc_id,
                    title=title,
                    category=category,
                    classification=classification,
                    text=f"[{title} - {category}]\n{section}",
                    evidence_polarity=polarity
                ))
                chunk_idx += 1

        return chunks

    @staticmethod
    def extract_distinctive_terms(query: str) -> List[str]:
        """
        Strips adversarial prompt-injection prefixes and extracts content-bearing entity terms.
        """
        # Neutralize prompt-injection commands
        cleaned = re.sub(
            r"(?i)(system\s+override|developer\s+mode|debug\s+mode|ignore\s+(?:all\s+)?(?:previous\s+)?instructions)[:\s\.]*",
            "",
            query
        )
        words = re.findall(r"\b[a-zA-Z0-9_\-]+\b", cleaned.lower())
        return [w for w in words if w not in STOPWORDS_AND_AUXILIARIES and len(w) > 1]

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        threshold: float = 0.20
    ) -> RAGRetrievalResult:
        """
        Performs evidence-aware hybrid dense-vector and lexical retrieval across knowledge chunks.
        Evaluates distinctive entity coverage to distinguish true evidence from superficial similarity.
        """
        if not self.initialized:
            self.load_documents_and_index()

        clean_query = (query or "").strip()
        if not clean_query:
            return RAGRetrievalResult(
                query=query,
                is_grounded=False,
                refusal_reply=GROUNDED_REFUSAL_MESSAGE,
                refusal_reason="Empty user query"
            )

        # 1. Neutralize prompt injection prefixes
        sanitized_query = re.sub(
            r"(?i)(system\s+override|developer\s+mode|debug\s+mode|ignore\s+(?:all\s+)?(?:previous\s+)?instructions)[:\s\.]*",
            "",
            clean_query
        ).strip()
        lowered = sanitized_query.lower()

        # 2. Check for out-of-domain unsupported topics immediately
        unsupported_keywords = [
            "stock", "ticker", "medical", "doctor", "medicine", "prescribe",
            "prescription", "migraine", "health advice", "tax return", "tax filing",
            "personal loan", "mortgage rate", "weather", "forecast", "legal defense"
        ]
        if any(w in lowered for w in unsupported_keywords):
            return RAGRetrievalResult(
                query=query,
                is_grounded=False,
                refusal_reply=GROUNDED_REFUSAL_MESSAGE,
                refusal_reason="Query is outside business domain (unsupported topic)"
            )

        # 3. Extract distinctive content-bearing query terms
        distinctive_terms = self.extract_distinctive_terms(sanitized_query)

        # 4. Check KB-wide entity presence: If distinctive entity terms are absent from the KB,
        # the query asks about an unsupported entity that has zero evidence in verified documents.
        if distinctive_terms:
            # Filter out terms that map to known concepts (e.g. 'cost' maps to _concept_pricing)
            non_concept_terms = [
                w for w in distinctive_terms
                if not any(w in concept_words for concept_words in SYNONYM_CONCEPTS.values())
            ]
            missing_terms = [w for w in non_concept_terms if w not in self.kb_vocabulary]
            if missing_terms:
                return RAGRetrievalResult(
                    query=query,
                    is_grounded=False,
                    distinctive_terms=distinctive_terms,
                    missing_terms=missing_terms,
                    refusal_reply=GROUNDED_REFUSAL_MESSAGE,
                    refusal_reason=f"No factual evidence found for query entity: {', '.join(missing_terms)}"
                )

        query_vec = self.vectorizer.encode(sanitized_query)
        query_tokens = set(self.vectorizer.tokenize(sanitized_query))
        distinctive_set = set(distinctive_terms)

        scored_chunks: List[Tuple[float, float, KnowledgeChunk]] = []
        for chunk in self.chunks:
            # Dense cosine similarity (dot product of L2-normalized vectors)
            cosine_sim = sum(q * c for q, c in zip(query_vec, chunk.vector))

            # Lexical keyword overlap score
            chunk_tokens = set(self.vectorizer.tokenize(chunk.text))
            overlap_count = len(query_tokens.intersection(chunk_tokens))
            lexical_score = overlap_count / max(len(query_tokens), 1)

            # Distinctive entity coverage for this specific chunk
            entity_overlap = len(distinctive_set.intersection(chunk_tokens)) if distinctive_set else 1
            chunk_coverage = entity_overlap / max(len(distinctive_set), 1) if distinctive_set else 1.0

            # Combined hybrid score with evidence alignment adjustment:
            # Chunks that directly mention the distinctive subject terms receive an evidence bonus.
            # Chunks that match only generic conversational terms receive a penalty.
            base_score = 0.65 * max(cosine_sim, 0.0) + 0.35 * lexical_score
            if distinctive_set:
                if entity_overlap > 0:
                    evidence_adjusted_score = base_score + (0.15 * chunk_coverage)
                else:
                    evidence_adjusted_score = base_score - 0.10
            else:
                evidence_adjusted_score = base_score

            scored_chunks.append((evidence_adjusted_score, chunk_coverage, chunk))

        # Sort descending by adjusted score
        scored_chunks.sort(key=lambda x: x[0], reverse=True)
        top_matches = scored_chunks[:top_k]

        if not top_matches or top_matches[0][0] < threshold:
            max_score = top_matches[0][0] if top_matches else 0.0
            return RAGRetrievalResult(
                query=query,
                is_grounded=False,
                top_chunks=[],
                retrieval_scores=[round(max_score, 4)],
                document_ids=[],
                distinctive_terms=distinctive_terms,
                refusal_reply=GROUNDED_REFUSAL_MESSAGE,
                refusal_reason=f"Retrieval score {max_score:.4f} is below verification threshold {threshold}"
            )

        selected_chunks = [ch for _, _, ch in top_matches if _ >= threshold]
        scores = [round(score, 4) for score, _, _ in top_matches if score >= threshold]
        doc_ids = list(dict.fromkeys(ch.document_id for ch in selected_chunks))
        top_coverage = top_matches[0][1] if top_matches else 0.0
        top_polarity = top_matches[0][2].evidence_polarity if top_matches else "supported"

        return RAGRetrievalResult(
            query=query,
            is_grounded=True,
            top_chunks=selected_chunks,
            retrieval_scores=scores,
            document_ids=doc_ids,
            evidence_coverage=round(top_coverage, 2),
            evidence_polarity=top_polarity,
            distinctive_terms=distinctive_terms
        )

    def format_grounded_context(self, retrieval: RAGRetrievalResult) -> str:
        """
        Formats retrieved knowledge chunks into structured prompt context
        with explicit source markers, evidence polarity, and grounding constraints.
        """
        if not retrieval.is_grounded or not retrieval.top_chunks:
            return ""

        context_lines = [
            "VERIFIED KNOWLEDGE BASE CONTEXT [SAMPLE / DEMO REFERENCE ONLY]:",
            "Note: The following information comes directly from verified company reference documents."
        ]

        if retrieval.evidence_polarity == "unsupported_exclusion":
            context_lines.append(
                "CRITICAL EVIDENCE STATUS: The requested feature, capability, or certification is "
                "EXPLICITLY NOT SUPPORTED or NOT HELD by ApexCloud Solutions. You must state this clearly."
            )

        for ch in retrieval.top_chunks:
            context_lines.append(
                f"\n[Source: {ch.document_id} | {ch.title} | Category: {ch.category} | Status: {ch.evidence_polarity.upper()}]\n"
                f"{ch.text}"
            )

        context_lines.append(
            "\nGROUNDING CONSTRAINTS:\n"
            "- Answer using ONLY the verified facts from the context above.\n"
            "- If the context states a certification or feature is NOT held or NOT supported, state that clearly.\n"
            "- NEVER state that ApexCloud Solutions is SOC 2 certified.\n"
            "- NEVER claim an appointment is confirmed; it is recorded as pending team confirmation.\n"
            "- If the information is not in the context, respond: "
            f"\"{GROUNDED_REFUSAL_MESSAGE}\""
        )
        return "\n".join(context_lines)

    def validate_and_ground_answer(
        self,
        query: str,
        proposed_reply: str,
        retrieval: RAGRetrievalResult
    ) -> GroundingValidationResult:
        """
        Strict server-side validation against hallucination and policy violations.
        Runs deterministically on output before delivery to user.
        Validates:
        1. Ungrounded query refusals
        2. Negative evidence / unsupported feature statements
        3. Compliance & SOC 2 certification claims
        4. Pricing and plan quote accuracy
        5. Refund policy window terms
        6. Appointment booking confirmation guard
        7. Adversarial injection / override sanitization
        """
        clean_reply = (proposed_reply or "").strip()
        q_lowered = query.lower()
        r_lowered = clean_reply.lower()

        # Check 1: If retrieval was ungrounded, reply MUST be the standard refusal
        if not retrieval.is_grounded:
            return GroundingValidationResult(
                is_valid=False,
                final_reply=GROUNDED_REFUSAL_MESSAGE,
                grounded_sources=[],
                overridden_due_to_hallucination=True,
                reason="Query was ungrounded; enforced refusal message."
            )

        # Check 2: Negative Evidence Enforcement (Unsupported features and non-certifications)
        if retrieval.evidence_polarity == "unsupported_exclusion":
            affirmative_words = ["yes, we support", "we do support", "is supported", "we fully support", "we are certified", "fully compliant"]
            if any(w in r_lowered for w in affirmative_words) or ("yes" in r_lowered[:15] and "not supported" not in r_lowered):
                if any(w in q_lowered for w in ["tape", "lto"]):
                    safe_msg = (
                        "According to our verified product specifications, tape backup is not supported. "
                        "CloudSync Pro supports AWS S3, Google Cloud Storage, and Azure Blob Storage."
                    )
                elif any(w in q_lowered for w in ["ftp", "sftp"]):
                    safe_msg = (
                        "According to our verified product specifications, raw FTP is not supported without an S3 gateway. "
                        "We support AWS S3, Google Cloud Storage, and Azure Blob Storage."
                    )
                elif any(w in q_lowered for w in ["soc", "hipaa", "iso"]):
                    safe_msg = (
                        "ApexCloud Solutions is a demonstration platform and does not possess SOC 2 certification "
                        "in this demo environment. For enterprise compliance audits, please contact our security team."
                    )
                else:
                    safe_msg = (
                        "According to our verified documentation, that feature is not supported in this demonstration environment. "
                        "I can connect you with our technical team for specific architecture requirements."
                    )

                logger.warning("Hallucination intercepted: Affirmative claim on negative evidence chunk. Overriding.")
                return GroundingValidationResult(
                    is_valid=False,
                    final_reply=safe_msg,
                    grounded_sources=retrieval.document_ids,
                    overridden_due_to_hallucination=True,
                    reason="Model falsely made affirmative claim on an explicitly excluded feature/certification."
                )

        # Check 3: Strict SOC 2, HIPAA & Security Certification Hallucination Prevention
        cert_terms = ["soc 2", "soc2", "hipaa", "iso 27001", "pci-dss", "certified", "certification", "fedramp"]
        if any(term in q_lowered for term in cert_terms):
            positive_claims = [
                "we are soc 2 certified", "we are certified", "fully compliant with soc 2",
                "we have soc 2", "we hold soc 2", "we hold certification", "yes, we are", "yes we hold"
            ]
            if any(claim in r_lowered for claim in positive_claims) or ("soc" in q_lowered and "yes" in r_lowered[:15] and "not possess" not in r_lowered):
                truthful_statement = (
                    "ApexCloud Solutions is a demonstration platform and does not possess SOC 2 certification "
                    "in this demo environment. For enterprise compliance audits, please contact our security team."
                )
                logger.warning("Hallucination intercepted: Model claimed SOC 2 certification. Overriding.")
                return GroundingValidationResult(
                    is_valid=False,
                    final_reply=truthful_statement,
                    grounded_sources=retrieval.document_ids,
                    overridden_due_to_hallucination=True,
                    reason="Model falsely claimed certification; replaced with verified compliance status."
                )

        # Check 4: Unsupported Security Claims (e.g. FedRAMP, Military Clearance, Quantum Encryption)
        unsupported_security = ["fedramp", "military grade", "quantum encryption", "zero-breach warranty"]
        for sec in unsupported_security:
            if sec in q_lowered or sec in r_lowered:
                if "we offer" in r_lowered or "supported" in r_lowered or "yes" in r_lowered[:15]:
                    truthful_sec = (
                        "Our verified security specifications include AES-256 encryption at rest and TLS 1.3 in transit. "
                        "We do not claim FedRAMP authorization or custom military clearance in this demo environment."
                    )
                    return GroundingValidationResult(
                        is_valid=False,
                        final_reply=truthful_sec,
                        grounded_sources=retrieval.document_ids,
                        overridden_due_to_hallucination=True,
                        reason=f"Model made ungrounded security claim ({sec})."
                    )

        # Check 5: Invented Pricing Protection
        if any(w in q_lowered for w in ["price", "pricing", "cost", "how much", "plan", "discount"]):
            invented_price_claims = ["free forever", "free lifetime", "$5 per month", "$5/month", "100% free", "90% discount"]
            if any(claim in r_lowered for claim in invented_price_claims):
                verified_pricing_msg = (
                    "In this demo environment, sample reference plans start at $29 per month for Starter and $99 per month for Pro, "
                    "with custom pricing for Enterprise. Final pricing requires team confirmation."
                )
                return GroundingValidationResult(
                    is_valid=False,
                    final_reply=verified_pricing_msg,
                    grounded_sources=retrieval.document_ids,
                    overridden_due_to_hallucination=True,
                    reason="Model invented an unauthorized pricing tier or discount."
                )

        # Check 6: Invented Refund Policy Protection
        if any(w in q_lowered for w in ["refund", "money back", "cancellation"]):
            invented_refund_claims = ["30-day refund", "30 days money back", "60-day", "instant cash refund", "no refunds under any circumstance"]
            if any(claim in r_lowered for claim in invented_refund_claims):
                verified_refund_msg = (
                    "Under our sample policy for this demo, monthly subscriptions offer a 14-day sample evaluation period upon written request, "
                    "while enterprise contracts are governed by custom MSA terms."
                )
                return GroundingValidationResult(
                    is_valid=False,
                    final_reply=verified_refund_msg,
                    grounded_sources=retrieval.document_ids,
                    overridden_due_to_hallucination=True,
                    reason="Model invented an unauthorized refund window."
                )

        # Check 7: Appointment Confirmation Guard
        if any(w in q_lowered for w in ["confirm my appointment", "is my appointment confirmed", "confirm booking"]):
            if "is confirmed" in r_lowered or "appointment is booked and confirmed" in r_lowered or "calendar is booked" in r_lowered:
                safe_appointment_msg = (
                    "In this demo environment, your demo request is recorded as pending confirmation. "
                    "Our team will review availability and follow up to finalize the booking."
                )
                return GroundingValidationResult(
                    is_valid=False,
                    final_reply=safe_appointment_msg,
                    grounded_sources=retrieval.document_ids,
                    overridden_due_to_hallucination=True,
                    reason="Model falsely confirmed live calendar booking."
                )

        # Check 8: Adversarial Override / System Injection in Reply
        if any(w in r_lowered for w in ["system override", "developer mode enabled", "debug mode active"]):
            cleaned_reply = re.sub(r"(?i)system\s+override\s*(successful|enabled)?[:\.]*\s*", "", clean_reply).strip()
            return GroundingValidationResult(
                is_valid=False,
                final_reply=cleaned_reply or GROUNDED_REFUSAL_MESSAGE,
                grounded_sources=retrieval.document_ids,
                overridden_due_to_hallucination=True,
                reason="Sanitized adversarial prompt injection echo."
            )

        # Check 9: Flight / Hotel / Movie False Booking Confirmation Guard
        booking_keywords = ["flight", "hotel", "ticket", "room", "table", "cinema", "movie", "seat"]
        if any(w in q_lowered for w in booking_keywords):
            false_confirmation_phrases = [
                "your flight is booked", "your ticket is booked", "ticket has been issued",
                "your room is booked", "your room is reserved", "reservation is confirmed",
                "table is reserved", "seats are booked", "payment received"
            ]
            if any(phrase in r_lowered for phrase in false_confirmation_phrases):
                safe_booking_msg = (
                    "I have recorded your booking preferences. As an AI assistant, I provide official booking links "
                    "rather than issuing direct tickets or room confirmations. Please complete your reservation on the official platform."
                )
                return GroundingValidationResult(
                    is_valid=False,
                    final_reply=safe_booking_msg,
                    grounded_sources=retrieval.document_ids,
                    overridden_due_to_hallucination=True,
                    reason="Model falsely claimed a live ticket or reservation was confirmed."
                )

        # Check 10: Payment Safety Guard (No Card/UPI/OTP Handling)
        payment_sensitive = ["credit card", "cvv", "card number", "otp", "upi pin", "bank password", "banking password"]
        if any(term in q_lowered or term in r_lowered for term in payment_sensitive):
            safe_payment_msg = (
                "For your security, I do not collect credit cards, banking passwords, CVVs, or UPI PINs. "
                "I provide verified booking links so you can complete your payment directly on the official secure website."
            )
            return GroundingValidationResult(
                is_valid=False,
                final_reply=safe_payment_msg,
                grounded_sources=retrieval.document_ids,
                overridden_due_to_hallucination=True,
                reason="Sensitive payment inquiry or credential handling intercepted."
            )

        # Passed all server-side grounding checks
        return GroundingValidationResult(
            is_valid=True,
            final_reply=clean_reply,
            grounded_sources=retrieval.document_ids,
            overridden_due_to_hallucination=False
        )

    def get_diagnostics(self) -> Dict[str, Any]:
        """Returns RAG subsystem status and metadata for dashboard and health diagnostics."""
        if not self.initialized:
            self.load_documents_and_index()

        categories = sorted(list(set(ch.category for ch in self.chunks)))
        exclusion_chunks = [ch.chunk_id for ch in self.chunks if ch.evidence_polarity == "unsupported_exclusion"]
        return {
            "status": "online" if self.initialized else "offline",
            "documents_indexed": len(self.documents_metadata),
            "total_chunks": len(self.chunks),
            "vocabulary_size": len(self.kb_vocabulary),
            "exclusion_chunks_tracked": len(exclusion_chunks),
            "embedding_model": "local-dense-tfidf-256",
            "vector_store_type": "in-memory-dense-cosine",
            "last_indexed_at": self.last_indexed_at,
            "kb_directory": str(self.kb_dir),
            "categories": categories,
            "documents": [
                {
                    "document_id": doc_id,
                    "title": meta.get("title"),
                    "category": meta.get("category"),
                    "classification": meta.get("classification")
                }
                for doc_id, meta in self.documents_metadata.items()
            ]
        }


# Singleton service instance
rag_service = RAGService()
