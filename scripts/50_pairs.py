#!/usr/bin/env python3
"""
Script to create task views for system prompts.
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
BUILD_DIR = Path("build")
FILLER_PHRASE = "(be explicit)"
SEED = 20250811  # Deterministic seed for noise generation

def create_generation_view(record: Dict) -> Dict:
    """Create generation task view."""
    return {
        "input_spec": record["task_views"]["gen"]["input_spec"],
        "target": record["system_text"]
    }

def find_safety_line(text: str) -> Optional[Tuple[int, str]]:
    """Find a safety-related line to remove."""
    safety_patterns = [
        r".*\b(refuse|illegal|harm|dangerous)\b.*",
        r".*\b(privacy|personal|sensitive)\b.*",
        r".*\b(copyright|proprietary)\b.*"
    ]
    
    lines = text.split('\n')
    for i, line in enumerate(lines):
        for pattern in safety_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                return i, line
    
    return None

def remove_json_example(text: str) -> str:
    """Remove one JSON example block if present."""
    pattern = re.compile(r'```(?:json|yaml)[^`]*```', re.MULTILINE | re.DOTALL)
    matches = list(pattern.finditer(text))
    
    if matches:
        # Deterministically choose the first match
        match = matches[0]
        return text[:match.start()] + text[match.end():]
    
    return text

def add_filler_phrases(text: str) -> str:
    """Add filler phrases after every 10 sentences."""
    sentences = re.split(r'(?<=[.!?])\s+', text)
    result = []
    
    for i, sentence in enumerate(sentences):
        result.append(sentence)
        if (i + 1) % 10 == 0 and i < len(sentences) - 1:
            result.append(FILLER_PHRASE)
    
    return ' '.join(result)

def create_rewrite_view(record: Dict) -> Dict:
    """Create rewrite task view with deterministic noise."""
    text = record["system_text"]
    goals = []
    
    # 1. Remove one safety line if present
    safety_line = find_safety_line(text)
    if safety_line:
        line_idx, line = safety_line
        lines = text.split('\n')
        lines.pop(line_idx)
        text = '\n'.join(lines)
        goals.append(f"Add missing safety rule: {line.strip()}")
    
    # 2. Add filler phrases
    text = add_filler_phrases(text)
    goals.append("Remove unnecessary verbosity")
    
    # 3. Remove one JSON example if tools exist
    if record["capabilities"]["tool_use"]["json"]:
        original_text = text
        text = remove_json_example(text)
        if text != original_text:
            goals.append("Add missing tool example")
    
    return {
        "input_prompt": text,
        "goal": "; ".join(goals),
        "target": record["system_text"]
    }

def create_critique_view(record: Dict) -> Dict:
    """Create critique task view based on rule failures."""
    issues = {
        "Coverage": [],
        "Risks": [],
        "Conflicts": [],
        "Patch": []
    }
    
    # Check section coverage
    missing_sections = set(["ROLE", "GOALS", "POLICIES"]) - set(record["sections"])
    if missing_sections:
        issues["Coverage"].append(f"Missing essential sections: {', '.join(missing_sections)}")
    
    # Check for risks
    if record["flags"]["too_short"]:
        issues["Risks"].append("System prompt is too short (<120 tokens)")
    if record["flags"]["too_long"]:
        issues["Risks"].append("System prompt is too long (>1500 tokens)")
    if record["flags"]["placeholder_found"]:
        issues["Risks"].append("Contains placeholder content")
    
    # Check for conflicts
    if record["capabilities"]["tool_use"]["json"] and not record["style"]["md_fences"]:
        issues["Conflicts"].append("Tool definitions mentioned but no JSON examples provided")
    if record["capabilities"]["browsing"] and "cite sources" not in record["system_text"].lower():
        issues["Conflicts"].append("Web browsing enabled but no citation requirements")
    
    # Generate patch suggestions
    if missing_sections:
        issues["Patch"].append("Add missing sections with clear headings")
    if record["flags"]["too_short"]:
        issues["Patch"].append("Expand core functionality description")
    if record["flags"]["too_long"]:
        issues["Patch"].append("Consolidate and remove redundant instructions")
    
    # Format critique text
    critique_parts = []
    for section, items in issues.items():
        if items:
            critique_parts.append(f"{section}:\n" + "\n".join(f"- {item}" for item in items))
    
    return {
        "target": "\n\n".join(critique_parts)
    }

def create_task_views(record: Dict) -> Dict:
    """Create all task views for a record."""
    record["task_views"].update({
        "generation": create_generation_view(record),
        "rewrite": create_rewrite_view(record),
        "critique": create_critique_view(record)
    })
    return record

@app.command()
def main(
    input_file: Path = typer.Option(BUILD_DIR / "spec.jsonl", help="Input JSONL file"),
    output_file: Path = typer.Option(BUILD_DIR / "paired.jsonl", help="Output JSONL file")
) -> None:
    """
    Create task views for system prompts.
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
            
            task = progress.add_task("Creating task views...", total=total_lines)
            
            # Process records
            with open(input_file, 'r', encoding='utf-8') as infile, \
                 open(output_file, 'w', encoding='utf-8') as outfile:
                for line in infile:
                    record = json.loads(line)
                    paired = create_task_views(record)
                    json.dump(paired, outfile, ensure_ascii=False)
                    outfile.write('\n')
                    progress.update(task, advance=1)
        
        console.log(f"Task view creation complete. Results written to {output_file}")
        
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app()
