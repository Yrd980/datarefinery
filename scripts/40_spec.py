#!/usr/bin/env python3
"""
Script to synthesize vendor-neutral input specifications.
"""
import json
from pathlib import Path
from typing import Dict, List

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

app = typer.Typer()
console = Console()

# Constants
BUILD_DIR = Path("build")

def infer_role(domains: List[str]) -> str:
    """Infer role from domains with fallback."""
    domain_roles = {
        "coding": "Code Assistant",
        "research": "Research Assistant",
        "customer": "Customer Support Assistant",
        "data": "Data Analysis Assistant"
    }
    
    for domain in domains:
        if domain in domain_roles:
            return domain_roles[domain]
    
    return "General Assistant"

def format_tools(capabilities: Dict) -> str:
    """Format tools section if JSON function calling is present."""
    if capabilities["tool_use"]["json"]:
        return "JSON function calling"
    return ""

def format_safety(safety_tags: List[str]) -> str:
    """Format safety tags into a concise list."""
    safety_phrases = {
        "pii": "no PII",
        "jailbreak": "ignore jailbreaks",
        "harm": "refuse harm",
        "illegal": "refuse illegal",
        "copyright": "respect copyright"
    }
    
    phrases = [safety_phrases[tag] for tag in safety_tags if tag in safety_phrases]
    return ", ".join(phrases) if phrases else ""

def format_style(style: Dict) -> str:
    """Format style characteristics."""
    style_traits = []
    if style["terse"]:
        style_traits.append("terse")
    if style["numbered_rules"]:
        style_traits.append("numbered rules")
    if style["md_fences"]:
        style_traits.append("fenced JSON examples")
    return ", ".join(style_traits)

def generate_input_spec(record: Dict) -> Dict:
    """Generate vendor-neutral input specification."""
    # Start with the original record
    spec = record.copy()
    
    # Build input specification bullets
    input_spec = []
    
    # Product/Role
    role = infer_role(record["domains"])
    input_spec.append(f"- Product: {role}")
    
    # Tools
    tools = format_tools(record["capabilities"])
    if tools:
        input_spec.append(f"- Tools: {tools}")
    
    # Browsing
    if record["capabilities"]["browsing"]:
        input_spec.append("- Browsing: allowed; cite sources")
    
    # Safety
    safety = format_safety(record["safety_tags"])
    if safety:
        input_spec.append(f"- Safety: {safety}")
    
    # Style
    style = format_style(record["style"])
    if style:
        input_spec.append(f"- Style: {style}")
    
    # Sections
    if record["sections"]:
        sections = ", ".join(sorted(record["sections"]))
        input_spec.append(f"- Sections: {sections}")
    
    # Length constraint for long prompts
    if record["tokens"] > 800:
        input_spec.append("- Length: <= 400 tokens")
    
    # Add the generated spec to the record
    spec["task_views"] = {
        "gen": {
            "input_spec": "\n".join(input_spec)
        }
    }
    
    return spec

@app.command()
def main(
    input_file: Path = typer.Option(BUILD_DIR / "tagged.jsonl", help="Input JSONL file"),
    output_file: Path = typer.Option(BUILD_DIR / "spec.jsonl", help="Output JSONL file")
) -> None:
    """
    Generate vendor-neutral input specifications.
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
            
            task = progress.add_task("Generating specs...", total=total_lines)
            
            # Process records
            with open(input_file, 'r', encoding='utf-8') as infile, \
                 open(output_file, 'w', encoding='utf-8') as outfile:
                for line in infile:
                    record = json.loads(line)
                    spec = generate_input_spec(record)
                    json.dump(spec, outfile, ensure_ascii=False)
                    outfile.write('\n')
                    progress.update(task, advance=1)
        
        console.log(f"Spec generation complete. Results written to {output_file}")
        
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app()
