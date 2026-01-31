"""
Flask API for WFH planning application
Multi-user session support enabled.
"""
from flask import Flask, jsonify, request, session, send_from_directory
from flask_cors import CORS
from datetime import datetime, date, timedelta
from models import AttendanceDay, Holiday, WFHPolicy, AttendancePlan
from planner import WFHPlanner
from config import Config
import os
import tempfile
import sys
import uuid
import threading

# Add parent directory to path to import calendar_extractor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calendar_extractor import extract_blue_dates, TESSERACT_AVAILABLE

# Get the frontend directory path
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frontend')

app = Flask(__name__)

# Session configuration for multi-user support
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'wfh-planner-dev-key-' + str(uuid.uuid4()))
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_PERMANENT'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)

# Enable CORS with credentials support for sessions
CORS(app, supports_credentials=True, origins=['http://localhost:*', 'http://127.0.0.1:*'])

# Get backend directory for config files
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))

# Load configuration from file and environment variables
Config.load_from_file(os.path.join(BACKEND_DIR, 'config.json'))
Config.validate_policy()
Config.load_default_holidays(os.path.join(BACKEND_DIR, 'holidays.json'))

# Initialize planner with configurable policy
policy = WFHPolicy(
    min_days_per_week=Config.MIN_DAYS_PER_WEEK,
    rolling_window_weeks=Config.ROLLING_WINDOW_WEEKS,
    best_weeks_to_count=Config.BEST_WEEKS_TO_COUNT
)
planner = WFHPlanner(policy)

# Thread-safe session-based storage for multi-user support
_user_plans = {}  # session_id -> AttendancePlan
_plans_lock = threading.Lock()

def _get_session_id():
    """Get or create a unique session ID for the current user."""
    if 'user_id' not in session:
        session['user_id'] = str(uuid.uuid4())
    return session['user_id']

def _get_user_plan():
    """Get the current user's plan from session-based storage."""
    session_id = _get_session_id()
    with _plans_lock:
        return _user_plans.get(session_id)

def _set_user_plan(plan):
    """Store the current user's plan in session-based storage."""
    session_id = _get_session_id()
    with _plans_lock:
        _user_plans[session_id] = plan

@app.route('/')
def serve_frontend():
    """Serve the frontend HTML file"""
    return send_from_directory(FRONTEND_DIR, 'index.html')

def _build_attendance_window(attendance_map, office_dates, holidays, end_date, rolling_weeks):
    """Generate weekday attendance for a full rolling window."""
    from datetime import date as dt_date
    today = dt_date.today()

    # Find Monday of current week
    current_week_monday = today - timedelta(days=today.weekday())

    # For compliance, we need 12 COMPLETED weeks before current week
    # So start from 13 weeks ago (to have 12 full weeks + current partial week)
    compliance_start = current_week_monday - timedelta(weeks=rolling_weeks)

    # For suggestions, extend 16 weeks into future (enough for rolling window checks)
    future_end = today + timedelta(days=16 * 7)

    # Use the furthest future date for the window end
    if end_date:
        actual_end_date = max(end_date, future_end)
    else:
        actual_end_date = future_end

    holiday_dates = {h.date for h in holidays}

    attendance = []
    current = compliance_start
    while current <= actual_end_date:
        if current.weekday() < 5:  # Mon-Fri only
            is_holiday = current in holiday_dates
            if current in attendance_map:
                # Explicitly marked day - use that value
                is_office = attendance_map[current]
                reason = "Office" if is_office else "WFH"
            elif current in office_dates:
                # Also in office_dates set
                is_office = True
                reason = "Office"
            elif current < today:
                # Past unmarked days - treat as WFH (they didn't go to office)
                is_office = False
                reason = "WFH"
            else:
                # Future unmarked days - treat as "unmarked" (potential office)
                # Mark as office=True so the suggestion algorithm sees them as candidates
                is_office = True
                reason = "Unmarked"

            if is_holiday:
                is_office = False
                reason = "Holiday"

            attendance.append(
                AttendanceDay(
                    date=current,
                    is_office=is_office,
                    is_holiday=is_holiday,
                    reason=reason
                )
            )
        current += timedelta(days=1)

    return attendance

