#!/usr/bin/env python3
"""
Script to parse system prompts from Markdown files.
"""
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

app = typer.Typer()
console = Console()

# Constants
RAW_DIR = Path("raw")
BUILD_DIR = Path("build")
SYSTEM_HEADERS = re.compile(r"^#+\s*(System\s*(Prompt|message)|System)\s*$", re.IGNORECASE)
YOU_ARE_PATTERN = re.compile(r"\bYou are\b")
PROMPT_INDICATORS = re.compile(r"\b(You are|Policies|Tools|Refuse)\b")

def extract_metadata_from_filename(filepath: Path) -> Tuple[str, str, str]:
    """Extract vendor, model hint and date from filename."""
    # Expected format: vendor_model-hint_date.md or similar
    stem = filepath.stem
    parts = stem.split('_', 2)
    
    if len(parts) >= 3:
        vendor, model_hint, date = parts[:3]
    else:
        # Fallback if filename doesn't match expected format
        vendor = parts[0] if parts else "unknown"
        model_hint = parts[1] if len(parts) > 1 else "unknown"
        date = parts[2] if len(parts) > 2 else "unknown"
    
    return vendor, model_hint, date

def find_fenced_blocks(content: str) -> List[str]:
    """Find all fenced code blocks in the content."""
    pattern = re.compile(r'```(?:[^`\n]*\n)?(.*?)```', re.DOTALL)
    return pattern.findall(content)

def find_paragraph_clusters(content: str) -> List[str]:
    """Find paragraph clusters that start with 'You are'."""
    paragraphs = re.split(r'\n\s*\n', content)
    clusters = []
    current_cluster = []
    
    for para in paragraphs:
        if YOU_ARE_PATTERN.search(para):
            if current_cluster:
                clusters.append('\n\n'.join(current_cluster))
            current_cluster = [para]
        elif current_cluster:
            current_cluster.append(para)
    
    if current_cluster:
        clusters.append('\n\n'.join(current_cluster))
    
    return clusters

def extract_system_prompt(content: str, filepath: Path) -> Optional[str]:
    """Extract system prompt using various heuristics."""
    # Strategy 1: Find fenced blocks near system prompt headers
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if SYSTEM_HEADERS.match(line):
            # Look for the next fenced block
            block_content = '\n'.join(lines[i:])
            fenced_blocks = find_fenced_blocks(block_content)
            if fenced_blocks:
                return fenced_blocks[0].strip()
    
    # Strategy 2: Find the longest fenced block that looks like a system prompt
    fenced_blocks = find_fenced_blocks(content)
    prompt_blocks = [block for block in fenced_blocks if PROMPT_INDICATORS.search(block)]
    if prompt_blocks:
        return max(prompt_blocks, key=len).strip()
    
    # Strategy 3: Find the largest paragraph cluster starting with "You are"
    clusters = find_paragraph_clusters(content)
    if clusters:
        return max(clusters, key=len).strip()
    
    return None

def process_file(filepath: Path) -> Dict:
    """Process a single Markdown file and extract system prompt."""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    vendor, model_hint, date = extract_metadata_from_filename(filepath)
    system_text = extract_system_prompt(content, filepath)
    
    if not system_text:
        console.log(f"[yellow]Warning: No system prompt found in {filepath}[/yellow]")
        return None
    
    return {
        "source_path": str(filepath.relative_to(RAW_DIR)),
        "source_url": None,
        "vendor": vendor,
        "model_hint": model_hint,
        "date": date,
        "system_text": system_text,
        "tokens": 0,  # Placeholder, will be filled by normalizer
        "flags": {
            "too_short": False,
            "too_long": False,
            "placeholder_found": False,
            "sensitive": False
        }
    }

@app.command()
def main(
    input_dir: Path = typer.Option(RAW_DIR, help="Directory containing raw Markdown files"),
    output_file: Path = typer.Option(BUILD_DIR / "parsed.jsonl", help="Output JSONL file")
) -> None:
    """
    Parse system prompts from Markdown files and output to JSONL.
    """
    try:
        # Ensure output directory exists
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task = progress.add_task("Processing files...", total=None)
            
            # Process all Markdown files
            with open(output_file, 'w', encoding='utf-8') as out:
                for md_file in input_dir.rglob("*.md"):
                    result = process_file(md_file)
                    if result:
                        # Write as single line JSON
                        json.dump(result, out, ensure_ascii=False)
                        out.write('\n')
                    progress.update(task, advance=1)
        
        console.log(f"Parsing complete. Results written to {output_file}")
        
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app()
