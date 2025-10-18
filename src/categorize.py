"""Expense categorization logic."""

from typing import Tuple
from .parsers.heuristics import categorize_expense


def categorize_invoice(vendor: str, text: str) -> Tuple[str, float]:
    """
    Categorize an invoice based on vendor and text content.
    
    Args:
        vendor: Vendor name
        text: Full text content
        
    Returns:
        Tuple of (category, confidence_score)
    """
    return categorize_expense(vendor, text)


def get_category_description(category: str) -> str:
    """Get a description for a category."""
    descriptions = {
        'Meals & Entertainment': 'Food, dining, and entertainment expenses',
        'Software': 'Software subscriptions, tools, and digital services',
        'Travel': 'Hotels, flights, and travel-related expenses',
        'Transportation': 'Rideshare, taxi, and local transportation',
        'Supplies': 'Office supplies, equipment, and materials',
        'Other': 'Miscellaneous expenses'
    }
    return descriptions.get(category, 'Unknown category')
