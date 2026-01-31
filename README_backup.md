# WFH Planner - Web App Structure

## Project Overview
This web app helps you plan work-from-home (WFH) days while complying with your office's attendance policy. The policy is **fully configurable**:
- **Minimum days/week in office** (default: 4) - customizable
- **Rolling window weeks** (default: 12) - customizable
- **Best weeks to count** (default: 8) - customizable

## Directory Structure

```
WFH_Recommender/
â”œâ”€â”€ backend/
â”‚   â”œâ”€â”€ app.py              # Flask API server
â”‚   â”œâ”€â”€ models.py           # Data models (Policy, Attendance, Week, etc.)
â”‚   â”œâ”€â”€ planner.py          # Core planning logic & validation
â”‚   â”œâ”€â”€ config.py           # Configuration management
â”‚   â”œâ”€â”€ config.json         # Configuration file (JSON)
â”‚   â””â”€â”€ requirements.txt    # Python dependencies
â””â”€â”€ frontend/
    â””â”€â”€ index.html          # Standalone HTML/JS UI
```

## Quick Start

### 1. Backend Setup
```bash
cd backend
pip install -r requirements.txt
python app.py
```
Server runs on http://127.0.0.1:5000

### 2. Frontend
Open `frontend/index.html` in your browser.

## Configuration

### 3 Ways to Configure the Policy

#### Option 1: Using the Web UI (Easiest)
1. Open `frontend/index.html`
2. Go to **"âš™ï¸ Configure Policy"** section
3. Update the values:
   - Min Days per Week in Office
   - Rolling Window (weeks)
   - Best Weeks to Count
4. Click **"Update Policy"**

#### Option 2: Using Environment Variables
Set environment variables before running the app:

```bash
# Windows PowerShell
$env:WFH_MIN_DAYS_PER_WEEK=4
$env:WFH_ROLLING_WINDOW_WEEKS=12
$env:WFH_BEST_WEEKS_TO_COUNT=8
python app.py

# Linux/Mac
export WFH_MIN_DAYS_PER_WEEK=4
export WFH_ROLLING_WINDOW_WEEKS=12
export WFH_BEST_WEEKS_TO_COUNT=8
python app.py
```

#### Option 3: Using config.json File
Edit `backend/config.json`:

```json
{
  "policy": {
    "min_days_per_week": 4,
    "rolling_window_weeks": 12,
    "best_weeks_to_count": 8
  },
  "flask": {
    "debug": true,
    "host": "127.0.0.1",
    "port": 5000
  }
}
```

**Priority Order** (highest to lowest):
1. Web UI update (POST `/api/policy`)
2. Environment variables
3. config.json file
4. Default values

## How to Use

### Step 1: Configure Policy (if needed)
Adjust policy parameters using any of the 3 methods above.

### Step 2: Prepare Your Data
1. **Screenshot your attendance calendar** from your office portal
2. **Convert to JSON** with this format:
```json
{
  "attendance": [
    {"date": "2025-01-06", "is_office": true, "reason": "Office"},
    {"date": "2025-01-07", "is_office": false, "reason": "WFH"}
  ],
  "holidays": [
    {"date": "2025-01-26", "name": "Republic Day"},
    {"date": "2025-02-26", "name": "Foundation Day"}
  ]
}
```
````

### Step 2: Upload & Validate
- Paste JSON in the frontend
- Click "Upload Data"
- View compliance status and forecast

### Step 3: Plan WFH Days
- Set number of days to suggest
- Get recommendations
- Update your calendar

## Key Features

### Compliance Validation
âœ… Checks if your plan meets the policy
âœ… Shows required office days
âœ… Suggests optimal WFH days

### 12-Week Forecast
ðŸ“Š Rolling window analysis
ðŸ“Š Shows which weeks are compliant
ðŸ“Š Helps predict future compliance

### WFH Suggestions
ðŸ’¡ Recommends days to work from home
ðŸ’¡ Respects holidays
ðŸ’¡ Maximizes flexibility

## Data Model

### Core Classes (models.py)
- **AttendanceDay**: Single day record (date, is_office, is_holiday)
- **Week**: Collection of days with attendance calculation
- **AttendancePlan**: Complete plan with weeks, holidays, policy
- **WFHPolicy**: Office rules (4 days/week, 12-week window, etc.)

### Core Logic (planner.py)
- **WFHPlanner**: Main engine
  - `create_attendance_plan()`: Organize raw data into weeks
  - `validate_wfh_plan()`: Check policy compliance
  - `get_compliance_forecast()`: Get rolling window analysis
  - `suggest_wfh_days()`: Recommend WFH dates

### API Endpoints (app.py)
- `GET /api/policy` - Get office policy
- `POST /api/attendance` - Upload attendance & holidays
- `GET /api/validate` - Validate current plan
- `GET /api/forecast` - Get 12-week forecast
- `POST /api/suggestions` - Get WFH day recommendations

## Future Enhancements

1. **Better Suggestions Algorithm**
   - Consider upcoming holidays
   - Optimize for specific weeks
   - Learn from patterns

2. **Data Import**
   - Screenshot upload with OCR
   - CSV import
   - Calendar API integration

3. **Persistence**
   - Database (SQLite/PostgreSQL)
   - Save multiple plans
   - History tracking

4. **Notifications**
   - Email alerts for compliance risk
   - Upcoming office days
   - Holiday reminders

5. **Mobile App**
   - React Native version
   - Offline support
   - Mobile-optimized UI

## Policy Calculation Example

If you have 12 weeks of data:
- Week 1-12: Office days = [5, 4, 3, 5, 4, 4, 5, 5, 3, 4, 4, 5]
- **Sorted (desc)**: [5, 5, 5, 5, 4, 4, 4, 4, 4, 3, 3]
- **Best 8 weeks**: [5, 5, 5, 5, 4, 4, 4, 4]
- **Average**: 32/8 = 4.0 days/week âœ… Compliant

## Troubleshooting

**"No plan loaded"** â†’ Upload attendance data first

**"Not enough historical data"** â†’ Need at least 12 weeks of data

**API connection error** â†’ Make sure backend is running on port 5000

## Technology Stack

- **Backend**: Python + Flask
- **Frontend**: HTML5 + JavaScript (Vanilla)
- **Data**: JSON (can be upgraded to SQLite/PostgreSQL)
- **API**: REST API with CORS support

---

Happy WFH planning! ðŸ 

