#!/usr/bin/env python3
"""
Field Validator module for Ethiopian ID Card Generator
Validates that all required fields are present and non-empty
"""

from .config import (
    ALL_REQUIRED_FIELDS,
    FRONT_REQUIRED_FIELDS,
    BACK_REQUIRED_FIELDS,
    FIELD_DISPLAY_NAMES,
    DEFAULT_VALUES
)


class FieldValidator:
    """Validates extracted data fields"""
    
    def __init__(self, strict_mode=True):
        """
        Initialize validator
        
        Args:
            strict_mode: If True, raise error on missing fields. If False, use defaults.
        """
        self.strict_mode = strict_mode
        self.missing_fields = []
        self.warnings = []
    
    def validate(self, data, card_type='both'):
        """
        Validate that all required fields are present and non-empty
        
        Args:
            data: Dictionary of extracted data
            card_type: 'front', 'back', or 'both'
        
        Returns:
            tuple: (is_valid, missing_fields, warnings)
        """
        self.missing_fields = []
        self.warnings = []
        
        # Determine which fields to check
        if card_type == 'front':
            required_fields = FRONT_REQUIRED_FIELDS
        elif card_type == 'back':
            required_fields = BACK_REQUIRED_FIELDS
        else:
            required_fields = ALL_REQUIRED_FIELDS
        
        # Check each required field
        for field in required_fields:
            value = data.get(field, '').strip()
            
            if not value:
                self.missing_fields.append(field)
                
                # Try to use default value if available and not in strict mode
                if not self.strict_mode and field in DEFAULT_VALUES:
                    data[field] = DEFAULT_VALUES[field]
                    self.warnings.append(f"Using default value for {FIELD_DISPLAY_NAMES.get(field, field)}")
        
        is_valid = len(self.missing_fields) == 0
        
        return is_valid, self.missing_fields, self.warnings
    
    def get_validation_report(self):
        """
        Get a detailed validation report
        
        Returns:
            str: Formatted validation report
        """
        if not self.missing_fields and not self.warnings:
            return "✓ All required fields validated successfully"
        
        report = []
        
        if self.missing_fields:
            report.append("❌ Missing Required Fields:")
            for field in self.missing_fields:
                display_name = FIELD_DISPLAY_NAMES.get(field, field)
                report.append(f"  - {display_name} ({field})")
        
        if self.warnings:
            report.append("\n⚠ Warnings:")
            for warning in self.warnings:
                report.append(f"  - {warning}")
        
        return "\n".join(report)
    
    def get_missing_fields_display(self):
        """
        Get comma-separated list of missing field display names
        
        Returns:
            str: Display names of missing fields
        """
        return ", ".join([FIELD_DISPLAY_NAMES.get(f, f) for f in self.missing_fields])


class ValidationError(Exception):
    """Custom exception for validation errors"""
    
    def __init__(self, message, missing_fields=None):
        super().__init__(message)
        self.missing_fields = missing_fields or []
