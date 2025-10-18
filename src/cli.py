"""Command-line interface for the Wave Invoice Extractor."""

import argparse
import sys
import os
from typing import Optional

from .extractor import InvoiceExtractor
from .io_utils import (
    read_input_file,
    read_stdin,
    write_json,
    print_json,
    append_csv_row
)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Extract structured data from invoice/receipt emails",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Parse from file
  python -m src.cli parse --input email.txt --out result.json --csv expenses.csv
  
  # Parse from stdin
  cat email.txt | python -m src.cli parse --out result.json --csv expenses.csv
  
  # Use LLM fallback (requires OPENAI_API_KEY in .env)
  python -m src.cli parse --input email.txt --out result.json --csv expenses.csv --use-llm
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Parse command
    parse_parser = subparsers.add_parser('parse', help='Parse invoice from input')
    parse_parser.add_argument(
        '--input', '-i',
        help='Input file path (if omitted, reads from stdin)'
    )
    parse_parser.add_argument(
        '--out', '-o',
        required=True,
        help='Output JSON file path'
    )
    parse_parser.add_argument(
        '--csv', '-c',
        required=True,
        help='CSV file path to append results'
    )
    parse_parser.add_argument(
        '--use-llm',
        action='store_true',
        help='Use OpenAI LLM for fallback extraction'
    )
    
    args = parser.parse_args()
    
    if args.command != 'parse':
        parser.print_help()
        sys.exit(1)
    
    try:
        # Initialize extractor
        extractor = InvoiceExtractor(use_llm=args.use_llm)
        
        # Read input
        if args.input:
            invoice_data = extractor.extract_from_file(args.input)
        else:
            invoice_data = extractor.extract_from_stdin()
        
        # Convert to dict for output
        data_dict = invoice_data.model_dump()
        
        # Print to stdout
        print_json(data_dict)
        
        # Write to output file
        write_json(data_dict, args.out)
        
        # Append to CSV
        append_csv_row(data_dict, args.csv)
        
        print(f"Successfully processed invoice from {data_dict['source']}", file=sys.stderr)
        print(f"Results written to {args.out} and {args.csv}", file=sys.stderr)
        
    except ValueError as e:
        print(f"Validation error: {e}", file=sys.stderr)
        sys.exit(1)
    except FileNotFoundError as e:
        print(f"File error: {e}", file=sys.stderr)
        sys.exit(2)
    except IOError as e:
        print(f"File error: {e}", file=sys.stderr)
        sys.exit(2)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(3)


if __name__ == '__main__':
    main()
