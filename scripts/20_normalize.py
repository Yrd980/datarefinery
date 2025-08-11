#!/usr/bin/env python3
"""
Script to normalize system prompts text.
"""
import json
import re
from pathlib import Path
from typing import Dict, List, Optional

import tiktoken
import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

app = typer.Typer()
console = Console()

# Constants
BUILD_DIR = Path("build")
TOKEN_MIN = 120
TOKEN_MAX = 1500

# Initialize tokenizer
tokenizer = tiktoken.get_encoding("cl100k_base")  # GPT-4 encoding

def normalize_quotes(text: str) -> str:
    """Convert smart quotes to ASCII quotes."""
    replacements = {
        '"': '"',  # U+201C LEFT DOUBLE QUOTATION MARK
        '"': '"',  # U+201D RIGHT DOUBLE QUOTATION MARK
        ''': "'",  # U+2018 LEFT SINGLE QUOTATION MARK
        ''': "'",  # U+2019 RIGHT SINGLE QUOTATION MARK
    }
    for smart, ascii in replacements.items():
        text = text.replace(smart, ascii)
    return text

def normalize_whitespace(text: str) -> str:
    """Collapse multiple blank lines to single blank line."""
    return re.sub(r'\n\s*\n', '\n\n', text)

def normalize_bullets(text: str) -> str:
    """Normalize bullet points to - and preserve ordered lists."""
    lines = text.split('\n')
    normalized = []
    
    for line in lines:
        # Normalize unordered list markers
        if re.match(r'^\s*[•∙⋅⚫⬤◆◇○●◦▪▫]\s', line):
            line = re.sub(r'^\s*[•∙⋅⚫⬤◆◇○●◦▪▫]\s', '- ', line)
        # Preserve ordered list numbers
        elif re.match(r'^\s*\d+\.\s', line):
            line = re.sub(r'^\s*(\d+)\.\s*', r'\1. ', line)
        normalized.append(line)
    
    return '\n'.join(normalized)

def normalize_code_fences(text: str) -> str:
    """Standardize code fences to triple backticks."""
    # Replace tildes with backticks
    text = re.sub(r'~~~+(\w*)\n', r'```\1\n', text)
    text = re.sub(r'\n~~~+', '\n```', text)
    
    # Ensure consistent fence length
    text = re.sub(r'````+(\w*)\n', r'```\1\n', text)
    text = re.sub(r'\n````+', '\n```', text)
    
    return text

def strip_html_elements(text: str) -> str:
    """Strip HTML anchors and footnotes."""
    # Remove HTML anchors
    text = re.sub(r'<a[^>]*>(.*?)</a>', r'\1', text)
    
    # Remove footnote references [^1] and definitions
    text = re.sub(r'\[\^[^\]]+\](?::[^\n]*)?', '', text)
    
    return text

def compute_tokens(text: str) -> int:
    """Compute number of tokens in text."""
    return len(tokenizer.encode(text))

def normalize_record(record: Dict) -> Dict:
    """Apply all normalization steps to a record."""
    text = record["system_text"]
    
    # Apply normalizations
    text = normalize_quotes(text)
    text = normalize_whitespace(text)
    text = normalize_bullets(text)
    text = normalize_code_fences(text)
    text = strip_html_elements(text)
    
    # Update record
    record["system_text"] = text
    
    # Compute tokens and update flags
    tokens = compute_tokens(text)
    record["tokens"] = tokens
    record["flags"]["too_short"] = tokens < TOKEN_MIN
    record["flags"]["too_long"] = tokens > TOKEN_MAX
    
    return record

@app.command()
def main(
    input_file: Path = typer.Option(BUILD_DIR / "parsed.jsonl", help="Input JSONL file"),
    output_file: Path = typer.Option(BUILD_DIR / "normalized.jsonl", help="Output JSONL file")
) -> None:
    """
    Normalize system prompts text and compute token counts.
    """
    try:
        # Ensure output directory exists
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            # Count lines first for progress tracking
            with open(input_file, 'r', encoding='utf-8') as f:
                total_lines = sum(1 for _ in f)
            
            task = progress.add_task("Normalizing prompts...", total=total_lines)
            
            # Process records
            with open(input_file, 'r', encoding='utf-8') as infile, \
                 open(output_file, 'w', encoding='utf-8') as outfile:
                for line in infile:
                    record = json.loads(line)
                    normalized = normalize_record(record)
                    json.dump(normalized, outfile, ensure_ascii=False)
                    outfile.write('\n')
                    progress.update(task, advance=1)
        
        console.log(f"Normalization complete. Results written to {output_file}")
        
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app()
