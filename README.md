# PDFSlice

**PDFSlice** is a powerful Python tool for creating custom PDF reading packs by extracting specific sections from multiple PDF documents based on their table of contents (bookmarks). Perfect for students, researchers, and educators who need to create focused reading materials from large textbooks or technical documents.

## ✨ Features

- **Smart Section Extraction**: Extract specific chapters, sections, or subsections from PDFs using regex patterns
- **Multi-PDF Support**: Combine sections from multiple PDF documents into a single reading pack
- **Flexible Configuration**: YAML-based configuration for easy customization
- **Hierarchical Bookmarks**: Preserve document structure with automatic bookmark generation
- **Tagging System**: Organize content with optional tags for filtering
- **Fast Processing**: Optimized for large documents with progress tracking
- **Cross-Platform**: Works on Windows, macOS, and Linux

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/pdfslice.git
cd pdfslice

# Install dependencies
pip install -r requirements.txt
```

### Basic Usage

```bash
# Create a reading pack from configuration
python pdfslice.py -c config.yaml -o output/reading_pack.pdf

# List what sections will be included (dry run)
python pdfslice.py -c config.yaml --list

# Skip optional sections
python pdfslice.py -c config.yaml --skip-optional -o output/core_material.pdf
```

## 📖 Configuration

PDFSlice uses YAML configuration files to specify which sections to extract. Here's an example:

```yaml
books:
  Machine_Learning_Book:
    pdf: ./data/ml_textbook.pdf
    sections:
      # Extract entire chapter 10
      - pattern: "^10\\.2\\b"
        include_children: false
        note: "Binary logistic regression"
      
      # Extract chapter 13 with all subsections
      - pattern: "^13\\.3\\b"
        include_children: true
        note: "Backpropagation (complete chapter)"
      
      # Optional section with tag
      - pattern: "^15\\.4\\b"
        include_children: true
        optional: true
        tag: "advanced"
        note: "Advanced topics (optional)"

  Statistics_Book:
    pdf: ./data/stats_textbook.pdf
    sections:
      - pattern: "^3\\.2\\.1\\b"
        include_children: true
        note: "Bayesian inference"
        tag: "core"
```

### Configuration Options

- **`pattern`**: Regular expression to match bookmark titles (use `^` to anchor at start)
- **`include_children`**: Include all subsections (`true`) or just the section itself (`false`)
- **`optional`**: Mark section as optional (can be skipped with `--skip-optional`)
- **`tag`**: Arbitrary tag for filtering (use with `--include-tags` or `--exclude-tags`)
- **`note`**: Human-readable description (for documentation)

## 🎯 Advanced Usage

### Filtering by Tags

```bash
# Only include sections tagged as "core"
python pdfslice.py -c config.yaml --include-tags core

# Exclude sections tagged as "advanced"
python pdfslice.py -c config.yaml --exclude-tags advanced

# Include multiple tags
python pdfslice.py -c config.yaml --include-tags core,exam
```

### Verbose Output

```bash
# Get detailed progress information
python pdfslice.py -c config.yaml -v -o output/detailed_pack.pdf
```

### Pattern Examples

```yaml
# Match exact chapter numbers
- pattern: "^10\\.2\\b"          # Chapter 10.2 only
- pattern: "^10\\.2\\.1\\b"      # Section 10.2.1 only

# Include all subsections
- pattern: "^13\\.3\\b"
  include_children: true         # Includes 13.3, 13.3.1, 13.3.2, etc.

# Match multiple chapters
- pattern: "^(10|11|12)\\."      # Chapters 10, 11, and 12
```

## 📁 Project Structure

```
pdfslice/
├── pdfslice.py              # Main script
├── requirements.txt         # Dependencies
├── README.md               # This file
├── LICENSE                  # MIT License
├── examples/               # Example configurations
│   ├── sample_config.yaml
│   └── academic_course.yaml
├── tests/                  # Test suite
│   └── test_pdfslice.py
└── data/                   # Sample PDFs (not included)
    ├── book1.pdf
    └── book2.pdf
```

## 🧪 Examples

### Academic Course Reading Pack

Create a focused reading pack for a machine learning course:

```bash
python pdfslice.py -c examples/academic_course.yaml -o output/ml_course_pack.pdf
```

### Research Paper Compilation

Extract specific sections from multiple research papers:

```bash
python pdfslice.py -c examples/research_papers.yaml --include-tags methodology,results
```

## 🔧 Technical Details

### Dependencies

- **PyMuPDF**: Fast PDF processing and TOC extraction
- **pypdf**: PDF manipulation and merging
- **PyYAML**: Configuration file parsing

### Performance

- Processes large PDFs (1000+ pages) efficiently
- Memory-optimized for handling multiple documents
- Progress tracking for long-running operations

### Supported PDF Features

- Hierarchical bookmarks/outlines
- Cross-references and internal links
- Text and image content
- Metadata preservation

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Built with [PyMuPDF](https://pymupdf.readthedocs.io/) for robust PDF processing
- Inspired by the need for efficient academic reading pack creation
- Thanks to the open-source community for the excellent libraries used

## 📞 Support

If you encounter any issues or have questions:

1. Check the [Issues](https://github.com/yourusername/pdfslice/issues) page
2. Create a new issue with detailed information
3. Include your configuration file and error messages

---

**Happy PDF slicing! 📚✂️**
