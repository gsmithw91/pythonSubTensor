"""
Knowledge Tools

Build and query a local knowledge index backed by PDF text and page images.
Default paths target docs/knowledgebase/ where pdf_text_stripper.py saves text.
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, Any, List, Optional, Tuple

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from config.logging_config import get_logger
knowledge_tools_logger = get_logger("knowledge_tools", extra={"service":"knowledge"})
from logs.logger import setup_logger
from tools.tools_pdf import pdf_render_pages
try:
    import pdfplumber
except Exception:
    pdfplumber = None  # type: ignore

logger = setup_logger("knowledge", "logs/knowledge.log")


def _read_text(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except Exception:
        return ""


def _extract_text_from_pdf(pdf_path: str) -> str:
    if pdfplumber is None:
        return ""
    try:
        text = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                try:
                    t = page.extract_text() or ""
                    if t:
                        text.append(t)
                except Exception:
                    continue
        return "\n".join(text)
    except Exception:
        return ""


def _split_into_chunks(text: str, chunk_chars: int = 1200) -> List[str]:
    chunks: List[str] = []
    cur = []
    length = 0
    for line in text.splitlines():
        if len(line.strip()) == 0:
            # paragraph break
            if cur and length >= chunk_chars:
                chunks.append("\n".join(cur))
                cur, length = [], 0
            else:
                cur.append("")
                length += 1
            continue
        if length + len(line) > chunk_chars and cur:
            chunks.append("\n".join(cur))
            cur, length = [line], len(line)
        else:
            cur.append(line)
            length += len(line)
    if cur:
        chunks.append("\n".join(cur))
    return [c.strip() for c in chunks if c.strip()]


def _tokenize(s: str) -> List[str]:
    return re.findall(r"[a-zA-Z0-9_]+", s.lower())


def _score_query(query: str, text: str) -> float:
    q = set(_tokenize(query))
    t = _tokenize(text)
    if not q or not t:
        return 0.0
    overlap = sum(1 for tok in t if tok in q)
    return overlap / len(t)


@_lc_tool
def build_pdf_knowledge(
    pdf_path: str = "docs/knowledgebase/file.pdf",
    text_path: str = "docs/knowledgebase/extracted_text.txt",
    image_output_dir: str = "docs/knowledgebase/file_images",
    index_output_path: str = "docs/knowledgebase/knowledge_index.json",
    dpi: int = 150,
    max_pages: Optional[int] = None,
    chunk_chars: int = 1200,
) -> Dict[str, Any]:
    """
    Build a lightweight knowledge index from a PDF and previously extracted text.
    - Renders page images to image_output_dir (best-effort)
    - Splits text into chunks and associates approximate pages
    - Saves index JSON with entries: {chunk_id, page_start, page_end, text, image_paths}
    """
    try:
        os.makedirs(os.path.dirname(index_output_path), exist_ok=True)
        # Render page images (best-effort)
        img_res = pdf_render_pages(pdf_path, image_output_dir, dpi=dpi, max_pages=max_pages)
        images = img_res.get("images", {}) if isinstance(img_res, dict) else {}
        # Load text
        text = _read_text(text_path)
        if not text:
            # Fallback: extract directly from PDF
            text = _extract_text_from_pdf(pdf_path)
            if not text:
                return {"success": False, "error": f"No text found at {text_path} and PDF text extraction unavailable"}
        chunks = _split_into_chunks(text, chunk_chars)
        # Heuristic: map chunks evenly to pages
        total_pages = max(images.keys()) if images else None
        page_map: List[Tuple[int, List[str]]] = []  # (page_num, [img_paths])
        if total_pages:
            for p in range(1, total_pages + 1):
                if p in images:
                    page_map.append((p, [images[p]]))
                else:
                    page_map.append((p, []))
        # Build index entries
        entries: List[Dict[str, Any]] = []
        for i, chunk in enumerate(chunks, 1):
            if total_pages and len(chunks) > 0:
                # approximate page span
                start = int((i - 1) * total_pages / len(chunks)) + 1
                end = max(start, int(i * total_pages / len(chunks)))
                imgs = [images[p] for p in range(start, end + 1) if p in images]
            else:
                start, end, imgs = None, None, []
            entries.append({
                "chunk_id": i,
                "page_start": start,
                "page_end": end,
                "text": chunk,
                "images": imgs,
            })
        index = {
            "version": 2,
            "type": "single",
            "pdf_path": pdf_path,
            "text_path": text_path,
            "image_dir": image_output_dir,
            "engine": img_res.get("engine") if isinstance(img_res, dict) else None,
            "total_entries": len(entries),
            "entries": entries,
        }
        with open(index_output_path, "w", encoding="utf-8") as fh:
            json.dump(index, fh, indent=2)
        return {"success": True, "index_path": index_output_path, "total_entries": len(entries)}
    except Exception as e:
        logger.error(f"build_pdf_knowledge failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def build_multi_pdf_knowledge(
    base_dir: str = "docs/knowledgebase",
    index_output_path: str = "docs/knowledgebase/knowledge_index.json",
    dpi: int = 150,
    max_pages: Optional[int] = None,
    chunk_chars: int = 1200,
    docs: Optional[List[Dict[str, Any]]] = None
) -> Dict[str, Any]:
    """
    Build a combined knowledge index from multiple PDFs.
    - If 'docs' provided, each item may specify: {pdf_path, text_path, id, name}
    - Otherwise, auto-discover *.pdf under base_dir and attempt text extraction
    - Renders images into <stem>_images folders
    - Produces combined index with entries tagged by doc_id/doc_name
    """
    try:
        os.makedirs(os.path.dirname(index_output_path), exist_ok=True)
        # Prepare doc list
        doc_list: List[Dict[str, Any]] = []
        if isinstance(docs, list) and docs:
            for d in docs:
                if isinstance(d, dict) and d.get("pdf_path"):
                    doc_list.append(d)
        else:
            for name in sorted(os.listdir(base_dir)):
                if name.lower().endswith(".pdf"):
                    p = os.path.join(base_dir, name)
                    doc_list.append({"pdf_path": p, "name": os.path.splitext(name)[0]})
        if not doc_list:
            return {"success": False, "error": "No PDFs found"}
        entries: List[Dict[str, Any]] = []
        documents: List[Dict[str, Any]] = []
        for idx, meta in enumerate(doc_list, 1):
            pdf_path = meta.get("pdf_path")
            if not pdf_path or not os.path.exists(pdf_path):
                continue
            stem = meta.get("name") or os.path.splitext(os.path.basename(pdf_path))[0]
            doc_id = meta.get("id") or f"doc_{idx}"
            image_dir = meta.get("image_output_dir") or os.path.join(os.path.dirname(pdf_path), f"{stem}_images")
            # Render images
            img_res = pdf_render_pages(pdf_path, image_dir, dpi=dpi, max_pages=max_pages)
            images = img_res.get("images", {}) if isinstance(img_res, dict) else {}
            # Resolve text
            text_path = meta.get("text_path")
            text = _read_text(text_path) if text_path else ""
            if not text:
                text = _extract_text_from_pdf(pdf_path)
            if not text:
                logger.warning(f"No text extracted for {pdf_path}; skipping")
                continue
            # Chunk + map pages
            chunks = _split_into_chunks(text, chunk_chars)
            total_pages = max(images.keys()) if images else None
            for i, chunk in enumerate(chunks, 1):
                if total_pages and len(chunks) > 0:
                    start = int((i - 1) * total_pages / len(chunks)) + 1
                    end = max(start, int(i * total_pages / len(chunks)))
                    imgs = [images[p] for p in range(start, end + 1) if p in images]
                else:
                    start, end, imgs = None, None, []
                entries.append({
                    "doc_id": doc_id,
                    "doc_name": stem,
                    "doc_path": pdf_path,
                    "chunk_id": i,
                    "page_start": start,
                    "page_end": end,
                    "text": chunk,
                    "images": imgs,
                })
            documents.append({
                "doc_id": doc_id,
                "doc_name": stem,
                "pdf_path": pdf_path,
                "image_dir": image_dir,
                "engine": img_res.get("engine") if isinstance(img_res, dict) else None,
            })
        index = {
            "version": 2,
            "type": "multi",
            "base_dir": base_dir,
            "documents": documents,
            "total_entries": len(entries),
            "entries": entries,
        }
        with open(index_output_path, "w", encoding="utf-8") as fh:
            json.dump(index, fh, indent=2)
        return {"success": True, "index_path": index_output_path, "documents": len(documents), "total_entries": len(entries)}
    except Exception as e:
        logger.error(f"build_multi_pdf_knowledge failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def knowledge_search(query: str, index_path: str = "docs/knowledgebase/knowledge_index.json", top_k: int = 5, doc_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Search the knowledge index for relevant chunks. Returns top_k snippets with page spans and image paths.
    """
    try:
        with open(index_path, "r", encoding="utf-8") as fh:
            index = json.load(fh)
        entries = index.get("entries", [])
        idx_type = index.get("type")
        # Optional filter by doc_ids for multi-index
        if doc_ids and idx_type == "multi":
            ids = set(doc_ids)
            entries = [e for e in entries if e.get("doc_id") in ids]
        scored = []
        for e in entries:
            s = _score_query(query, e.get("text", ""))
            if s > 0:
                scored.append((s, e))
        scored.sort(key=lambda x: x[0], reverse=True)
        results = [
            {
                "score": float(s),
                "doc_id": e.get("doc_id"),
                "doc_name": e.get("doc_name"),
                "doc_path": e.get("doc_path"),
                "chunk_id": e.get("chunk_id"),
                "page_start": e.get("page_start"),
                "page_end": e.get("page_end"),
                "text": e.get("text"),
                "images": e.get("images", []),
            }
            for s, e in scored[: max(1, int(top_k))]
        ]
        return {"success": True, "results": results, "count": len(results)}
    except FileNotFoundError:
        return {"success": False, "error": f"Index not found: {index_path}"}
    except Exception as e:
        logger.error(f"knowledge_search failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def knowledge_context_for_agents(query: str, index_path: str = "docs/knowledgebase/knowledge_index.json", max_chars: int = 4000, doc_ids: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Produce a compact context string for agent prompts with citations and image hints.
    """
    try:
        payload = {"query": query, "index_path": index_path, "top_k": 8}
        if doc_ids:
            payload["doc_ids"] = doc_ids
        search = knowledge_search.invoke(payload) if hasattr(knowledge_search, 'invoke') else knowledge_search(**payload)  # type: ignore
        if not search.get("success"):
            return search
        context_lines: List[str] = []
        remaining = int(max_chars)
        for r in search.get("results", []):
            doc_label = f"{r.get('doc_name')}" if r.get('doc_name') else ""
            header = f"[{('Doc: ' + doc_label + ' | ') if doc_label else ''}Pages {r.get('page_start')}-{r.get('page_end')}]"
            chunk = r.get("text", "").strip().replace("\n", " ")
            images = r.get("images", [])
            suffix = f" [images: {len(images)}]" if images else ""
            snippet = f"{header} {chunk}{suffix}"
            if len(snippet) + 1 > remaining:
                break
            context_lines.append(snippet)
            remaining -= (len(snippet) + 1)
        return {"success": True, "context": "\n".join(context_lines), "results": search.get("results", [])}
    except Exception as e:
        logger.error(f"knowledge_context_for_agents failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def knowledge_list_documents(base_dir: str = "docs/knowledgebase") -> Dict[str, Any]:
    """
    List knowledgebase documents (PDFs), index file, and image directory contents.
    """
    try:
        out: Dict[str, Any] = {"base_dir": base_dir}
        if not os.path.exists(base_dir):
            os.makedirs(base_dir, exist_ok=True)
            out.update({
                "pdfs": [],
                "images": [],
                "index_exists": False,
                "index_path": os.path.join(base_dir, "knowledge_index.json"),
                "documents": [],
            })
            return {"success": True, **out}
        pdfs = []
        imgs = []
        index_path = os.path.join(base_dir, "knowledge_index.json")
        for name in sorted(os.listdir(base_dir)):
            p = os.path.join(base_dir, name)
            if os.path.isfile(p) and name.lower().endswith(".pdf"):
                pdfs.append({"name": name, "path": p})
            if os.path.isdir(p) and name.endswith("_images"):
                for fn in sorted(os.listdir(p)):
                    if fn.lower().endswith((".png", ".jpg", ".jpeg")):
                        imgs.append(os.path.join(p, fn))
        out["pdfs"] = pdfs
        out["images"] = imgs
        out["index_exists"] = os.path.exists(index_path)
        if out["index_exists"]:
            out["index_path"] = index_path
            try:
                with open(index_path, 'r', encoding='utf-8') as fh:
                    idx = json.load(fh)
                if idx.get("type") == "multi":
                    # Build doc summaries
                    docs = idx.get("documents", [])
                    by_id = {d.get("doc_id"): d for d in docs}
                    counts = {}
                    for e in idx.get("entries", []):
                        counts[e.get("doc_id")] = counts.get(e.get("doc_id"), 0) + 1
                    out["documents"] = [
                        {
                            "doc_id": d.get("doc_id"),
                            "doc_name": d.get("doc_name"),
                            "pdf_path": d.get("pdf_path"),
                            "image_dir": d.get("image_dir"),
                            "entries": counts.get(d.get("doc_id"), 0)
                        }
                        for d in docs
                    ]
                else:
                    out["documents"] = []
            except Exception:
                out["documents"] = []
        return {"success": True, **out}
    except Exception as e:
        logger.error(f"knowledge_list_documents failed: {e}")
        return {"success": False, "error": str(e)}
