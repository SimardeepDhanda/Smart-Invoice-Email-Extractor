"""Tests for the Wave Invoice Extractor."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
import tempfile
import json
from pathlib import Path

from src.extractor import InvoiceExtractor
from src.validators import InvoiceData, validate_invoice_data
from src.io_utils import read_input_file, write_json, append_csv_row


class TestInvoiceExtractor:
    """Test the main InvoiceExtractor class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.extractor = InvoiceExtractor(use_llm=False)
        self.sample_dir = Path(__file__).parent.parent / "src" / "sample_data"
    
    def test_extract_uber_receipt(self):
        """Test parsing Uber receipt sample."""
        sample_file = self.sample_dir / "email_uber.txt"
        invoice_data = self.extractor.extract_from_file(str(sample_file))
        
        # Validate basic fields
        assert invoice_data.vendor.lower() == "uber"
        assert invoice_data.document_type == "receipt"
        assert invoice_data.total > 0
        assert invoice_data.category_guess == "Transportation"
        assert invoice_data.currency == "CAD"
        assert invoice_data.source == str(sample_file)
    
    def test_extract_simple_invoice(self):
        """Test parsing simple invoice sample."""
        sample_file = self.sample_dir / "email_invoice_simple.txt"
        invoice_data = self.extractor.extract_from_file(str(sample_file))
        
        # Validate basic fields
        assert invoice_data.document_type == "invoice"
        assert invoice_data.total == 90.40
        assert invoice_data.subtotal == 80.00
        assert invoice_data.tax == 10.40
        assert invoice_data.currency in ["USD", "unknown"]
        assert invoice_data.vendor == "Acme Supplies"
        assert invoice_data.invoice_number == "INV-1042"
    
    def test_extract_messy_amount_due(self):
        """Test parsing messy amount due sample."""
        sample_file = self.sample_dir / "email_messy_amount_due.txt"
        invoice_data = self.extractor.extract_from_file(str(sample_file))
        
        # Validate basic fields
        assert invoice_data.total == 24.00
        assert invoice_data.currency == "USD"
        assert "CloudTool" in invoice_data.vendor
        assert invoice_data.document_type in ["invoice", "unknown"]
    
    def test_extract_from_stdin(self):
        """Test extracting from stdin input."""
        sample_text = """
        Receipt from Starbucks
        Date: 2025-01-15
        Total: $5.50
        Payment: Credit Card
        """
        
        # Mock stdin input
        import sys
        from io import StringIO
        
        original_stdin = sys.stdin
        sys.stdin = StringIO(sample_text)
        
        try:
            invoice_data = self.extractor.extract_from_stdin()
            assert invoice_data.source == "stdin"
            assert invoice_data.total == 5.50
            assert invoice_data.currency == "USD"
        finally:
            sys.stdin = original_stdin
    
    def test_validation_error_invalid_date(self):
        """Test validation error with invalid date."""
        invalid_data = {
            'source': 'test',
            'document_type': 'invoice',
            'vendor': 'Test Vendor',
            'date': 'invalid-date',
            'currency': 'USD',
            'total': 100.0,
            'category_guess': 'Other',
            'category_confidence': 0.5,
            'raw_excerpt': 'test'
        }
        
        with pytest.raises(ValueError, match="Date must be in YYYY-MM-DD format"):
            validate_invoice_data(invalid_data)
    
    def test_validation_error_negative_total(self):
        """Test validation error with negative total."""
        invalid_data = {
            'source': 'test',
            'document_type': 'invoice',
            'vendor': 'Test Vendor',
            'date': '2025-01-01',
            'currency': 'USD',
            'total': -10.0,
            'category_guess': 'Other',
            'category_confidence': 0.5,
            'raw_excerpt': 'test'
        }
        
        with pytest.raises(ValueError, match="Total must be greater than 0"):
            validate_invoice_data(invalid_data)
    
    def test_validation_error_invalid_document_type(self):
        """Test validation error with invalid document type."""
        invalid_data = {
            'source': 'test',
            'document_type': 'invalid_type',
            'vendor': 'Test Vendor',
            'date': '2025-01-01',
            'currency': 'USD',
            'total': 100.0,
            'category_guess': 'Other',
            'category_confidence': 0.5,
            'raw_excerpt': 'test'
        }
        
        with pytest.raises(ValueError, match="Document type must be one of"):
            validate_invoice_data(invalid_data)
    
    def test_totals_consistency_validation(self):
        """Test totals consistency validation."""
        # Valid case
        valid_data = {
            'source': 'test',
            'document_type': 'invoice',
            'vendor': 'Test Vendor',
            'date': '2025-01-01',
            'currency': 'USD',
            'subtotal': 80.0,
            'tax': 10.0,
            'total': 90.0,
            'category_guess': 'Other',
            'category_confidence': 0.5,
            'raw_excerpt': 'test'
        }
        
        invoice = validate_invoice_data(valid_data)
        assert invoice.validate_totals_consistency() is True
        
        # Invalid case (totals don't match)
        invalid_data = valid_data.copy()
        invalid_data['total'] = 100.0  # Should be 90.0
        
        invoice = validate_invoice_data(invalid_data)
        # This should not raise an error during validation, but consistency check should fail
        assert invoice.validate_totals_consistency() is False


