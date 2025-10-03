#!/usr/bin/env python3
"""
Demo script for PDFSlice functionality.
This script demonstrates how to use PDFSlice programmatically.
"""

import os
import sys
from pdfslice import load_config, build_slices, merge_with_bookmarks, setup_logging

def demo_pdfslice():
    """Demonstrate PDFSlice functionality."""
    print("🚀 PDFSlice Demo")
    print("=" * 50)
    
    # Setup logging
    logger = setup_logging(verbose=True)
    
    # Check if config file exists
    config_file = "pdfslice_reading.yaml"
    if not os.path.exists(config_file):
        print(f"❌ Configuration file {config_file} not found!")
        print("Please ensure you have a valid configuration file.")
        return
    
    try:
        # Load configuration
        print(f"📝 Loading configuration from {config_file}...")
        books = load_config(config_file)
        print(f"✅ Loaded {len(books)} books")
        
        # Build slices (dry run)
        print("\n🔍 Building slices...")
        slices = build_slices(books, skip_optional=False, include_tags=None, 
                            exclude_tags=None, verbose=True)
        
        if not slices:
            print("❌ No slices found. Check your configuration.")
            return
        
        print(f"\n📊 Found {len(slices)} slices:")
        total_pages = 0
        for i, slice_obj in enumerate(slices[:10]):  # Show first 10
            pages = slice_obj.end - slice_obj.start + 1
            total_pages += pages
            print(f"  {i+1:2d}. {slice_obj.book_name}: {slice_obj.title}")
            print(f"      Pages {slice_obj.start+1}-{slice_obj.end+1} ({pages} pages)")
        
        if len(slices) > 10:
            print(f"  ... and {len(slices) - 10} more slices")
            # Calculate total pages for remaining slices
            for slice_obj in slices[10:]:
                total_pages += slice_obj.end - slice_obj.start + 1
        
        print(f"\n📄 Total pages: {total_pages}")
        
        # Ask user if they want to create the PDF
        response = input("\n❓ Do you want to create the PDF? (y/N): ").strip().lower()
        if response in ['y', 'yes']:
            output_file = "output/demo_reading_pack.pdf"
            print(f"\n📝 Creating PDF: {output_file}")
            pages_created = merge_with_bookmarks(slices, output_file)
            print(f"✅ Successfully created {output_file} with {pages_created} pages!")
        else:
            print("👋 Demo completed without creating PDF.")
            
    except Exception as e:
        print(f"❌ Error during demo: {e}")
        logger.exception("Demo failed")

if __name__ == "__main__":
    demo_pdfslice()