@app.route('/api/policy', methods=['GET'])
def get_policy():
    """Get current WFH policy"""
    return jsonify(Config.get_policy_dict())

@app.route('/api/policy', methods=['POST'])
def update_policy():
    """
    Update WFH policy settings.
    Expected format: {
        'min_days_per_week': 4,
        'rolling_window_weeks': 12,
        'best_weeks_to_count': 8
    }
    """
    global policy, planner

    try:
        data = request.json

        # Update config
        if 'min_days_per_week' in data:
            Config.MIN_DAYS_PER_WEEK = int(data['min_days_per_week'])
        if 'rolling_window_weeks' in data:
            Config.ROLLING_WINDOW_WEEKS = int(data['rolling_window_weeks'])
        if 'best_weeks_to_count' in data:
            Config.BEST_WEEKS_TO_COUNT = int(data['best_weeks_to_count'])

        # Validate updated config
        Config.validate_policy()

        # Recreate policy and planner with new settings
        policy = WFHPolicy(
            min_days_per_week=Config.MIN_DAYS_PER_WEEK,
            rolling_window_weeks=Config.ROLLING_WINDOW_WEEKS,
            best_weeks_to_count=Config.BEST_WEEKS_TO_COUNT
        )
        planner = WFHPlanner(policy)

        return jsonify({
            'status': 'success',
            'message': 'Policy updated successfully',
            'policy': Config.get_policy_dict()
        })

    except ValueError as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 400
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': f'Invalid configuration: {str(e)}'
        }), 400

@app.route('/api/holidays', methods=['GET'])
def get_default_holidays():
    """Get default holidays list"""
    return jsonify({
        'holidays': Config.DEFAULT_HOLIDAYS,
        'count': len(Config.DEFAULT_HOLIDAYS)
    })

@app.route('/api/attendance', methods=['POST'])
def upload_attendance():
    """
    Upload attendance data.
    Expected format: {
        'attendance': [
            {'date': '2025-01-06', 'is_office': true, 'reason': 'Office'},
            ...
        ],
        'office_days': [
            '2026-01-05', '2026-01-06', ...
        ],
        'wfh_days': [
            '2026-01-07', ...
        ],
        'holidays': [
            {'date': '2025-01-26', 'name': 'Republic Day'},
            ...
        ]
    }
    """

    data = request.json

    # Parse holidays
    holidays = []
    for item in data.get('holidays', []):
        holiday = Holiday(
            date=datetime.fromisoformat(item['date']).date(),
            name=item.get('name', 'Holiday')
        )
        holidays.append(holiday)

    # Parse attendance data or office-only dates
    attendance_list = []
    office_days = data.get('office_days', [])
    wfh_days = data.get('wfh_days', [])
    attendance_map = {}

    # Build attendance map from office_days and wfh_days
    if office_days or wfh_days or data.get('office_days') is not None:
        office_dates = set()

        # Add office days to map
        for d in office_days:
            day_date = datetime.fromisoformat(d).date()
            attendance_map[day_date] = True
            office_dates.add(day_date)

        # Add WFH days to map
        for d in wfh_days:
            day_date = datetime.fromisoformat(d).date()
            attendance_map[day_date] = False

        end_date_candidates = list(attendance_map.keys()) + [h.date for h in holidays]
        end_date = max(end_date_candidates) if end_date_candidates else date.today()

        attendance_list = _build_attendance_window(
            attendance_map=attendance_map,
            office_dates=office_dates,
            holidays=holidays,
            end_date=end_date,
            rolling_weeks=policy.rolling_window_weeks
        )
        mode_message = f"Loaded {len(office_days)} office days and {len(wfh_days)} WFH days"
    else:
        office_dates = set()
        for item in data.get('attendance', []):
            is_office = item.get('is_office')
            if is_office is None:
                is_office = True
            day_date = datetime.fromisoformat(item['date']).date()
            attendance_map[day_date] = is_office
            if is_office:
                office_dates.add(day_date)

        end_date_candidates = list(attendance_map.keys()) + [h.date for h in holidays]
        end_date = max(end_date_candidates) if end_date_candidates else date.today()
        attendance_list = _build_attendance_window(
            attendance_map=attendance_map,
            office_dates=office_dates,
            holidays=holidays,
            end_date=end_date,
            rolling_weeks=policy.rolling_window_weeks
        )
        mode_message = f"Loaded {len(attendance_map)} attendance records"

    # Create plan and store in session
    user_plan = planner.create_attendance_plan(attendance_list, holidays)
    _set_user_plan(user_plan)

    return jsonify({
        'status': 'success',
        'message': f'{mode_message} and {len(holidays)} holidays',
        'weeks_loaded': len(user_plan.weeks)
    })

