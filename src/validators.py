"""Pydantic models and validators for invoice data extraction."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
import re


class LineItem(BaseModel):
    """Individual line item in an invoice."""
    description: str
    quantity: float = 1.0
    unit_price: float = 0.0
    amount: float = 0.0


class InvoiceData(BaseModel):
    """Main invoice data model."""
    source: str = Field(..., description="Path to source file or 'stdin'")
    document_type: str = Field(..., description="'invoice', 'receipt', or 'unknown'")
    vendor: str = Field(..., description="Vendor name")
    invoice_number: Optional[str] = Field(None, description="Invoice or receipt number")
    date: str = Field(..., description="Date in YYYY-MM-DD format")
    currency: str = Field(..., description="Currency code like CAD, USD, or 'unknown'")
    subtotal: float = Field(0.0, description="Subtotal amount")
    tax: float = Field(0.0, description="Tax amount")
    total: float = Field(..., description="Total amount")
    payment_method: Optional[str] = Field(None, description="Payment method used")
    line_items: List[LineItem] = Field(default_factory=list, description="Line items")
    category_guess: str = Field(..., description="Expense category")
    category_confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    raw_excerpt: str = Field(..., description="First 800 chars of input")

    @validator('document_type')
    def validate_document_type(cls, v):
        """Validate document type is one of the allowed values."""
        allowed = {'invoice', 'receipt', 'unknown'}
        if v not in allowed:
            raise ValueError(f'Document type must be one of {allowed}')
        return v

    @validator('date')
    def validate_date_format(cls, v):
        """Validate date is in YYYY-MM-DD format and is a valid date."""
        try:
            datetime.strptime(v, '%Y-%m-%d')
        except ValueError:
            raise ValueError('Date must be in YYYY-MM-DD format and be a valid date')
        return v

    @validator('currency')
    def validate_currency(cls, v):
        """Validate currency is a known code or 'unknown'."""
        if v == 'unknown':
            return v
        # Basic validation - should be 2-3 uppercase letters
        if not re.match(r'^[A-Z]{2,3}$', v):
            raise ValueError('Currency must be a valid currency code or "unknown"')
        return v

    @validator('total')
    def validate_total(cls, v):
        """Validate total is positive."""
        if v <= 0:
            raise ValueError('Total must be greater than 0')
        return v

    @validator('subtotal', 'tax')
    def validate_amounts(cls, v):
        """Validate amounts are non-negative."""
        if v < 0:
            raise ValueError('Amounts cannot be negative')
        return v

    def validate_totals_consistency(self) -> bool:
        """Validate that subtotal + tax ≈ total within tolerance."""
        if self.subtotal == 0 and self.tax == 0:
            return True
        
        expected_total = self.subtotal + self.tax
        tolerance = max(0.02 * self.total, 0.05)  # 2% or $0.05, whichever is larger
        
        return abs(expected_total - self.total) <= tolerance

    class Config:
        """Pydantic configuration."""
        json_encoders = {
            datetime: lambda v: v.strftime('%Y-%m-%d')
        }


def validate_invoice_data(data: Dict[str, Any]) -> InvoiceData:
    """Validate and create InvoiceData from dictionary."""
    try:
        invoice = InvoiceData(**data)
        
        # Additional validation for totals consistency
        if not invoice.validate_totals_consistency():
            raise ValueError(
                f"Totals inconsistency: subtotal ({invoice.subtotal}) + tax ({invoice.tax}) "
                f"does not equal total ({invoice.total}) within tolerance"
            )
        
        return invoice
    except Exception as e:
        raise ValueError(f"Validation error: {str(e)}")


def create_default_line_item(vendor: str, total: float) -> LineItem:
    """Create a default line item when no structured items are found."""
    return LineItem(
        description=vendor,
        quantity=1.0,
        unit_price=total,
        amount=total
    )
