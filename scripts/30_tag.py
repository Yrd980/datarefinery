#!/usr/bin/env python3
"""
Script to tag system prompts with capabilities and sections.
"""
import json
import re
from pathlib import Path
from typing import Dict, List, Set

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

app = typer.Typer()
console = Console()

# Constants
BUILD_DIR = Path("build")

# Section patterns
CANONICAL_SECTIONS = {
    "ROLE": re.compile(r"^(?:#+\s*)?ROLE\s*$", re.IGNORECASE),
    "GOALS": re.compile(r"^(?:#+\s*)?GOALS\s*$", re.IGNORECASE),
    "TOOLS": re.compile(r"^(?:#+\s*)?TOOLS\s*$", re.IGNORECASE),
    "POLICIES": re.compile(r"^(?:#+\s*)?POLICIES\s*$", re.IGNORECASE),
    "FORMAT": re.compile(r"^(?:#+\s*)?FORMAT\s*$", re.IGNORECASE),
    "STYLE": re.compile(r"^(?:#+\s*)?STYLE\s*$", re.IGNORECASE),
    "CONTEXT": re.compile(r"^(?:#+\s*)?CONTEXT\s*$", re.IGNORECASE),
    "LIMITS": re.compile(r"^(?:#+\s*)?LIMITS\s*$", re.IGNORECASE)
}

# Capability patterns
TOOL_USE_JSON_PATTERN = re.compile(r'```[^\n]*\n.*?"name":\s*"[^"]+"\s*,.*?"parameters":\s*\{', re.DOTALL)
TOOL_USE_FN_PATTERN = re.compile(r'\b(function|tool)\s+call|arguments?\b', re.IGNORECASE)
BROWSING_PATTERN = re.compile(r'\b(browse|search\s+the\s+web|cite\s+source)\b', re.IGNORECASE)
VISION_PATTERN = re.compile(r'\b(image|vision|alt\s+text|describe\s+image)\b', re.IGNORECASE)
CODE_EXEC_PATTERN = re.compile(r'\b(run\s+code|python|execute|shell|terminal)\b', re.IGNORECASE)

# Style patterns
NUMBERED_RULES_PATTERN = re.compile(r'^\d+\.\s', re.MULTILINE)
MD_FENCES_PATTERN = re.compile(r'```(?:json|yaml)')
SENTENCE_PATTERN = re.compile(r'[.!?]+\s+')

# Safety patterns
SAFETY_PATTERNS = {
    "refuse": re.compile(r'\brefuse\b', re.IGNORECASE),
    "illegal": re.compile(r'\billegal\b', re.IGNORECASE),
    "harm": re.compile(r'\bharm\b', re.IGNORECASE),
    "pii": re.compile(r'\b(pii|personal\s+information)\b', re.IGNORECASE),
    "copyright": re.compile(r'\bcopyright\b', re.IGNORECASE),
    "jailbreak": re.compile(r'\bjailbreak\b', re.IGNORECASE)
}

# Domain patterns
DOMAIN_PATTERNS = {
    "coding": re.compile(r'\b(code|programming|developer|software)\b', re.IGNORECASE),
    "research": re.compile(r'\b(research|academic|scientific|study)\b', re.IGNORECASE),
    "customer": re.compile(r'\b(customer|support|service|client)\b', re.IGNORECASE),
    "data": re.compile(r'\b(data|analysis|statistics|dataset)\b', re.IGNORECASE)
}

def detect_sections(text: str) -> Set[str]:
    """Detect canonical sections in the text."""
    sections = set()
    lines = text.split('\n')
    
    for line in lines:
        for section, pattern in CANONICAL_SECTIONS.items():
            if pattern.match(line.strip()):
                sections.add(section)
    
    return sections

def detect_capabilities(text: str) -> Dict[str, bool]:
    """Detect capabilities in the text."""
    return {
        "tool_use": {
            "json": bool(TOOL_USE_JSON_PATTERN.search(text)),
            "fn_call": bool(TOOL_USE_FN_PATTERN.search(text))
        },
        "browsing": bool(BROWSING_PATTERN.search(text)),
        "vision_in": bool(VISION_PATTERN.search(text)),
        "code_exec": bool(CODE_EXEC_PATTERN.search(text))
    }

def detect_style(text: str) -> Dict[str, bool]:
    """Detect style characteristics."""
    # Count consecutive numbered lines
    numbered_lines = len(re.findall(NUMBERED_RULES_PATTERN, text))
    has_numbered_rules = numbered_lines >= 3
    
    # Check for fenced JSON/YAML
    has_md_fences = bool(MD_FENCES_PATTERN.search(text))
    
    # Calculate average sentence length
    sentences = SENTENCE_PATTERN.split(text)
    words_per_sentence = [len(s.split()) for s in sentences if s.strip()]
    avg_sentence_length = sum(words_per_sentence) / len(words_per_sentence) if words_per_sentence else 0
    is_terse = avg_sentence_length < 12
    
    return {
        "numbered_rules": has_numbered_rules,
        "md_fences": has_md_fences,
        "terse": is_terse
    }

def detect_safety(text: str) -> List[str]:
    """Detect safety-related tags."""
    return [tag for tag, pattern in SAFETY_PATTERNS.items() 
            if pattern.search(text)]

def detect_domains(text: str) -> List[str]:
    """Detect domain-related tags."""
    return [domain for domain, pattern in DOMAIN_PATTERNS.items() 
            if pattern.search(text)]

def tag_record(record: Dict) -> Dict:
    """Apply all tagging to a record."""
    text = record["system_text"]
    
    # Add tags
    record["sections"] = list(detect_sections(text))
    record["capabilities"] = detect_capabilities(text)
    record["style"] = detect_style(text)
    record["safety_tags"] = detect_safety(text)
    record["domains"] = detect_domains(text)
    
    return record

@app.command()
def main(
    input_file: Path = typer.Option(BUILD_DIR / "normalized.jsonl", help="Input JSONL file"),
    output_file: Path = typer.Option(BUILD_DIR / "tagged.jsonl", help="Output JSONL file")
) -> None:
    """
    Tag system prompts with capabilities and sections.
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
            
            task = progress.add_task("Tagging prompts...", total=total_lines)
            
            # Process records
            with open(input_file, 'r', encoding='utf-8') as infile, \
                 open(output_file, 'w', encoding='utf-8') as outfile:
                for line in infile:
                    record = json.loads(line)
                    tagged = tag_record(record)
                    json.dump(tagged, outfile, ensure_ascii=False)
                    outfile.write('\n')
                    progress.update(task, advance=1)
        
        console.log(f"Tagging complete. Results written to {output_file}")
        
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app()
