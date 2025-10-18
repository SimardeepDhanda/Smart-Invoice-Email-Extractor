"""IO utilities for file operations."""

import os
import json
import csv
from pathlib import Path
from typing import Dict, Any, List
import sys


def ensure_directory_exists(file_path: str) -> None:
    """Ensure the directory for the given file path exists."""
    directory = os.path.dirname(file_path)
    if directory and not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)


def read_input_file(file_path: str) -> str:
    """Read content from a file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        raise FileNotFoundError(f"Input file not found: {file_path}")
    except Exception as e:
        raise IOError(f"Error reading file {file_path}: {str(e)}")


def read_stdin() -> str:
    """Read content from stdin."""
    try:
        return sys.stdin.read()
    except Exception as e:
        raise IOError(f"Error reading from stdin: {str(e)}")


def write_json(data: Dict[str, Any], file_path: str) -> None:
    """Write data as pretty JSON to file."""
    ensure_directory_exists(file_path)
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        raise IOError(f"Error writing JSON to {file_path}: {str(e)}")


def print_json(data: Dict[str, Any]) -> None:
    """Print data as pretty JSON to stdout."""
    print(json.dumps(data, indent=2, ensure_ascii=False))


def append_csv_row(data: Dict[str, Any], file_path: str) -> None:
    """Append a row to CSV file, creating headers if file doesn't exist."""
    ensure_directory_exists(file_path)
    
    # Define CSV headers
    headers = [
        'date', 'vendor', 'document_type', 'category_guess', 'category_confidence',
        'currency', 'total', 'tax', 'invoice_number', 'source'
    ]
    
    # Prepare row data
    row_data = [
        data.get('date', ''),
        data.get('vendor', ''),
        data.get('document_type', ''),
        data.get('category_guess', ''),
        data.get('category_confidence', ''),
        data.get('currency', ''),
        data.get('total', ''),
        data.get('tax', ''),
        data.get('invoice_number', ''),
        data.get('source', '')
    ]
    
    file_exists = os.path.exists(file_path)
    
    try:
        with open(file_path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Write headers if file is new
            if not file_exists:
                writer.writerow(headers)
            
            # Write data row
            writer.writerow(row_data)
    except Exception as e:
        raise IOError(f"Error writing CSV to {file_path}: {str(e)}")


def get_file_size(file_path: str) -> int:
    """Get file size in bytes."""
    try:
        return os.path.getsize(file_path)
    except OSError:
        return 0
