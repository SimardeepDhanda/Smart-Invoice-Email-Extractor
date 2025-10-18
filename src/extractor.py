"""Main invoice extraction logic."""

import os
import json
from typing import Dict, Any, Optional, List
from dotenv import load_dotenv
import openai

from .validators import InvoiceData, validate_invoice_data, create_default_line_item
from .parsers import (
    extract_currency,
    extract_amounts,
    extract_invoice_number,
    extract_payment_method,
    extract_vendor_from_headers,
    extract_vendor_from_context,
    extract_line_items,
    determine_document_type,
    detect_vendor,
    categorize_expense,
    extract_date,
    extract_vendor_heuristic,
    clean_vendor_name,
    extract_raw_excerpt
)


class InvoiceExtractor:
    """Main class for extracting invoice data from text."""
    
    def __init__(self, use_llm: bool = False):
        """Initialize the extractor."""
        self.use_llm = use_llm
        if use_llm:
            load_dotenv()
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                raise ValueError("OPENAI_API_KEY not found in environment variables")
            openai.api_key = api_key
    
    def extract(self, text: str, source: str = "stdin") -> InvoiceData:
        """Extract invoice data from text."""
        # Extract raw excerpt first
        raw_excerpt = extract_raw_excerpt(text)
        
        # Extract basic data using deterministic methods
        extracted_data = self._extract_deterministic(text, source, raw_excerpt)
        
        # Use LLM fallback if enabled and key fields are missing
        if self.use_llm and self._needs_llm_fallback(extracted_data):
            try:
                llm_data = self._extract_with_llm(text, source, raw_excerpt)
                # Merge LLM data with deterministic data (LLM takes precedence)
                extracted_data.update(llm_data)
            except Exception as e:
                import sys
                print(f"Warning: LLM extraction failed: {e}", file=sys.stderr)
        
        # Validate and return
        return validate_invoice_data(extracted_data)
    
    def _extract_deterministic(self, text: str, source: str, raw_excerpt: str) -> Dict[str, Any]:
        """Extract data using deterministic parsing methods."""
        # Extract currency
        currency = extract_currency(text)
        
        # Extract amounts
        amounts = extract_amounts(text)
        total = amounts.get('total', 0.0)
        subtotal = amounts.get('subtotal', 0.0)
        tax = amounts.get('tax', 0.0)
        
        # Extract invoice number
        invoice_number = extract_invoice_number(text)
        
        # Extract payment method
        payment_method = extract_payment_method(text)
        
        # Extract vendor
        vendor = (
            extract_vendor_from_headers(text) or
            extract_vendor_from_context(text) or
            extract_vendor_heuristic(text)
        )
        
        if vendor:
            vendor = clean_vendor_name(vendor)
        
        # Detect vendor if not found or if it looks like a description
        if not vendor or len(vendor) > 30 or 'trip' in vendor.lower() or 'ride' in vendor.lower():
            detected_vendor, _ = detect_vendor(text)
            if detected_vendor:
                vendor = detected_vendor
            elif not vendor:
                vendor = "Unknown Vendor"
        
        # Extract date
        date_str = extract_date(text)
        if not date_str:
            # Fallback to today's date
            from datetime import datetime
            date_str = datetime.now().strftime('%Y-%m-%d')
        
        # Determine document type
        document_type = determine_document_type(text)
        
        # For receipts, if no subtotal/tax found but total exists, 
        # treat total as the final amount (common for receipts)
        if document_type == 'receipt' and total > 0 and subtotal == 0 and tax == 0:
            # This is normal for receipts - they often just show the final total
            pass
        elif document_type == 'invoice' and total > 0 and subtotal == 0 and tax == 0:
            # For invoices, if we have a total but no subtotal/tax, 
            # assume the total includes everything
            subtotal = total
        
        # Extract line items
        line_items = extract_line_items(text)
        if not line_items and total > 0:
            # Create default line item
            line_items = [create_default_line_item(vendor, total)]
        
        # Categorize expense
        category, confidence = categorize_expense(vendor, text)
        
        return {
            'source': source,
            'document_type': document_type,
            'vendor': vendor,
            'invoice_number': invoice_number,
            'date': date_str,
            'currency': currency,
            'subtotal': subtotal,
            'tax': tax,
            'total': total,
            'payment_method': payment_method,
            'line_items': line_items,
            'category_guess': category,
            'category_confidence': confidence,
            'raw_excerpt': raw_excerpt
        }
    
    def _needs_llm_fallback(self, data: Dict[str, Any]) -> bool:
        """Check if LLM fallback is needed for missing key fields."""
        # Check if critical fields are missing or empty
        critical_fields = ['vendor', 'total']
        
        for field in critical_fields:
            if not data.get(field) or (isinstance(data.get(field), str) and data.get(field).strip() == ''):
                return True
        
        # Check if total is 0 (might indicate parsing failure)
        if data.get('total', 0) == 0:
            return True
        
        return False
    
    def _extract_with_llm(self, text: str, source: str, raw_excerpt: str) -> Dict[str, Any]:
        """Extract data using OpenAI LLM."""
        prompt = f"""
Extract invoice data from the following email text and return ONLY a valid JSON object matching this exact structure:

{{
    "source": "{source}",
    "document_type": "invoice|receipt|unknown",
    "vendor": "vendor name",
    "invoice_number": "invoice number or null",
    "date": "YYYY-MM-DD",
    "currency": "USD|CAD|EUR|GBP|JPY|unknown",
    "subtotal": 0.0,
    "tax": 0.0,
    "total": 0.0,
    "payment_method": "payment method or null",
    "line_items": [
        {{
            "description": "item description",
            "quantity": 1.0,
            "unit_price": 0.0,
            "amount": 0.0
        }}
    ],
    "category_guess": "Meals & Entertainment|Software|Travel|Transportation|Supplies|Other",
    "category_confidence": 0.0,
    "raw_excerpt": "{raw_excerpt[:200]}..."
}}

Email text:
{text}

Rules:
- Extract exact monetary amounts (numbers only, no currency symbols)
- Use "unknown" for document_type if unclear
- Use "unknown" for currency if not specified
- Set category_confidence between 0.0 and 1.0
- If no line items found, create one with description=vendor and amount=total
- Return ONLY the JSON object, no other text
"""
        
        try:
            response = openai.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a data extraction assistant. Extract invoice data and return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=1000
            )
            
            # Parse the response
            response_text = response.choices[0].message.content.strip()
            
            # Try to extract JSON from response
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            llm_data = json.loads(response_text)
            
            # Validate the LLM response
            validate_invoice_data(llm_data)
            
            return llm_data
            
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM returned invalid JSON: {e}")
        except Exception as e:
            raise ValueError(f"LLM extraction failed: {e}")
    
    def extract_from_file(self, file_path: str) -> InvoiceData:
        """Extract invoice data from a file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            return self.extract(text, file_path)
        except Exception as e:
            raise IOError(f"Error reading file {file_path}: {e}")
    
    def extract_from_stdin(self) -> InvoiceData:
        """Extract invoice data from stdin."""
        try:
            import sys
            text = sys.stdin.read()
            return self.extract(text, "stdin")
        except Exception as e:
            raise IOError(f"Error reading from stdin: {e}")
