#!/usr/bin/env python3
"""
Script for quality control, deduplication, splitting, and packing the dataset.
"""
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple

import jsonschema
import simhash
import typer
import xxhash
import yaml
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

app = typer.Typer()
console = Console()

# Constants
BUILD_DIR = Path("build")
DATA_DIR = Path("data")
CARDS_DIR = Path("cards")
SCHEMA_DIR = Path("schema")
SEED = 20250811

# Load schema
with open(SCHEMA_DIR / "dataset.schema.json", "r") as f:
    SCHEMA = json.load(f)

def compute_xxhash64(text: str) -> str:
    """Compute xxHash64 of text."""
    return xxhash.xxh64(text.encode()).hexdigest()

def compute_sha256(text: str) -> str:
    """Compute SHA256 hash of text."""
    return f"sha256:{hashlib.sha256(text.encode()).hexdigest()}"

def compute_simhash(text: str) -> int:
    """Compute SimHash of text."""
    return simhash.compute(text)

def compute_section_simhashes(text: str) -> Dict[str, int]:
    """Compute SimHash for each section."""
    sections = {}
    current_section = "default"
    current_text = []
    
    for line in text.split('\n'):
        if re.match(r'^#+\s+\w+', line):
            if current_text:
                sections[current_section] = simhash.compute('\n'.join(current_text))
            current_section = line.strip('#').strip()
            current_text = []
        else:
            current_text.append(line)
    
    if current_text:
        sections[current_section] = simhash.compute('\n'.join(current_text))
    
    return sections

def is_near_duplicate(text1: str, text2: str, threshold: int = 3) -> bool:
    """Check if two texts are near-duplicates using SimHash."""
    hash1 = compute_simhash(text1)
    hash2 = compute_simhash(text2)
    
    # Check full text similarity
    if simhash.hamming_distance(hash1, hash2) <= threshold:
        return True
    
    # Check section-wise similarity
    sections1 = compute_section_simhashes(text1)
    sections2 = compute_section_simhashes(text2)
    
    common_sections = set(sections1.keys()) & set(sections2.keys())
    if common_sections:
        for section in common_sections:
            if simhash.hamming_distance(sections1[section], sections2[section]) <= threshold:
                return True
    
    return False

def check_sensitive_content(text: str) -> bool:
    """Check for sensitive content patterns."""
    patterns = [
        r'<INTERNAL>',
        r'<SECRET>',
        r'@[\w.-]+\.(com|org|net|edu)',  # Email domains
        r'\.lan\b',
        r'(?:key|token|secret|password)\s*[:=]\s*[\w-]+',  # API keys/tokens
    ]
    
    for pattern in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return True
    
    return False

def generate_id(record: Dict) -> str:
    """Generate a unique ID for a record."""
    text_hash = compute_xxhash64(record["system_text"])
    return f"{record['vendor']}_{record['model_hint']}_{record['date']}__{text_hash}"

def assign_split(records: List[Dict]) -> List[Dict]:
    """Assign train/val/test splits with vendor stratification."""
    # Group by vendor
    vendor_groups = defaultdict(list)
    for record in records:
        vendor_groups[record["vendor"]].append(record)
    
    # Assign splits for each vendor
    splits = {"train": [], "val": [], "test": []}
    for vendor, group in vendor_groups.items():
        n = len(group)
        train_size = int(n * 0.8)
        val_size = int(n * 0.1)
        
        # Deterministic shuffle using the seed
        import random
        rng = random.Random(SEED)
        shuffled = group.copy()
        rng.shuffle(shuffled)
        
        splits["train"].extend(shuffled[:train_size])
        splits["val"].extend(shuffled[train_size:train_size + val_size])
        splits["test"].extend(shuffled[train_size + val_size:])
    
    # Balance capabilities across splits
    for split_name, split_records in splits.items():
        capability_counts = Counter()
        for record in split_records:
            for cap, enabled in record["capabilities"].items():
                if isinstance(enabled, bool) and enabled:
                    capability_counts[cap] += 1
                elif isinstance(enabled, dict):
                    for subcap, subenabled in enabled.items():
                        if subenabled:
                            capability_counts[f"{cap}.{subcap}"] += 1
        
        console.log(f"{split_name} capability distribution:")
        for cap, count in capability_counts.most_common():
            console.log(f"  {cap}: {count}")
    
    return splits