class TestIOUtils:
    """Test IO utility functions."""
    
    def test_read_input_file(self):
        """Test reading input file."""
        sample_dir = Path(__file__).parent.parent / "src" / "sample_data"
        sample_file = sample_dir / "email_uber.txt"
        
        content = read_input_file(str(sample_file))
        assert "Uber" in content
        assert "Total: C$18.45" in content
    
    def test_read_input_file_not_found(self):
        """Test reading non-existent file."""
        with pytest.raises(FileNotFoundError):
            read_input_file("non_existent_file.txt")
    
    def test_write_json(self):
        """Test writing JSON to file."""
        test_data = {"test": "data", "number": 123}
        
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
            temp_path = f.name
        
        try:
            write_json(test_data, temp_path)
            
            with open(temp_path, 'r') as f:
                loaded_data = json.load(f)
            
            assert loaded_data == test_data
        finally:
            os.unlink(temp_path)
    
    def test_append_csv_row(self):
        """Test appending CSV row."""
        test_data = {
            'date': '2025-01-01',
            'vendor': 'Test Vendor',
            'document_type': 'invoice',
            'category_guess': 'Other',
            'category_confidence': 0.5,
            'currency': 'USD',
            'total': 100.0,
            'tax': 10.0,
            'invoice_number': 'INV-001',
            'source': 'test.txt'
        }
        
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.csv') as f:
            temp_path = f.name
        
        try:
            # First write (should create headers)
            append_csv_row(test_data, temp_path)
            
            # Second write (should append row)
            append_csv_row(test_data, temp_path)
            
            with open(temp_path, 'r') as f:
                lines = f.readlines()
            
            # Should have header + 2 data rows
            assert len(lines) == 3
            assert 'date,vendor,document_type' in lines[0]
            assert '2025-01-01,Test Vendor,invoice' in lines[1]
            assert '2025-01-01,Test Vendor,invoice' in lines[2]
        finally:
            os.unlink(temp_path)


class TestParsingModules:
    """Test individual parsing modules."""
    
    def test_extract_currency(self):
        """Test currency extraction."""
        from src.parsers.regex_rules import extract_currency
        
        assert extract_currency("Total: $100.00") == "USD"
        assert extract_currency("Amount: C$50.00") == "CAD"
        assert extract_currency("Price: €25.00") == "EUR"
        assert extract_currency("Cost: 100 USD") == "USD"
        assert extract_currency("No currency mentioned") == "unknown"
    
    def test_extract_amounts(self):
        """Test amount extraction."""
        from src.parsers.regex_rules import extract_amounts
        
        text = "Subtotal: $80.00\nTax: $10.40\nTotal: $90.40"
        amounts = extract_amounts(text)
        
        assert amounts['subtotal'] == 80.00
        assert amounts['tax'] == 10.40
        assert amounts['total'] == 90.40
    
    def test_extract_invoice_number(self):
        """Test invoice number extraction."""
        from src.parsers.regex_rules import extract_invoice_number
        
        assert extract_invoice_number("Invoice #: INV-123") == "INV-123"
        assert extract_invoice_number("Receipt No: RCP-456") == "RCP-456"
        assert extract_invoice_number("No invoice number") is None
    
    def test_determine_document_type(self):
        """Test document type determination."""
        from src.parsers.regex_rules import determine_document_type
        
        assert determine_document_type("Your trip receipt") == "receipt"
        assert determine_document_type("Invoice for services") == "invoice"
        assert determine_document_type("Random text") == "unknown"
    
    def test_categorize_expense(self):
        """Test expense categorization."""
        from src.parsers.heuristics import categorize_expense
        
        category, confidence = categorize_expense("Uber", "Trip receipt")
        assert category == "Transportation"
        assert confidence == 1.0
        
        category, confidence = categorize_expense("Unknown Vendor", "Software subscription")
        assert category == "Software"
        assert confidence > 0.0


if __name__ == '__main__':
    # Simple test runner without pytest
    test_classes = [TestInvoiceExtractor, TestIOUtils, TestParsingModules]
    
    for test_class in test_classes:
        print(f"\nRunning {test_class.__name__}...")
        test_instance = test_class()
        
        # Get all test methods
        test_methods = [method for method in dir(test_instance) if method.startswith('test_')]
        
        for test_method in test_methods:
            try:
                print(f"  Running {test_method}...")
                # Call setup_method if it exists
                if hasattr(test_instance, 'setup_method'):
                    test_instance.setup_method()
                getattr(test_instance, test_method)()
                print(f"  ✓ {test_method} passed")
            except Exception as e:
                print(f"  ✗ {test_method} failed: {e}")
    
    print("\nAll tests completed!")
