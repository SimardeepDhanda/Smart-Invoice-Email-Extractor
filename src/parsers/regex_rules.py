"""Regex-based parsing rules for invoice data extraction."""

import re
from typing import Optional, List, Tuple, Dict, Any


def extract_currency(text: str) -> str:
    """Extract currency from text using symbols and codes."""
    # Currency symbols and their codes (order matters - check C$ before $)
    currency_patterns = [
        (r'C\$', 'CAD'),  # Canadian dollar
        (r'US\$', 'USD'),  # US dollar
        (r'\$', 'USD'),  # $ symbol (default to USD)
        (r'€', 'EUR'),  # Euro
        (r'£', 'GBP'),  # British pound
        (r'¥', 'JPY'),  # Japanese yen
    ]
    
    # Check for currency symbols first
    for pattern, currency in currency_patterns:
        if re.search(pattern, text):
            return currency
    
    # Check for currency codes (3-letter codes)
    currency_codes = ['USD', 'CAD', 'EUR', 'GBP', 'JPY', 'AUD', 'CHF', 'CNY']
    for code in currency_codes:
        if re.search(rf'\b{code}\b', text, re.IGNORECASE):
            return code
    
    return 'unknown'


def extract_amounts(text: str) -> Dict[str, float]:
    """Extract monetary amounts from text."""
    amounts = {}
    
    # Process each line separately to avoid cross-contamination
    lines = text.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
        
        # Check for total
        if re.search(r'\b(?:total|grand total|amount due|final amount)\b', line, re.IGNORECASE):
            match = re.search(r'\$?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', line)
            if match and 'total' not in amounts:
                amounts['total'] = float(match.group(1).replace(',', ''))
        
        # Check for subtotal
        elif re.search(r'\b(?:subtotal|sub-total|sub total)\b', line, re.IGNORECASE):
            match = re.search(r'\$?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', line)
            if match and 'subtotal' not in amounts:
                amounts['subtotal'] = float(match.group(1).replace(',', ''))
        
        # Check for tax
        elif re.search(r'\b(?:tax|gst|hst|vat|taxes)\b', line, re.IGNORECASE):
            match = re.search(r'\$?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', line)
            if match and 'tax' not in amounts:
                amounts['tax'] = float(match.group(1).replace(',', ''))
    
    return amounts


def extract_invoice_number(text: str) -> Optional[str]:
    """Extract invoice or receipt number."""
    patterns = [
        r'(?:invoice|inv|receipt|receipt #)\s*#?\s*:?\s*([A-Z0-9\-]+)',
        r'(?:invoice|inv|receipt|receipt #)\s*no\.?\s*:?\s*([A-Z0-9\-]+)',
        r'(?:invoice|inv|receipt|receipt #)\s*number\s*:?\s*([A-Z0-9\-]+)',
    ]
    
    for pattern in patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            invoice_num = match.group(1).strip()
            # Filter out common false positives and look for actual invoice numbers
            if (invoice_num.lower() not in ['from', 'to', 'date', 'total', 'amount'] and 
                len(invoice_num) > 2 and 
                ('inv' in invoice_num.lower() or 'rcp' in invoice_num.lower() or '-' in invoice_num)):
                return invoice_num
    
    return None


def extract_payment_method(text: str) -> Optional[str]:
    """Extract payment method information."""
    patterns = [
        r'(?:payment method|paid with|card)\s*:?\s*([^\\n]+)',
        r'(?:visa|mastercard|amex|american express|paypal|apple pay|google pay)\s*[•\*]*\d+',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0).strip()
    
    return None


def extract_vendor_from_headers(text: str) -> Optional[str]:
    """Extract vendor from email headers like 'From:', 'Billed by:'."""
    patterns = [
        r'(?:from|billed by|invoice from)\s*:?\s*([^\\n]+)',
        r'(?:company|business)\s*:?\s*([^\\n]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            vendor = match.group(1).strip()
            # Clean up common prefixes/suffixes
            vendor = re.sub(r'^(from|billed by|invoice from)\s*:?\s*', '', vendor, flags=re.IGNORECASE)
            if vendor and len(vendor) > 1:
                return vendor
    
    return None


def extract_vendor_from_context(text: str) -> Optional[str]:
    """Extract vendor from context before 'Invoice' or similar keywords."""
    lines = text.split('\n')
    
    for i, line in enumerate(lines):
        if re.search(r'\b(?:invoice|receipt|statement)\b', line, re.IGNORECASE):
            # Look at previous lines for vendor name
            for j in range(max(0, i-3), i):
                prev_line = lines[j].strip()
                if prev_line and not re.search(r'[:\-]', prev_line):
                    return prev_line
    
    return None


def extract_line_items(text: str) -> List[Dict[str, Any]]:
    """Extract structured line items from text."""
    line_items = []
    
    # Look for tabular patterns
    # Pattern: description quantity unit_price amount
    table_pattern = r'([^\\n]+?)\s+(\d+(?:\.\d+)?)\s+([\$C\$US\$€£¥]?\s*\d+(?:\.\d+)?)\s+([\$C\$US\$€£¥]?\s*\d+(?:\.\d+)?)'
    
    matches = re.finditer(table_pattern, text)
    for match in matches:
        try:
            description = match.group(1).strip()
            quantity = float(match.group(2))
            
            # Clean unit price and amount
            unit_price_str = match.group(3).replace('$', '').replace(',', '').strip()
            amount_str = match.group(4).replace('$', '').replace(',', '').strip()
            
            unit_price = float(unit_price_str)
            amount = float(amount_str)
            
            line_items.append({
                'description': description,
                'quantity': quantity,
                'unit_price': unit_price,
                'amount': amount
            })
        except ValueError:
            continue
    
    return line_items


def determine_document_type(text: str) -> str:
    """Determine if this is an invoice, receipt, or unknown."""
    text_lower = text.lower()
    
    # Receipt indicators
    receipt_keywords = ['receipt', 'trip', 'ride', 'payment confirmation', 'order confirmation']
    if any(keyword in text_lower for keyword in receipt_keywords):
        return 'receipt'
    
    # Invoice indicators
    invoice_keywords = ['invoice', 'amount due', 'statement', 'bill']
    if any(keyword in text_lower for keyword in invoice_keywords):
        return 'invoice'
    
    return 'unknown'
