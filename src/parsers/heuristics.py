"""Heuristic-based parsing for vendor detection and categorization."""

import re
from typing import Optional, Tuple, Dict, Any
from rapidfuzz import fuzz, process
import dateparser
from datetime import datetime, date


# Known vendor mappings
KNOWN_VENDORS = {
    'Uber': 'Transportation',
    'Lyft': 'Transportation',
    'DoorDash': 'Meals & Entertainment',
    'Amazon': 'Supplies',
    'Google': 'Software',
    'Apple': 'Software',
    'GitHub': 'Software',
    'DigitalOcean': 'Software',
    'OVH': 'Software',
    'Stripe': 'Software',
    'Shopify': 'Software',
    'OpenAI': 'Software',
    'Adobe': 'Software',
    'Figma': 'Software',
    'Notion': 'Software',
    'Microsoft': 'Software',
    'Slack': 'Software',
    'Zoom': 'Software',
    'Dropbox': 'Software',
    'Salesforce': 'Software',
    'HubSpot': 'Software',
    'Mailchimp': 'Software',
    'Canva': 'Software',
    'Airbnb': 'Travel',
    'Booking.com': 'Travel',
    'Expedia': 'Travel',
    'Uber Eats': 'Meals & Entertainment',
    'Grubhub': 'Meals & Entertainment',
    'Postmates': 'Meals & Entertainment',
    'Instacart': 'Meals & Entertainment',
    'Starbucks': 'Meals & Entertainment',
    'McDonald\'s': 'Meals & Entertainment',
    'Subway': 'Meals & Entertainment',
    'Pizza Hut': 'Meals & Entertainment',
    'Domino\'s': 'Meals & Entertainment',
}

# Category keywords for fuzzy matching
CATEGORY_KEYWORDS = {
    'Meals & Entertainment': ['food', 'restaurant', 'dining', 'meal', 'lunch', 'dinner', 'coffee', 'cafe', 'bar', 'drink'],
    'Software': ['software', 'app', 'subscription', 'saas', 'cloud', 'hosting', 'domain', 'api', 'tool'],
    'Travel': ['hotel', 'flight', 'airline', 'car rental', 'taxi', 'uber', 'lyft', 'transportation'],
    'Transportation': ['uber', 'lyft', 'taxi', 'ride', 'trip', 'transportation', 'gas', 'fuel'],
    'Supplies': ['office', 'supplies', 'equipment', 'hardware', 'materials', 'tools'],
    'Other': []
}


def detect_vendor(text: str) -> Tuple[Optional[str], float]:
    """Detect vendor using fuzzy matching against known vendors."""
    # First try exact matches
    text_lower = text.lower()
    for vendor in KNOWN_VENDORS.keys():
        if vendor.lower() in text_lower:
            return vendor, 1.0
    
    # Try fuzzy matching
    best_match = process.extractOne(text, KNOWN_VENDORS.keys(), scorer=fuzz.partial_ratio)
    if best_match and best_match[1] >= 80:  # 80% similarity threshold
        return best_match[0], best_match[1] / 100.0
    
    return None, 0.0


def categorize_expense(vendor: str, text: str) -> Tuple[str, float]:
    """Categorize expense based on vendor and text content."""
    # First try vendor-based categorization
    if vendor in KNOWN_VENDORS:
        return KNOWN_VENDORS[vendor], 1.0
    
    # Try fuzzy vendor matching
    detected_vendor, confidence = detect_vendor(vendor)
    if detected_vendor and confidence >= 0.8:
        return KNOWN_VENDORS[detected_vendor], confidence
    
    # Fall back to keyword-based categorization
    text_lower = text.lower()
    vendor_lower = vendor.lower()
    combined_text = f"{vendor_lower} {text_lower}"
    
    best_category = 'Other'
    best_score = 0.0
    
    for category, keywords in CATEGORY_KEYWORDS.items():
        if category == 'Other':
            continue
        
        score = 0.0
        for keyword in keywords:
            if keyword in combined_text:
                score += 1.0
        
        if score > best_score:
            best_score = score
            best_category = category
    
    # Normalize confidence score
    confidence = min(0.7, best_score / 3.0) if best_score > 0 else 0.4
    
    return best_category, confidence


def extract_date(text: str) -> Optional[str]:
    """Extract date using dateparser with fallback heuristics."""
    try:
        # Use dateparser to find dates
        dates = dateparser.search.search_dates(text, languages=['en'])
        
        if not dates:
            return None
        
        # Filter for reasonable dates (not too far in past/future)
        current_year = datetime.now().year
        valid_dates = []
        
        for date_str, parsed_date in dates:
            if parsed_date and isinstance(parsed_date, datetime):
                year = parsed_date.year
                # Accept dates from 2020 to current year + 1
                if 2020 <= year <= current_year + 1:
                    valid_dates.append((date_str, parsed_date))
        
        if not valid_dates:
            return None
        
        # Prefer the most recent date
        valid_dates.sort(key=lambda x: x[1], reverse=True)
        best_date = valid_dates[0][1]
        
        return best_date.strftime('%Y-%m-%d')
        
    except Exception:
        return None


def extract_vendor_heuristic(text: str) -> Optional[str]:
    """Extract vendor using heuristic rules."""
    lines = text.split('\n')
    
    # Look for vendor in first few lines
    for i, line in enumerate(lines[:5]):
        line = line.strip()
        if not line:
            continue
        
        # Skip common email headers
        if re.match(r'^(from|to|subject|date):', line, re.IGNORECASE):
            continue
        
        # Skip lines with only symbols or numbers
        if re.match(r'^[^\w\s]+$', line):
            continue
        
        # Skip lines that look like trip descriptions
        if re.search(r'\b(trip|ride|receipt|friday|monday|tuesday|wednesday|thursday|saturday|sunday)\b', line, re.IGNORECASE):
            continue
        
        # Look for company-like names (capitalized words, but not too long)
        if re.match(r'^[A-Z][a-zA-Z\s&]+$', line) and 2 < len(line) < 50:
            return line
    
    return None


def clean_vendor_name(vendor: str) -> str:
    """Clean and normalize vendor name."""
    if not vendor:
        return vendor
    
    # Remove common prefixes/suffixes
    vendor = re.sub(r'^(from|billed by|invoice from|company|business)\s*:?\s*', '', vendor, flags=re.IGNORECASE)
    vendor = re.sub(r'\s+(inc|ltd|llc|corp|corporation|company)\.?$', '', vendor, flags=re.IGNORECASE)
    
    # Clean up whitespace
    vendor = ' '.join(vendor.split())
    
    return vendor.strip()


def extract_raw_excerpt(text: str, max_length: int = 800) -> str:
    """Extract first portion of text for raw excerpt."""
    if len(text) <= max_length:
        return text
    
    # Try to break at a reasonable point (end of line)
    excerpt = text[:max_length]
    last_newline = excerpt.rfind('\n')
    
    if last_newline > max_length * 0.8:  # If we can break at 80% or more
        return text[:last_newline].strip()
    
    return excerpt.strip()
