#!/usr/bin/env python3
"""
Test suite for PDFSlice functionality.
"""

import unittest
import tempfile
import os
import yaml
from unittest.mock import Mock, patch, MagicMock
import sys
import pathlib

# Add the parent directory to the path so we can import pdfslice
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from pdfslice import (
    SectionSpec, BookSpec, TOCEntry, Slice,
    load_config, match_indices, compute_range,
    next_index_with_depth_leq, first_child_index
)


class TestModels(unittest.TestCase):
    """Test data model classes."""
    
    def test_section_spec_creation(self):
        """Test SectionSpec creation with default values."""
        spec = SectionSpec(pattern="^10\\.2\\b")
        self.assertEqual(spec.pattern, "^10\\.2\\b")
        self.assertFalse(spec.include_children)
        self.assertIsNone(spec.note)
        self.assertFalse(spec.optional)
        self.assertIsNone(spec.tag)
    
    def test_section_spec_with_all_fields(self):
        """Test SectionSpec creation with all fields."""
        spec = SectionSpec(
            pattern="^13\\.3\\b",
            include_children=True,
            note="Backpropagation chapter",
            optional=False,
            tag="core"
        )
        self.assertEqual(spec.pattern, "^13\\.3\\b")
        self.assertTrue(spec.include_children)
        self.assertEqual(spec.note, "Backpropagation chapter")
        self.assertFalse(spec.optional)
        self.assertEqual(spec.tag, "core")
    
    def test_book_spec_creation(self):
        """Test BookSpec creation."""
        sections = [
            SectionSpec(pattern="^10\\.2\\b"),
            SectionSpec(pattern="^13\\.3\\b", include_children=True)
        ]
        book = BookSpec(name="ML_Book", pdf_path="./data/book.pdf", sections=sections)
        self.assertEqual(book.name, "ML_Book")
        self.assertEqual(book.pdf_path, "./data/book.pdf")
        self.assertEqual(len(book.sections), 2)
    
    def test_toc_entry_creation(self):
        """Test TOCEntry creation."""
        entry = TOCEntry(depth=2, title="10.2.1 Linear classifiers", page=368)
        self.assertEqual(entry.depth, 2)
        self.assertEqual(entry.title, "10.2.1 Linear classifiers")
        self.assertEqual(entry.page, 368)
    
    def test_slice_creation(self):
        """Test Slice creation."""
        slice_obj = Slice(
            book_name="ML_Book",
            pdf_path="./data/book.pdf",
            title="Linear classifiers",
            start=368,
            end=370
        )
        self.assertEqual(slice_obj.book_name, "ML_Book")
        self.assertEqual(slice_obj.pdf_path, "./data/book.pdf")
        self.assertEqual(slice_obj.title, "Linear classifiers")
        self.assertEqual(slice_obj.start, 368)
        self.assertEqual(slice_obj.end, 370)


class TestTOCHelpers(unittest.TestCase):
    """Test TOC helper functions."""
    
    def setUp(self):
        """Set up test data."""
        self.flat_toc = [
            TOCEntry(depth=0, title="Chapter 10", page=350),
            TOCEntry(depth=1, title="10.1 Introduction", page=350),
            TOCEntry(depth=1, title="10.2 Binary logistic regression", page=368),
            TOCEntry(depth=2, title="10.2.1 Linear classifiers", page=368),
            TOCEntry(depth=2, title="10.2.2 Nonlinear classifiers", page=370),
            TOCEntry(depth=1, title="10.3 Multinomial logistic regression", page=379),
            TOCEntry(depth=0, title="Chapter 11", page=400),
            TOCEntry(depth=1, title="11.1 Introduction", page=400),
        ]
    
    def test_match_indices_exact_match(self):
        """Test exact pattern matching."""
        indices = match_indices(self.flat_toc, "^10\\.2\\b")
        self.assertEqual(len(indices), 1)
        self.assertEqual(indices[0], 2)  # Index of "10.2 Binary logistic regression"
    
    def test_match_indices_multiple_matches(self):
        """Test pattern matching with multiple results."""
        indices = match_indices(self.flat_toc, "^10\\.2\\.1\\b")
        self.assertEqual(len(indices), 1)
        self.assertEqual(indices[0], 3)  # Index of "10.2.1 Linear classifiers"
    
    def test_match_indices_no_match(self):
        """Test pattern matching with no results."""
        indices = match_indices(self.flat_toc, "^99\\.9\\b")
        self.assertEqual(len(indices), 0)
    
    def test_next_index_with_depth_leq(self):
        """Test finding next index with depth <= threshold."""
        # From index 2 (depth 1), find next with depth <= 1
        next_idx = next_index_with_depth_leq(self.flat_toc, 2, 1)
        self.assertEqual(next_idx, 5)  # "10.3 Multinomial logistic regression"
    
    def test_next_index_with_depth_leq_none(self):
        """Test finding next index when none exists."""
        # From last index, should return None
        next_idx = next_index_with_depth_leq(self.flat_toc, 7, 1)
        self.assertIsNone(next_idx)
    
    def test_first_child_index(self):
        """Test finding first child index."""
        # From index 2 (depth 1), find first child (depth 2)
        child_idx = first_child_index(self.flat_toc, 2)
        self.assertEqual(child_idx, 3)  # "10.2.1 Linear classifiers"
    
    def test_first_child_index_no_child(self):
        """Test finding first child when none exists."""
        # From index 3 (depth 2), no children exist
        child_idx = first_child_index(self.flat_toc, 3)
        self.assertIsNone(child_idx)
    
    def test_compute_range_without_children(self):
        """Test computing range without including children."""
        # For "10.2 Binary logistic regression" (index 2), without children
        start, end = compute_range(self.flat_toc, 1000, 2, False)
        self.assertEqual(start, 368)  # Start page
        self.assertEqual(end, 368)    # End before first child (10.2.1)
    
    def test_compute_range_with_children(self):
        """Test computing range including children."""
        # For "10.2 Binary logistic regression" (index 2), with children
        start, end = compute_range(self.flat_toc, 1000, 2, True)
        self.assertEqual(start, 368)  # Start page
        self.assertEqual(end, 378)   # End before next sibling (10.3)


