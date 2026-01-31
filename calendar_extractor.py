"""
Calendar Date Extractor - Fully Automated
Extracts blue-marked dates from a calendar image with multiple months.
Uses contour detection to find day numbers and checks background color.

Usage:
    python calendar_extractor.py <image_path> [--num-months N] [--debug]

Examples:
    python calendar_extractor.py calendar.png
    python calendar_extractor.py calendar.png --debug
"""

import cv2
import numpy as np
from datetime import datetime, date
import calendar
import argparse
import os
import re

# Try to import pytesseract for month detection
TESSERACT_AVAILABLE = False
try:
    import pytesseract
    # Check if tesseract executable exists
    try:
        # Try common Windows paths
        for path in [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ]:
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                break
        pytesseract.get_tesseract_version()
        TESSERACT_AVAILABLE = True
    except Exception:
        pass
except ImportError:
    pass


def detect_month_from_header(header_image, debug=False):
    """
    Detect month name and year from calendar header using OCR or pattern matching.
    Returns (month_number, year) or (None, None) if detection fails.
    """
    months = {
        'january': 1, 'february': 2, 'march': 3, 'april': 4,
        'may': 5, 'june': 6, 'july': 7, 'august': 8,
        'september': 9, 'october': 10, 'november': 11, 'december': 12,
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12
    }

    if TESSERACT_AVAILABLE:
        try:
            # Only use top portion of header (month name row, not day names row)
            h = header_image.shape[0]
            title_region = header_image[0:max(30, h//2), :]

            # Try multiple preprocessing approaches
            for attempt in range(3):
                if attempt == 0:
                    # Attempt 1: Use original grayscale
                    gray = cv2.cvtColor(title_region, cv2.COLOR_BGR2GRAY)
                    processed = gray
                elif attempt == 1:
                    # Attempt 2: Increase contrast
                    gray = cv2.cvtColor(title_region, cv2.COLOR_BGR2GRAY)
                    processed = cv2.convertScaleAbs(gray, alpha=2.0, beta=0)
                else:
                    # Attempt 3: Invert (in case text is light on dark)
                    gray = cv2.cvtColor(title_region, cv2.COLOR_BGR2GRAY)
                    processed = cv2.bitwise_not(gray)

                # Try different PSM modes
                for psm in [7, 6, 13]:
                    text = pytesseract.image_to_string(processed, config=f'--psm {psm}')
                    text = text.lower().strip()

                    if debug and text:
                        print(f"    OCR (attempt={attempt}, psm={psm}): '{text}'")

                    for month_name, month_num in months.items():
                        if month_name in text:
                            # Find year
                            year_match = re.search(r'20\\d{2}', text)
                            if year_match:
                                return month_num, int(year_match.group())
                            # Try to find year anywhere in header
                            full_text = pytesseract.image_to_string(title_region, config=f'--psm {psm}')
                            year_match = re.search(r'20\d{2}', full_text)
                            if year_match:
                                return month_num, int(year_match.group())

        except Exception as e:
            if debug:
                print(f"    OCR failed: {e}")

    return None, None


def get_background_color_around_text(cell_image, debug=False):
    """
    Analyze cell to determine if the background is blue.
    The text (day number) is dark, so we look at non-dark pixels.
    """
    # Convert to HSV
    hsv = cv2.cvtColor(cell_image, cv2.COLOR_BGR2HSV)

    # Create mask for blue pixels
    # Blue hue range in OpenCV (0-180): approximately 90-130
    # Require higher saturation (80+) to exclude bluish-gray grid lines
    lower_blue = np.array([85, 80, 80])
    upper_blue = np.array([135, 255, 255])
    blue_mask = cv2.inRange(hsv, lower_blue, upper_blue)

    # Create mask for white/light gray pixels (not colored)
    # Low saturation = white/gray
    lower_white = np.array([0, 0, 180])
    upper_white = np.array([180, 50, 255])
    white_mask = cv2.inRange(hsv, lower_white, upper_white)

    # Create mask for grid lines (dark pixels)
    gray = cv2.cvtColor(cell_image, cv2.COLOR_BGR2GRAY)
    _, dark_mask = cv2.threshold(gray, 100, 255, cv2.THRESH_BINARY_INV)

    # Exclude dark pixels (text and grid lines) from analysis
    total_pixels = cell_image.shape[0] * cell_image.shape[1]
    dark_pixels = np.sum(dark_mask > 0)
    non_dark_pixels = total_pixels - dark_pixels

    if non_dark_pixels == 0:
        return False, 0.0

    blue_pixels = np.sum(blue_mask > 0)
    white_pixels = np.sum(white_mask > 0)

    # Calculate blue ratio among non-dark pixels
    blue_ratio = blue_pixels / non_dark_pixels if non_dark_pixels > 0 else 0

    if debug:
        print(f"      blue_pixels={blue_pixels}, non_dark={non_dark_pixels}, ratio={blue_ratio:.2f}")

    # Use higher threshold (0.35) to avoid false positives from grid lines
    return blue_ratio > 0.35, blue_ratio


def detect_calendar_grid(image, num_calendars=4, debug=False):
    """
    Detect the calendar grid structure.
    Returns list of calendar info dicts with region, grid_top, cell dimensions.
    Uses consistent grid dimensions across all calendars for reliability.
    """
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Divide image into calendar regions
    cal_width = width // num_calendars

    # First pass: detect grid structure from the FIRST calendar only
    # Then apply same structure to all calendars for consistency
    first_cal_image = image[:, 0:cal_width]
    first_cal_gray = gray[:, 0:cal_width]
    cal_h, cal_w = first_cal_image.shape[:2]

    # Detect horizontal grid lines from first calendar
    edges = cv2.Canny(first_cal_gray, 50, 150)
    horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (cal_w // 3, 1))
    detect_horizontal = cv2.morphologyEx(edges, cv2.MORPH_OPEN, horizontal_kernel)

    horizontal_lines = []
    for y in range(cal_h):
        if np.sum(detect_horizontal[y, :]) > cal_w * 0.2:
            horizontal_lines.append(y)

    # Merge nearby lines
    merged_lines = []
    prev_y = -10
    for y in horizontal_lines:
        if y - prev_y > 5:
            merged_lines.append(y)
        prev_y = y

    if debug:
        print(f"  Grid lines detected from first calendar: {merged_lines[:6]}")

    # Determine consistent grid_top and cell_height
    if len(merged_lines) >= 2:
        grid_top = None
        for line in merged_lines:
            if line > cal_h * 0.15:
                grid_top = line
                break
        if grid_top is None:
            grid_top = int(cal_h * 0.24)

        # Calculate cell height - look for consistent spacing between lines
        grid_lines_in_content = [l for l in merged_lines if l >= grid_top]
        if len(grid_lines_in_content) >= 2:
            # Use second line spacing (first might be day names row)
            cell_height = grid_lines_in_content[1] - grid_lines_in_content[0]
        else:
            cell_height = (cal_h - grid_top) // 6
    else:
        grid_top = int(cal_h * 0.24)
        cell_height = (cal_h - grid_top) // 6

    cell_width = cal_w // 7

    if debug:
        print(f"  Using consistent: grid_top={grid_top}, cell_height={cell_height}, cell_width={cell_width}")

    # Now create calendar entries with consistent dimensions
    calendars = []
    for i in range(num_calendars):
        x1 = int(i * cal_width)
        x2 = int((i + 1) * cal_width)

        cal_image = image[:, x1:x2]

        # Try to detect month from header
        header_image = cal_image[0:grid_top, :]
        month, year = detect_month_from_header(header_image, debug)

        calendars.append({
            'region': (x1, x2),
            'grid_top': grid_top,
            'cell_width': cell_width,
            'cell_height': cell_height,
            'month': month,
            'year': year
        })

    return calendars


def infer_months(calendars, debug=False):
    """
    Infer months for calendars where OCR failed.
    Uses the first successfully detected month and assumes sequential months.
    """
    # Find first calendar with detected month
    first_detected_idx = None
    first_month = None
    first_year = None

    for i, cal in enumerate(calendars):
        if cal['month'] is not None and cal['year'] is not None:
            first_detected_idx = i
            first_month = cal['month']
            first_year = cal['year']
            break

    if first_detected_idx is None:
        # No month detected - prompt user or use current date
        print("Warning: Could not detect month from image. Please specify --start-month")
        return False

    if debug:
        print(f"  First detected: {calendar.month_name[first_month]} {first_year} at calendar {first_detected_idx + 1}")

    # Fill in all months based on first detected
    for i in range(len(calendars)):
        offset = i - first_detected_idx
        month = first_month + offset
        year = first_year

        while month > 12:
            month -= 12
            year += 1
        while month < 1:
            month += 12
            year -= 1

        calendars[i]['month'] = month
        calendars[i]['year'] = year

    return True


def extract_dates_from_calendar_auto(image, cal_info, debug=False):
    """
    Extract blue-marked dates from a single calendar using grid-based detection.
    """
    x1, x2 = cal_info['region']
    grid_top = cal_info['grid_top']
    cell_width = cal_info['cell_width']
    cell_height = cal_info['cell_height']
    month = cal_info['month']
    year = cal_info['year']

    cal_image = image[:, x1:x2]
    height, width = cal_image.shape[:2]

    if debug:
        print(f"\nProcessing: {calendar.month_name[month]} {year}")
        print(f"  Region: x={x1}-{x2}, grid_top={grid_top}, cell={cell_width}x{cell_height}")

    # Get first day of month and number of days
    first_weekday = calendar.monthrange(year, month)[0]  # Monday = 0
    # Convert to Sunday = 0 format (calendar shows Sun first)
    first_weekday = (first_weekday + 1) % 7
    num_days = calendar.monthrange(year, month)[1]

    if debug:
        print(f"  First day: column {first_weekday}, {num_days} days")

    blue_dates = []

    for day in range(1, num_days + 1):
        # Calculate cell position
        day_offset = first_weekday + day - 1
        row = day_offset // 7
        col = day_offset % 7

        # Cell coordinates
        cell_x = col * cell_width
        cell_y = grid_top + row * cell_height

        # Add small margin to avoid grid lines
        margin = 3
        x_start = max(0, cell_x + margin)
        x_end = min(width, cell_x + cell_width - margin)
        y_start = max(0, cell_y + margin)
        y_end = min(height, cell_y + cell_height - margin)

        if x_end <= x_start or y_end <= y_start:
            continue

        cell_region = cal_image[y_start:y_end, x_start:x_end]

        is_blue, ratio = get_background_color_around_text(cell_region, debug=False)

        if debug and ratio > 0.05:
            print(f"    Day {day:2d} (row={row}, col={col}): ratio={ratio:.2f} -> {'BLUE' if is_blue else 'white'}")

        if is_blue:
            blue_dates.append(date(year, month, day))

    if debug:
        print(f"  Found {len(blue_dates)} blue dates")

    return blue_dates


def extract_blue_dates(image_path, num_months=4, start_month=None, start_year=None, debug=False):
    """
    Main function to extract all blue-marked dates from a calendar image.
    Fully automated - detects months using OCR when available.
    """
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")

    image = cv2.imread(image_path)
    if image is None:
        raise ValueError(f"Could not load image: {image_path}")

    if debug:
        print(f"Image loaded: {image.shape[1]}x{image.shape[0]} pixels")
        print(f"Tesseract available: {TESSERACT_AVAILABLE}")

    # Detect calendar grid structure
    calendars = detect_calendar_grid(image, num_months, debug)

    # If start month provided, use it; otherwise try to infer
    if start_month is not None and start_year is not None:
        # Override detected months
        for i, cal in enumerate(calendars):
            month = start_month + i
            year = start_year
            while month > 12:
                month -= 12
                year += 1
            cal['month'] = month
            cal['year'] = year
    else:
        # Try to infer months from OCR
        if not infer_months(calendars, debug):
            raise ValueError("Could not detect months. Please specify --start-month")

    if debug:
        print("\nCalendar structure:")
        for i, cal in enumerate(calendars):
            print(f"  {i+1}: {calendar.month_name[cal['month']]} {cal['year']}")

    # Extract dates from each calendar
    all_dates = []

    for cal_info in calendars:
        dates = extract_dates_from_calendar_auto(image, cal_info, debug)
        all_dates.extend(dates)

    all_dates.sort()
    return all_dates


def main():
    parser = argparse.ArgumentParser(
        description='Extract blue-marked dates from a calendar image (fully automated)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python calendar_extractor.py calendar.png
  python calendar_extractor.py calendar.png --debug
  python calendar_extractor.py calendar.png --start-month 2025-10
        """
    )
    parser.add_argument('image_path', help='Path to the calendar image')
    parser.add_argument(
        '--start-month', '-s',
        help='Starting month in YYYY-MM format (optional, auto-detected if possible)'
    )
    parser.add_argument(
        '--num-months', '-n', type=int, default=4,
        help='Number of months in the image (default: 4)'
    )
    parser.add_argument('--debug', '-d', action='store_true', help='Enable debug output')
    parser.add_argument(
        '--format', '-f', choices=['list', 'json', 'simple'], default='list',
        help='Output format (default: list)'
    )

    args = parser.parse_args()

    # Parse start month if provided
    start_month = None
    start_year = None
    if args.start_month:
        try:
            start_date = datetime.strptime(args.start_month, '%Y-%m')
            start_month = start_date.month
            start_year = start_date.year
        except ValueError:
            print(f"Error: Invalid date format '{args.start_month}'. Use YYYY-MM format.")
            return 1

    try:
        dates = extract_blue_dates(
            args.image_path,
            args.num_months,
            start_month,
            start_year,
            debug=args.debug
        )

        print(f"\n{'='*60}")
        print(f"Found {len(dates)} blue-marked dates")
        print('='*60)

        if args.format == 'json':
            import json
            print(json.dumps([d.isoformat() for d in dates], indent=2))
        elif args.format == 'simple':
            for d in dates:
                print(d.isoformat())
        else:
            # Group by month
            current_month = None
            for d in dates:
                if d.month != current_month:
                    current_month = d.month
                    print(f"\n{calendar.month_name[d.month]} {d.year}:")
                print(f"  {d.day:2d} - {d.strftime('%A')}")

        # JSON array for copying
        print(f"\n{'='*60}")
        print("JSON format for copying:")
        print('='*60)
        print('[')
        for i, d in enumerate(dates):
            comma = ',' if i < len(dates) - 1 else ''
            print(f'  "{d.isoformat()}"{comma}')
        print(']')

    except FileNotFoundError as e:
        print(f"Error: {e}")
        return 1
    except Exception as e:
        print(f"Error: {e}")
        if args.debug:
            import traceback
            traceback.print_exc()
        return 1

    return 0


if __name__ == '__main__':
    exit(main())