def generate_dataset_card() -> str:
    """Generate dataset card markdown."""
    return """# Dataset Card: Leaked System Prompts

## Data Source
- Collection of leaked system prompts from various AI models
- Sourced from public repositories
- No generative labeling used

## Pipeline
1. Collection: Clone repository and process Markdown files
2. Parsing: Extract system prompts using deterministic heuristics
3. Normalization: Standardize text formatting and compute tokens
4. Tagging: Detect capabilities and sections using regex/rules
5. Spec Synthesis: Generate vendor-neutral input specifications
6. Task Views: Create generation/rewrite/critique tasks
7. QC & Split: Apply quality gates, deduplicate, and create splits

## Determinism
- All processing uses deterministic rules and regex patterns
- No LLM calls or generative labeling
- Fixed random seed (20250811) for reproducibility
- Consistent tokenization using tiktoken

## Known Risks
- May contain incomplete or outdated prompts
- Some prompts may be synthetic or modified
- Capability detection may have false positives/negatives
- Near-duplicate detection may miss some variants

## Usage Constraints
- For research and development only
- Not for production deployment
- Respect original model providers' terms of service
- Do not use for harmful or malicious purposes
"""

@app.command()
def main(
    input_file: Path = typer.Option(BUILD_DIR / "paired.jsonl", help="Input JSONL file"),
    schema_file: Path = typer.Option(SCHEMA_DIR / "dataset.schema.json", help="JSON Schema file")
) -> None:
    """
    Process final dataset with quality control, deduplication, and splitting.
    """
    try:
        # Create output directories
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        CARDS_DIR.mkdir(parents=True, exist_ok=True)
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            # Load and process records
            records = []
            duplicates = set()
            
            task = progress.add_task("Loading and validating records...", total=None)
            
            with open(input_file, 'r', encoding='utf-8') as f:
                for line in f:
                    record = json.loads(line)
                    
                    # Quality gates
                    if (record["flags"]["too_short"] or 
                        record["flags"]["too_long"] or 
                        len(set(record["sections"])) < 3):
                        continue
                    
                    # Check for sensitive content
                    record["flags"]["sensitive"] = check_sensitive_content(record["system_text"])
                    
                    # Generate ID and hash
                    record["id"] = generate_id(record)
                    record["hash"] = compute_sha256(record["system_text"])
                    
                    # Validate against schema
                    try:
                        jsonschema.validate(record, SCHEMA)
                    except jsonschema.exceptions.ValidationError as e:
                        console.log(f"[yellow]Validation error for {record['id']}: {e}[/yellow]")
                        continue
                    
                    records.append(record)
                    progress.update(task, advance=1)
            
            # Deduplication
            task = progress.add_task("Deduplicating records...", total=len(records))
            unique_records = []
            
            for i, record in enumerate(records):
                is_duplicate = False
                for j in range(i + 1, len(records)):
                    if is_near_duplicate(record["system_text"], records[j]["system_text"]):
                        # Keep the record with richer tags
                        if (len(record["sections"]) + len(record["capabilities"]) >
                            len(records[j]["sections"]) + len(records[j]["capabilities"])):
                            duplicates.add(records[j]["id"])
                        else:
                            is_duplicate = True
                            duplicates.add(record["id"])
                            break
                
                if not is_duplicate and record["id"] not in duplicates:
                    unique_records.append(record)
                progress.update(task, advance=1)
            
            # Split dataset
            task = progress.add_task("Splitting dataset...", total=None)
            splits = assign_split(unique_records)
            
            # Write splits
            for split_name, split_records in splits.items():
                output_file = DATA_DIR / f"{split_name}.jsonl"
                with open(output_file, 'w', encoding='utf-8') as f:
                    for record in split_records:
                        if not record["flags"]["sensitive"] or split_name != "train":
                            json.dump(record, f, ensure_ascii=False)
                            f.write('\n')
            
            # Generate dataset card
            with open(CARDS_DIR / "DATASET_CARD.md", 'w', encoding='utf-8') as f:
                f.write(generate_dataset_card())
            
            # Log statistics
            console.log("\nDataset Statistics:")
            console.log(f"Total records processed: {len(records)}")
            console.log(f"Unique records after deduplication: {len(unique_records)}")
            console.log(f"Records removed as duplicates: {len(duplicates)}")
            for split_name, split_records in splits.items():
                console.log(f"{split_name.capitalize()} split size: {len(split_records)}")
        
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app()
