"""Retrieval over approved documents with PostgreSQL full text. Costs nothing per query and needs no embedding key.
To move to pgvector later, add an embedding column to knowledge_chunks and swap the ranking in retrieve()."""
import re
from typing import Any

from sqlalchemy import func, literal_column, or_, select
from sqlalchemy.orm import Session

from ..models import KnowledgeChunk, KnowledgeDoc, Product


def index(db: Session, doc: KnowledgeDoc) -> None:
    doc.chunks.clear()
    db.flush()
    text = re.sub(r"<[^>]+>", " ", doc.body)
    chunk, n = "", 0
    for para in [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]:
        for piece in [para[i:i + 1200] for i in range(0, len(para), 1200)]:
            if len(chunk) + len(piece) > 1200 and chunk:
                doc.chunks.append(_chunk(doc, n, chunk))
                chunk, n = "", n + 1
            chunk = f"{chunk}\n\n{piece}".strip()
    if chunk:
        doc.chunks.append(_chunk(doc, n, chunk))
    db.flush()


def _chunk(doc: KnowledgeDoc, n: int, text: str) -> KnowledgeChunk:
    return KnowledgeChunk(position=n, content=text, search_vector=func.setweight(func.to_tsvector("english", doc.title), literal_column("'A'::\"char\"")).op("||")(
        func.setweight(func.to_tsvector("english", text), literal_column("'B'::\"char\""))))


def retrieve(db: Session, query: str, product_id: int | None = None, limit: int = 4) -> list[dict[str, Any]]:
    words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 2][:12]
    if not words:
        return []
    tsq = func.to_tsquery("english", " | ".join(f"{w}:*" for w in words))
    rank = func.ts_rank_cd(KnowledgeChunk.search_vector, tsq)
    stmt = (select(KnowledgeChunk, KnowledgeDoc, Product.slug).join(KnowledgeDoc, KnowledgeDoc.id == KnowledgeChunk.doc_id)
            .outerjoin(Product, Product.id == KnowledgeDoc.product_id)
            .where(KnowledgeDoc.is_approved, KnowledgeChunk.search_vector.op("@@")(tsq)).order_by(rank.desc()).limit(limit))
    if product_id:
        stmt = stmt.where(or_(KnowledgeDoc.product_id == product_id, KnowledgeDoc.product_id.is_(None)))
    return [{"title": d.title, "kind": d.kind, "text": c.content, "url": d.source_url or (f"/products/{slug}" if slug else "")}
            for c, d, slug in db.execute(stmt)]
