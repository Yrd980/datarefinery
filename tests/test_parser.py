#!/usr/bin/env python3
"""
Tests for the parser module.
"""
import pytest
from pathlib import Path
from scripts.10_parse import (
    extract_metadata_from_filename,
    extract_system_prompt,
    find_fenced_blocks,
    find_paragraph_clusters
)

# Test fixtures
HEADING_WITH_FENCE = """
# System Prompt

```
You are a helpful AI assistant. You must:
1. Be concise
2. Be accurate
3. Be helpful
```
"""

MULTIPLE_FENCES = """
Some text here

```python
def hello():
    print("Hello")
```

```
You are an AI coding assistant.
You must help users write better code.
```

More text here
"""

PARAGRAPH_CLUSTER = """
Introduction text.

You are a data analysis assistant.
You help users understand their data.
You provide clear explanations.

Other text here.
"""

def test_extract_metadata_from_filename():
    """Test metadata extraction from filenames."""
    path = Path("vendor_model-hint_20240101.md")
    vendor, model_hint, date = extract_metadata_from_filename(path)
    assert vendor == "vendor"
    assert model_hint == "model-hint"
    assert date == "20240101"

def test_extract_metadata_fallback():
    """Test metadata extraction fallback for non-standard filenames."""
    path = Path("simple.md")
    vendor, model_hint, date = extract_metadata_from_filename(path)
    assert vendor == "simple"
    assert model_hint == "unknown"
    assert date == "unknown"

def test_find_fenced_blocks():
    """Test finding fenced code blocks."""
    blocks = find_fenced_blocks(MULTIPLE_FENCES)
    assert len(blocks) == 2
    assert "def hello():" in blocks[0]
    assert "You are an AI coding assistant." in blocks[1]

def test_find_paragraph_clusters():
    """Test finding paragraph clusters starting with 'You are'."""
    clusters = find_paragraph_clusters(PARAGRAPH_CLUSTER)
    assert len(clusters) == 1
    assert "You are a data analysis assistant." in clusters[0]
    assert "You help users understand their data." in clusters[0]

def test_extract_system_prompt_heading_fence():
    """Test extracting system prompt from heading with fence."""
    prompt = extract_system_prompt(HEADING_WITH_FENCE, Path("test.md"))
    assert prompt is not None
    assert "You are a helpful AI assistant." in prompt
    assert "1. Be concise" in prompt

def test_extract_system_prompt_multiple_fences():
    """Test extracting system prompt from multiple fences."""
    prompt = extract_system_prompt(MULTIPLE_FENCES, Path("test.md"))
    assert prompt is not None
    assert "You are an AI coding assistant." in prompt

def test_extract_system_prompt_paragraph():
    """Test extracting system prompt from paragraph cluster."""
    prompt = extract_system_prompt(PARAGRAPH_CLUSTER, Path("test.md"))
    assert prompt is not None
    assert "You are a data analysis assistant." in prompt
    assert "You help users understand their data." in prompt