@app.route('/api/validate', methods=['GET'])
def validate_plan():
    """Validate current plan against policy"""
    user_plan = _get_user_plan()
    if user_plan is None:
        return jsonify({'error': 'No plan loaded'}), 400

    is_compliant, message, details = planner.validate_wfh_plan(user_plan)

    return jsonify({
        'compliant': is_compliant,
        'message': message,
        'details': details
    })

@app.route('/api/forecast', methods=['GET'])
def get_forecast():
    """Get compliance forecast for all rolling windows"""
    user_plan = _get_user_plan()
    if user_plan is None:
        return jsonify({'error': 'No plan loaded'}), 400

    forecast = planner.get_compliance_forecast(user_plan)

    return jsonify({
        'forecast': forecast,
        'current_status': forecast[-1] if forecast else None
    })

@app.route('/api/suggestions', methods=['POST'])
def get_suggestions():
    """
    Get suggested WFH days.
    Expected: {
        'num_days': 5,
        'office_days': ['2026-01-05', ...],  # optional - latest calendar data
        'wfh_days': ['2026-01-06', ...],     # optional - latest calendar data
        'holidays': [{'date': '2026-01-26', 'name': 'Republic Day'}, ...]  # optional
    }
    If calendar data is provided, it will be used instead of stored plan.
    """
    data = request.json
    num_days = data.get('num_days', 5)

    # Check if inline calendar data was provided
    if 'office_days' in data or 'wfh_days' in data or 'holidays' in data:
        # Build a fresh plan from the provided data
        holidays = []
        for item in data.get('holidays', []):
            holiday = Holiday(
                date=datetime.fromisoformat(item['date']).date(),
                name=item.get('name', 'Holiday')
            )
            holidays.append(holiday)

        # Build attendance map from office_days and wfh_days
        attendance_map = {}
        office_dates = set()

        for d in data.get('office_days', []):
            day_date = datetime.fromisoformat(d).date()
            attendance_map[day_date] = True
            office_dates.add(day_date)

        for d in data.get('wfh_days', []):
            day_date = datetime.fromisoformat(d).date()
            attendance_map[day_date] = False

        # Build attendance window
        end_date_candidates = list(attendance_map.keys()) + [h.date for h in holidays]
        end_date = max(end_date_candidates) if end_date_candidates else date.today()

        attendance_list = _build_attendance_window(
            attendance_map=attendance_map,
            office_dates=office_dates,
            holidays=holidays,
            end_date=end_date,
            rolling_weeks=policy.rolling_window_weeks
        )

        # Create a fresh plan
        fresh_plan = planner.create_attendance_plan(attendance_list, holidays)
        suggested = planner.suggest_wfh_days(fresh_plan, num_days)
    else:
        # Use stored plan from session
        user_plan = _get_user_plan()
        if user_plan is None:
            return jsonify({'error': 'No plan loaded'}), 400
        suggested = planner.suggest_wfh_days(user_plan, num_days)

    return jsonify({
        'suggested_wfh_days': [d.isoformat() for d in suggested]
    })

@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({'status': 'ok'})

