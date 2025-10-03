#!/usr/bin/env python3
"""
PDFSlice — Build a course-specific PDF from multiple source PDFs by slicing
bookmark-defined sections (chapters/sections/subsections).

Usage:
  python pdfslice.py -c config.yaml -o output.pdf
  python pdfslice.py -c config.yaml --list
  python pdfslice.py -c config.yaml --skip-optional --include-tags core,exam

Requires: PyMuPDF (fitz), pypdf, PyYAML
"""

from __future__ import annotations
import argparse
import os
import re
import sys
import pathlib
import textwrap
import time
import logging
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple

# Dependencies
try:
    import yaml
    import fitz  # PyMuPDF
    from pypdf import PdfReader, PdfWriter
except ImportError as e:
    print("Missing dependencies. Install them with:")
    print("  pip install PyMuPDF pypdf pyyaml")
    raise

# --------------------------- Logging Setup ---------------------------

def setup_logging(verbose: bool = False) -> logging.Logger:
    """Setup logging with timestamps and progress indicators."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%H:%M:%S'
    )
    return logging.getLogger(__name__)

def log_timing(func_name: str, start_time: float, end_time: float = None) -> float:
    """Log timing information for operations."""
    if end_time is None:
        end_time = time.time()
    duration = end_time - start_time
    logger = logging.getLogger(__name__)
    logger.info(f"⏱️  {func_name}: {duration:.2f}s")
    return duration

# --------------------------- Models ---------------------------

@dataclass
class SectionSpec:
    """Specification for a section to extract from a PDF."""
    pattern: str                   # regex pattern anchored to title (use ^ for start)
    include_children: bool = False # if True, include all descendants
    note: Optional[str] = None
    optional: bool = False         # flag we can skip via CLI
    tag: Optional[str] = None      # arbitrary tag (e.g., "skim", "core")

@dataclass
class BookSpec:
    """Specification for a book with its PDF path and sections."""
    name: str
    pdf_path: str
    sections: List[SectionSpec]

@dataclass
class TOCEntry:
    """Table of contents entry."""
    depth: int          # 0-based (chapter=0, section=1, ...)
    title: str
    page: Optional[int] # 0-based page index; None means no destination

@dataclass
class Slice:
    """A slice of pages from a PDF."""
    book_name: str
    pdf_path: str
    title: str
    start: int
    end: int

# --------------------------- TOC helpers ---------------------------

def load_flat_toc(pdf_path: str) -> Tuple[List[TOCEntry], int]:
    """
    Returns (flat_toc, page_count). Works with both hierarchical and simple PyMuPDF TOC.
    """
    logger = logging.getLogger(__name__)
    start_time = time.time()
    logger.info(f"📖 Loading TOC from {pdf_path}")
    
    doc = fitz.open(pdf_path)
    page_count = doc.page_count
    logger.info(f"📄 PDF has {page_count} pages")

    # Try hierarchical API first (PyMuPDF >= 1.24)
    try:
        items: List[TOCEntry] = []
        def walk(nodes, depth=0):
            for n in nodes:
                page = n.get("page", None)
                items.append(TOCEntry(depth=depth, title=n.get("title",""), page=page))
                if n.get("children"):
                    walk(n["children"], depth+1)
        walk(doc.get_toc(simple=False))
        # keep only entries that have a page dest (we need to anchor slices)
        items = [t for t in items if t.page is not None]
        if items:
            log_timing("TOC loading (hierarchical)", start_time)
            return items, page_count
    except Exception as e:
        logger.debug(f"Hierarchical TOC failed: {e}")

    # Fallback to legacy 3-column list: [level, title, page]
    simple = doc.get_toc()  # same as simple=True
    items = []
    for row in simple:
        if not row: 
            continue
        level = row[0]
        title = row[1]
        page1 = row[2] if len(row) > 2 else 0
        page0 = page1 - 1 if page1 > 0 else None
        items.append(TOCEntry(depth=level-1, title=title, page=page0))
    items = [t for t in items if t.page is not None]
    
    log_timing("TOC loading (simple)", start_time)
    logger.info(f"📋 Found {len(items)} TOC entries with page destinations")
    return items, page_count

def match_indices(flat: List[TOCEntry], pattern: str) -> List[int]:
    """Find indices in flat TOC that match the given pattern."""
    rx = re.compile(pattern)
    return [i for i, e in enumerate(flat) if rx.search(e.title)]

def next_index_with_depth_leq(flat: List[TOCEntry], start_i: int, depth_threshold: int) -> Optional[int]:
    """Find next index with depth <= threshold."""
    for j in range(start_i + 1, len(flat)):
        if flat[j].page is not None and flat[j].depth <= depth_threshold:
            return j
    return None

def first_child_index(flat: List[TOCEntry], start_i: int) -> Optional[int]:
    """Find first child index."""
    curr_d = flat[start_i].depth
    for j in range(start_i + 1, len(flat)):
        if flat[j].page is not None:
            if flat[j].depth == curr_d + 1:
                return j
            if flat[j].depth <= curr_d:
                # no children; reached sibling/higher
                return None
    return None

def compute_range(flat: List[TOCEntry], page_count: int, idx: int, include_children: bool) -> Tuple[int, int]:
    """
    Returns (start_page, end_page) inclusive for the bookmark at flat[idx].
    - include_children=False  -> only the entry's own pages (stop before first child OR next sibling/higher)
    - include_children=True   -> include all descendants (stop at next sibling/higher)
    """
    start = flat[idx].page
    curr_d = flat[idx].depth

    # Candidate end 1: the next entry with depth <= curr_d (sibling or parent)
    j = next_index_with_depth_leq(flat, idx, curr_d)
    end_by_sibling = (flat[j].page - 1) if j is not None else (page_count - 1)

    if include_children:
        return start, end_by_sibling

    # Candidate end 2: before the first child (depth = curr_d + 1)
    k = first_child_index(flat, idx)
    if k is None:
        # no child – fall back to sibling bound
        return start, end_by_sibling
    end_by_child = flat[k].page - 1

    return start, min(end_by_child, end_by_sibling)

# --------------------------- YAML parsing ---------------------------

def load_config(yaml_path: str) -> List[BookSpec]:
    """Load configuration from YAML file."""
    logger = logging.getLogger(__name__)
    start_time = time.time()
    logger.info(f"📝 Loading config from {yaml_path}")
    
    data = yaml.safe_load(open(yaml_path, "r"))
    books = []
    if "books" not in data:
        raise ValueError("YAML must contain a top-level 'books' mapping.")
    
    total_sections = 0
    for name, spec in data["books"].items():
        pdf = spec["pdf"]
        secs = []
        for s in spec.get("sections", []):
            secs.append(SectionSpec(
                pattern=s["pattern"],
                include_children=bool(s.get("include_children", False)),
                note=s.get("note"),
                optional=bool(s.get("optional", False)),
                tag=s.get("tag")
            ))
        total_sections += len(secs)
        books.append(BookSpec(name=name, pdf_path=pdf, sections=secs))
    
    log_timing("Config loading", start_time)
    logger.info(f"📚 Loaded {len(books)} books with {total_sections} total sections")
    return books

# --------------------------- Main build ---------------------------

def build_slices(books: List[BookSpec], *, skip_optional: bool, include_tags: set[str] | None,
                 exclude_tags: set[str] | None, verbose: bool) -> List[Slice]:
    """Build slices from configuration."""
    logger = logging.getLogger(__name__)
    start_time = time.time()
    logger.info("🔍 Building slices from configuration...")
    
    slices: List[Slice] = []
    processed_sections = 0
    skipped_sections = 0

    for book in books:
        if not os.path.exists(book.pdf_path):
            raise FileNotFoundError(f"PDF not found: {book.pdf_path}")

        book_start = time.time()
        flat, n_pages = load_flat_toc(book.pdf_path)
        log_timing(f"TOC processing for {book.name}", book_start)

        logger.info(f"📖 Processing {len(book.sections)} sections from {book.name}")

        for i, spec in enumerate(book.sections):
            processed_sections += 1
            if verbose and processed_sections % 10 == 0:
                logger.info(f"🔄 Processed {processed_sections} sections...")
                
            if skip_optional and spec.optional:
                if verbose:
                    logger.debug(f"  ⏭️  skip optional: {spec.pattern}")
                skipped_sections += 1
                continue
            if include_tags is not None and (spec.tag or "") not in include_tags:
                skipped_sections += 1
                continue
            if exclude_tags is not None and spec.tag in exclude_tags:
                skipped_sections += 1
                continue

            idxs = match_indices(flat, spec.pattern)
            if not idxs:
                logger.warning(f"❌ No match in {book.name}: {spec.pattern}")
                continue

            for idx in idxs:
                start, end = compute_range(flat, n_pages, idx, spec.include_children)
                title = flat[idx].title
                if start is None or end < start:
                    logger.warning(f"⚠️  Bad range for {title} in {book.name}")
                    continue
                slices.append(Slice(book.name, book.pdf_path, title, start, end))
                if verbose:
                    depth = flat[idx].depth
                    logger.debug(f"  ✅ {title}  (d{depth})  pages {start+1}-{end+1} [{book.name}]")

    log_timing("Slice building", start_time)
    logger.info(f"📊 Built {len(slices)} slices from {processed_sections} sections ({skipped_sections} skipped)")
    return slices

def merge_with_bookmarks(slices: List[Slice], out_path: str) -> int:
    """Merge slices into a single PDF with bookmarks."""
    logger = logging.getLogger(__name__)
    start_time = time.time()
    logger.info(f"📝 Creating output PDF: {out_path}")
    
    writer = PdfWriter()
    cursor = 0
    total_pages = 0
    
    for i, sl in enumerate(slices):
        if i % 10 == 0:
            logger.info(f"📄 Processing slice {i+1}/{len(slices)}: {sl.title}")
            
        slice_start = time.time()
        src = PdfReader(sl.pdf_path)
        slice_pages = 0
        
        for p in range(sl.start, sl.end + 1):
            writer.add_page(src.pages[p])
            slice_pages += 1
            
        writer.add_outline_item(f"{sl.book_name}: {sl.title}", page_number=cursor)
        cursor += slice_pages
        total_pages += slice_pages
        
        if i % 10 == 0:  # Log timing every 10 slices
            log_timing(f"Slice {i+1} processing", slice_start)

    logger.info(f"💾 Writing PDF to disk...")
    write_start = time.time()
    
    pathlib.Path(os.path.dirname(out_path) or ".").mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as f:
        writer.write(f)
    
    log_timing("PDF writing", write_start)
    log_timing("Total PDF creation", start_time)
    logger.info(f"✅ Successfully created PDF with {total_pages} pages from {len(slices)} slices")
    return total_pages

# --------------------------- CLI ---------------------------

def parse_args(argv=None):
    """Parse command line arguments."""
    ap = argparse.ArgumentParser(
        description="Slice multiple PDFs by bookmark patterns and merge into a single course pack.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""
        YAML format example:

          books:
            PML1:
              pdf: ./data/book1.pdf
              sections:
                - {pattern: "^10\\.2\\b", include_children: false, note: "Binary logistic regression"}
                - {pattern: "^13\\.3\\b", include_children: true,  note: "Backprop (all)"}
            PML2:
              pdf: ./data/book2.pdf
              sections:
                - {pattern: "^23\\.2\\.2\\b", include_children: true,  note: "Elementwise flows (all)", tag: "core"}

        Patterns are regular expressions matched against bookmark titles.
        Use ^ to anchor at start (recommended when matching by number).
        """)
    )
    ap.add_argument("-c", "--config", required=True, help="Path to YAML config.")
    ap.add_argument("-o", "--output", default="./output/reading_pack.pdf", help="Output PDF path.")
    ap.add_argument("--skip-optional", action="store_true", help="Skip sections marked optional: true.")
    ap.add_argument("--include-tags", type=str, default=None, help="Only include sections whose tag is in this comma-separated list.")
    ap.add_argument("--exclude-tags", type=str, default=None, help="Exclude sections whose tag is in this comma-separated list.")
    ap.add_argument("--list", action="store_true", help="List resolved sections (titles & ranges) without writing output.")
    ap.add_argument("-v", "--verbose", action="store_true", help="Verbose logging.")
    return ap.parse_args(argv)

