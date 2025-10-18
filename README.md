# Wave Invoice Extractor

A CLI tool that parses raw invoice and receipt emails to extract structured data for Wave accounting software.

## Problem

Freelancers and small businesses receive invoices and receipts via email but need to manually enter this data into accounting tools like Wave. This tool automates the extraction process by parsing email text and outputting structured JSON and CSV data.

## Quick Demo (30 seconds)

```bash
# Show sample email
cat src/sample_data/email_uber.txt

# Parse and extract data
python -m src.cli parse --input src/sample_data/email_uber.txt --out out/uber.json --csv out/expenses.csv

# View results
cat out/uber.json
cat out/expenses.csv
```

## Installation & Usage

```bash
# Setup environment
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Basic usage
python -m src.cli parse --input src/sample_data/email_uber.txt --out out/uber.json --csv out/expenses.csv

# Read from stdin
cat email.txt | python -m src.cli parse --out out/result.json --csv out/expenses.csv

# Use LLM fallback (requires OpenAI API key)
cp env.example .env
# Edit .env and add your OPENAI_API_KEY
python -m src.cli parse --input email.txt --out out/result.json --csv out/expenses.csv --use-llm
```

## Optional LLM Fallback

When deterministic parsing fails to extract key fields, the tool can use OpenAI's API for intelligent extraction. Set `OPENAI_API_KEY` in your `.env` file and use the `--use-llm` flag.

## Wave Integration

The tool outputs structured JSON that can be easily transformed to Wave's format. For example:

```json
{
  "source": "email_uber.txt",
  "document_type": "receipt",
  "vendor": "Uber",
  "date": "2025-07-05",
  "currency": "CAD",
  "total": 18.45,
  "category_guess": "Transportation"
}
```

This maps directly to Wave's expense entry fields.

## Limitations & Next Steps

- Currently supports English text only
- Limited vendor recognition (can be extended)
- No OCR for image attachments
- Future: Direct Wave API integration, batch processing, webhook support

## Testing

```bash
pytest tests/
```