class TestConfigLoading(unittest.TestCase):
    """Test configuration loading functionality."""
    
    def test_load_config_valid_yaml(self):
        """Test loading valid YAML configuration."""
        config_data = {
            "books": {
                "ML_Book": {
                    "pdf": "./data/book.pdf",
                    "sections": [
                        {
                            "pattern": "^10\\.2\\b",
                            "include_children": False,
                            "note": "Binary logistic regression"
                        },
                        {
                            "pattern": "^13\\.3\\b",
                            "include_children": True,
                            "optional": True,
                            "tag": "advanced"
                        }
                    ]
                }
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        try:
            books = load_config(temp_path)
            self.assertEqual(len(books), 1)
            self.assertEqual(books[0].name, "ML_Book")
            self.assertEqual(books[0].pdf_path, "./data/book.pdf")
            self.assertEqual(len(books[0].sections), 2)
            
            # Check first section
            section1 = books[0].sections[0]
            self.assertEqual(section1.pattern, "^10\\.2\\b")
            self.assertFalse(section1.include_children)
            self.assertEqual(section1.note, "Binary logistic regression")
            self.assertFalse(section1.optional)
            self.assertIsNone(section1.tag)
            
            # Check second section
            section2 = books[0].sections[1]
            self.assertEqual(section2.pattern, "^13\\.3\\b")
            self.assertTrue(section2.include_children)
            self.assertTrue(section2.optional)
            self.assertEqual(section2.tag, "advanced")
            
        finally:
            os.unlink(temp_path)
    
    def test_load_config_missing_books_key(self):
        """Test loading configuration without 'books' key."""
        config_data = {"invalid": "data"}
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            temp_path = f.name
        
        try:
            with self.assertRaises(ValueError) as context:
                load_config(temp_path)
            self.assertIn("top-level 'books' mapping", str(context.exception))
        finally:
            os.unlink(temp_path)


class TestIntegration(unittest.TestCase):
    """Integration tests with mocked PDF operations."""
    
    @patch('pdfslice.fitz.open')
    def test_load_flat_toc_mock(self, mock_fitz_open):
        """Test TOC loading with mocked PyMuPDF."""
        # Mock PDF document
        mock_doc = MagicMock()
        mock_doc.page_count = 1000
        mock_doc.get_toc.return_value = [
            [1, "Chapter 10", 350],
            [2, "10.1 Introduction", 350],
            [2, "10.2 Binary logistic regression", 368],
            [3, "10.2.1 Linear classifiers", 368],
        ]
        mock_fitz_open.return_value = mock_doc
        
        # Test the function
        from pdfslice import load_flat_toc
        flat_toc, page_count = load_flat_toc("test.pdf")
        
        self.assertEqual(page_count, 1000)
        self.assertEqual(len(flat_toc), 4)
        self.assertEqual(flat_toc[0].title, "Chapter 10")
        self.assertEqual(flat_toc[0].depth, 0)  # level - 1
        self.assertEqual(flat_toc[0].page, 349)  # page - 1


if __name__ == '__main__':
    unittest.main()