@app.route('/api/debug', methods=['GET'])
def debug_info():
    """Debug endpoint to check attendance window"""
    from datetime import date as dt_date
    today = dt_date.today()
    current_week_monday = today - timedelta(days=today.weekday())
    compliance_start = current_week_monday - timedelta(weeks=policy.rolling_window_weeks)

    user_plan = _get_user_plan()
    info = {
        'today': today.isoformat(),
        'current_week_monday': current_week_monday.isoformat(),
        'compliance_window_start': compliance_start.isoformat(),
        'plan_loaded': user_plan is not None,
        'session_id': _get_session_id()
    }

    if user_plan:
        info['total_weeks'] = len(user_plan.weeks)
        info['weeks'] = [
            {
                'index': i,
                'start': w.start_date.isoformat(),
                'office_days': w.office_days(),
                'is_completed': w.start_date < current_week_monday
            }
            for i, w in enumerate(user_plan.weeks)
        ]
        # Count completed weeks
        completed = sum(1 for w in user_plan.weeks if w.start_date < current_week_monday)
        info['completed_weeks'] = completed

    return jsonify(info)


@app.route('/api/extract-calendar', methods=['POST'])
def extract_calendar():
    """
    Extract office days from an uploaded calendar image.
    Accepts multipart form data with an image file.
    Optional query params:
      - start_month: YYYY-MM format (e.g., 2025-10)
      - num_months: number of months in image (default: 4)
    Returns JSON with extracted dates.
    """
    try:
        # Check if file was uploaded
        if 'image' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No image file provided. Please upload a calendar image.'
            }), 400

        file = request.files['image']

        if file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No file selected'
            }), 400

        # Check file extension
        allowed_extensions = {'.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.webp'}
        ext = os.path.splitext(file.filename)[1].lower()
        if ext not in allowed_extensions:
            return jsonify({
                'success': False,
                'error': f'Invalid file type. Allowed: {", ".join(allowed_extensions)}'
            }), 400

        # Get optional parameters
        start_month = request.form.get('start_month')
        num_months = int(request.form.get('num_months', 4))

        # Parse start_month if provided
        start_month_num = None
        start_year = None
        if start_month:
            try:
                dt = datetime.strptime(start_month, '%Y-%m')
                start_month_num = dt.month
                start_year = dt.year
            except ValueError:
                return jsonify({
                    'success': False,
                    'error': 'Invalid start_month format. Use YYYY-MM.'
                }), 400

        # Save to temp file
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name

        # Debug: log file info and also save a copy for inspection
        file_size = os.path.getsize(tmp_path)
        print(f"[DEBUG] Uploaded file: {file.filename}, size: {file_size} bytes, saved to: {tmp_path}")

        # Save a debug copy to compare
        debug_copy_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploaded_debug' + ext)
        import shutil
        shutil.copy(tmp_path, debug_copy_path)
        print(f"[DEBUG] Debug copy saved to: {debug_copy_path}")

        try:
            # Extract dates using calendar_extractor
            print(f"[DEBUG] Calling extract_blue_dates with num_months={num_months}, start_month={start_month_num}, start_year={start_year}")
            dates = extract_blue_dates(
                tmp_path,
                num_months=num_months,
                start_month=start_month_num,
                start_year=start_year,
                debug=True  # Enable debug mode to see extraction details
            )

            print(f"[DEBUG] Extracted {len(dates)} dates: {[d.isoformat() for d in dates]}")

            # Convert to ISO format strings
            date_strings = [d.isoformat() for d in dates]

            return jsonify({
                'success': True,
                'dates': date_strings,
                'count': len(date_strings),
                'tesseract_available': TESSERACT_AVAILABLE,
                'message': f'Successfully extracted {len(date_strings)} office days from calendar image.'
            })

        finally:
            # Clean up temp file
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    except ValueError as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'hint': 'If month detection failed, try providing start_month parameter.'
        }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Failed to process image: {str(e)}'
        }), 500


if __name__ == '__main__':
    app.run(
        debug=Config.DEBUG,
        host=Config.HOST,
        port=Config.PORT
    )
