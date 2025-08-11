#!/usr/bin/env python3
"""
Script to collect and process leaked system prompts from a Git repository.
"""
import hashlib
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import typer
import yaml
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

# Constants
DEFAULT_REPO_URL = "https://github.com/jujumilk3/leaked-system-prompts.git"
CACHE_DIR = Path(".cache/leaked")
RAW_DIR = Path("raw")

console = Console()
app = typer.Typer()

def compute_sha256(file_path: Path) -> str:
    """Compute SHA256 hash of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return f"sha256:{sha256_hash.hexdigest()}"

def clone_repo(repo_url: str, commit: Optional[str] = None) -> None:
    """Clone repository and checkout specific commit if provided."""
    if not CACHE_DIR.exists():
        console.log(f"Cloning {repo_url} into {CACHE_DIR}...")
        subprocess.run(["git", "clone", repo_url, str(CACHE_DIR)], check=True)
    
    if commit:
        console.log(f"Checking out commit {commit}...")
        subprocess.run(["git", "-C", str(CACHE_DIR), "checkout", commit], check=True)

def process_files() -> Dict:
    """Process all .md files and compute their metadata."""
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_files": 0,
        "files": []
    }
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Processing files...", total=None)
        
        for md_file in CACHE_DIR.rglob("*.md"):
            relative_path = md_file.relative_to(CACHE_DIR)
            target_path = RAW_DIR / relative_path
            
            # Create parent directories if they don't exist
            target_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Copy file
            shutil.copy2(md_file, target_path)
            
            # Compute metadata
            file_stat = target_path.stat()
            file_info = {
                "path": str(relative_path),
                "size": file_stat.st_size,
                "mtime": datetime.fromtimestamp(file_stat.st_mtime, timezone.utc).isoformat(),
                "sha256": compute_sha256(target_path)
            }
            manifest["files"].append(file_info)
            manifest["total_files"] += 1
            
            progress.update(task, advance=1)
    
    return manifest

@app.command()
def main(
    repo_url: str = typer.Option(DEFAULT_REPO_URL, help="Repository URL to clone"),
    commit: Optional[str] = typer.Option(None, help="Optional commit hash to checkout")
) -> None:
    """
    Clone repository, process Markdown files, and generate manifest.
    """
    try:
        # Ensure raw directory exists
        RAW_DIR.mkdir(exist_ok=True)
        
        # Clone repository
        clone_repo(repo_url, commit)
        
        # Process files and generate manifest
        manifest = process_files()
        
        # Add repository information
        manifest["repo_url"] = repo_url
        if commit:
            manifest["commit_hash"] = commit
        else:
            # Get current commit hash
            result = subprocess.run(
                ["git", "-C", str(CACHE_DIR), "rev-parse", "HEAD"],
                capture_output=True,
                text=True,
                check=True
            )
            manifest["commit_hash"] = result.stdout.strip()
        
        # Write manifest
        with open("manifest.yaml", "w") as f:
            yaml.safe_dump(manifest, f, sort_keys=False)
        
        console.log(f"Successfully processed {manifest['total_files']} files.")
        console.log("Manifest written to manifest.yaml")
        
    except Exception as e:
        console.print(f"[red]Error: {str(e)}[/red]")
        raise typer.Exit(1)

if __name__ == "__main__":
    app()
