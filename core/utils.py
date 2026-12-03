from decimal import Decimal, InvalidOperation


def sanitize_csv_cell(value):
    """Prefix leading formula characters to prevent spreadsheet formula injection."""
    if value is None:
        return ''
    text = str(value)
    if text and text[0] in ('=', '+', '-', '@', '\t', '\r'):
        return f"'{text}"
    return text


def parse_strict_int(raw_value):
    """
    Parse an integer string or integral Excel float string (e.g. '3' or '3.0').
    Raises ValueError for non-integral decimals like '3.7' or invalid strings.
    """
    text = str(raw_value).strip()
    if not text:
        raise ValueError("Empty integer value.")
    try:
        dec = Decimal(text)
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid integer '{raw_value}'.") from exc
    if dec != dec.to_integral_value():
        raise ValueError(f"Value '{raw_value}' must be a whole number.")
    return int(dec)


def map_spreadsheet_headers(raw_headers, normalizer_fn, required_keys):
    """Map column indexes from raw spreadsheet headers using normalizer_fn."""
    header_map = {}
    for col_idx, col_name in enumerate(raw_headers):
        norm = normalizer_fn(col_name)
        if norm in required_keys and norm not in header_map:
            header_map[norm] = col_idx
    missing = [key for key in required_keys if key not in header_map]
    return header_map, missing


def extract_row_values(row, header_map, keys):
    """Extract stripped string values from a spreadsheet row by normalized key."""
    values = {}
    for key in keys:
        idx = header_map.get(key)
        if idx is not None and idx < len(row) and row[idx] is not None:
            values[key] = str(row[idx]).strip()
        else:
            values[key] = ''
    return values


def build_preview_summary(preview_rows):
    """Compute summary statistics and confirm eligibility for a validated preview list."""
    total_count = len(preview_rows)
    valid_count = sum(1 for row in preview_rows if row.get('is_valid'))
    error_count = total_count - valid_count
    has_errors = error_count > 0
    can_confirm = (not has_errors) and total_count > 0
    summary = {
        'total_count': total_count,
        'valid_count': valid_count,
        'error_count': error_count,
        'has_errors': has_errors,
    }
    return summary, can_confirm