def main(argv=None) -> int:
    """Main entry point."""
    total_start = time.time()
    
    args = parse_args(argv)
    logger = setup_logging(args.verbose)
    
    logger.info("🚀 Starting PDFSlice...")
    logger.info(f"📋 Config: {args.config}")
    logger.info(f"📄 Output: {args.output}")
    logger.info(f"🔍 List mode: {args.list}")
    logger.info(f"📊 Verbose: {args.verbose}")
    
    config_start = time.time()
    books = load_config(args.config)
    log_timing("Config loading", config_start)

    inc = set(args.include_tags.split(",")) if args.include_tags else None
    exc = set(args.exclude_tags.split(",")) if args.exclude_tags else None

    build_start = time.time()
    slices = build_slices(books,
                          skip_optional=args.skip_optional,
                          include_tags=inc,
                          exclude_tags=exc,
                          verbose=args.verbose)
    log_timing("Slice building", build_start)

    if not slices:
        logger.error("❌ No slices selected. Check your patterns / filters.")
        return 1

    if args.list:
        logger.info("📋 Resolved slices:")
        total = 0
        for s in slices:
            n = (s.end - s.start + 1)
            total += n
            logger.info(f"  📄 {s.book_name}: {s.title}  pages {s.start+1}-{s.end+1}  ({n} pages)")
        logger.info(f"📊 Total pages: {total}")
        log_timing("Total execution", total_start)
        return 0

    merge_start = time.time()
    pages = merge_with_bookmarks(slices, args.output)
    log_timing("PDF merging", merge_start)
    
    logger.info(f"🎉 Successfully wrote {args.output}  ({pages} pages, {len(slices)} sections)")
    log_timing("Total execution", total_start)
    return 0

if __name__ == "__main__":
    sys.exit(main())
