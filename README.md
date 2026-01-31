# 🏠 WFH Planner - Smart Work-From-Home Planning Assistant

> **Plan your WFH days intelligently while staying compliant with office attendance policies.**

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-2.0+-green.svg)](https://flask.palletsprojects.com)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 🎯 Why WFH Planner?

In today's hybrid work environment, many organizations have implemented mandatory in-office attendance policies—like *"minimum 4 days per week on average over a 12-week rolling window, counting your best 8 weeks."*

Tracking compliance manually is **tedious, error-prone, and stressful**. One miscalculation could mean an unexpected policy violation.

**WFH Planner solves this by:**

- 📊 **Automatically calculating your compliance status** using the "best weeks" approach
- 🔮 **Forecasting future compliance** so you can plan ahead with confidence
- 💡 **Suggesting optimal WFH days** that maximize your flexibility while keeping you compliant
- 📅 **Extracting your attendance directly from calendar screenshots** using OCR technology
- 🎛️ **Supporting fully configurable policies** to match your organization's specific rules

### Who Should Use This?

| User | Benefit |
|------|---------|
| 👨‍💼 **Employees** | Maximize WFH flexibility without worrying about compliance |
| 👩‍💼 **Managers** | Help team members plan their hybrid schedules |
| 🏢 **HR Teams** | Provide a self-service tool for attendance planning |
| 🌍 **Remote Workers** | Plan office visits strategically when you have flexibility |

---

## ✨ Key Features

### 🖼️ Calendar Image Extraction
Upload a screenshot of your Outlook/calendar, and the app **automatically extracts your office attendance days** using:
- **Tesseract OCR** for month/header detection
- **HSV color analysis** to identify blue-highlighted office days
- **Smart grid detection** for accurate date mapping across multiple months

### 📊 Compliance Dashboard
- Real-time compliance status with detailed breakdown
- Visual indicator: ✅ Compliant or ❌ Non-compliant
- See exactly which weeks are counted and which are dropped
- Expandable details showing best 8 and worst 4 weeks

### 🔮 Rolling Window Forecast
- Visualize compliance across the entire 12-week window
- Color-coded status for each week
- Identify potential compliance risks before they happen

### 💡 Smart WFH Suggestions
- Get personalized recommendations for which future days to work from home
- Algorithm ensures every suggestion maintains compliance
- Respects holidays and already-marked office days
- Suggestions update dynamically as you modify the calendar

### 🗓️ Interactive Calendar
- Click to toggle: Office → WFH → Holiday → Clear
- Visual color coding for different day types
- Navigate between months easily
- See suggested WFH days highlighted

### 👥 Multi-User Session Support
- Each browser session gets isolated data
- Multiple users can use the app simultaneously
- Sessions persist for 24 hours

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.8+** with pip
- **[Tesseract OCR](https://github.com/tesseract-ocr/tesseract)** installed (for calendar image extraction)
  - Windows: Download installer from [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki)
  - Mac: `brew install tesseract`
  - Linux: `sudo apt install tesseract-ocr`

### Installation

```bash
# Clone or download the project
cd WFH_Recommender

# Create virtual environment (recommended)
python -m venv .venv

# Activate virtual environment
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

# Install dependencies
pip install -r backend/requirements.txt
pip install -r requirements_extractor.txt

# Start the server
python backend/app.py
```

### Access the App
Open your browser: **http://127.0.0.1:5000**

That's it! 🎉

---

## 📁 Project Structure

```
WFH_Recommender/
├── backend/
│   ├── app.py              # Flask API server with session support
│   ├── models.py           # Data models (Policy, Attendance, Week)
│   ├── planner.py          # Core planning & validation logic
│   ├── config.py           # Configuration management
│   ├── config.json         # Policy configuration file
│   ├── holidays.json       # Default holidays (20+ Indian holidays)
│   └── requirements.txt    # Backend Python dependencies
├── frontend/
│   └── index.html          # Complete single-page application
├── calendar_extractor.py   # OCR-based calendar image processor
├── requirements_extractor.txt  # Image processing dependencies
└── README.md               # This file
```

---

## 🎮 How to Use

### Method 1: Upload Calendar Screenshot (Recommended) 📸

1. **Take a screenshot** of your attendance calendar
   - Works with Outlook, Google Calendar, or any calendar with blue-highlighted days
   - Include 3-4 months for best results

2. **Drag & drop** the image onto the upload zone

3. **Review extracted dates** on the interactive calendar

4. **Load holidays** by clicking "📅 Load Default Holidays"

5. **Click "Upload Data"** to see your compliance status

### Method 2: Interactive Calendar 🖱️

Click directly on calendar dates:

| Click | Result |
|-------|--------|
| 1st | Mark as Office (blue) |
| 2nd | Mark as WFH (green) |
| 3rd | Mark as Holiday (orange) |
| 4th | Clear |

### Method 3: JSON Input 📝

Enter data in the text areas:

**Office Days:**
```json
["2026-01-05", "2026-01-06", "2026-01-08"]
```

**Holidays:**
```json
[{"date": "2026-01-26", "name": "Republic Day"}]
```

---

## ⚙️ Configuration

### Policy Settings

| Setting | Default | Description |
|---------|---------|-------------|
| Min Days/Week | 4 | Minimum office days required per week on average |
| Rolling Window | 12 weeks | How far back to look for compliance |
| Best Weeks to Count | 8 | Only count your best X weeks (drops worst weeks) |

### Configure via Web UI (Easiest)
1. Go to **"⚙️ Configure Policy"** section
2. Adjust values and click **"Update Policy"**
3. Page auto-refreshes with new calculations

### Configure via Environment Variables
```bash
# Windows PowerShell
$env:WFH_MIN_DAYS_PER_WEEK=4
$env:WFH_ROLLING_WINDOW_WEEKS=12
$env:WFH_BEST_WEEKS_TO_COUNT=8
python backend/app.py
```

### Configure via config.json
```json
{
  "policy": {
    "min_days_per_week": 4,
    "rolling_window_weeks": 12,
    "best_weeks_to_count": 8
  }
}
```

---

## 📐 How the Policy Works

### The "Best X of Y Weeks" Approach

Many organizations use a **forgiving policy** that drops your worst weeks. This means occasional low weeks won't hurt you if you make up for them.

**Example**: 4 days/week average, 12-week window, best 8 weeks counted

| Week | Office Days | Status |
|------|-------------|--------|
| Week 1 | 5 | ✅ Counted |
| Week 2 | 4 | ✅ Counted |
| Week 3 | 3 | ❌ Dropped |
| Week 4 | 5 | ✅ Counted |
| Week 5 | 4 | ✅ Counted |
| Week 6 | 4 | ✅ Counted |
| Week 7 | 5 | ✅ Counted |
| Week 8 | 5 | ✅ Counted |
| Week 9 | 2 | ❌ Dropped |
| Week 10 | 4 | ✅ Counted |
| Week 11 | 3 | ❌ Dropped |
| Week 12 | 5 | ❌ Dropped |

**Calculation:**
- Sort weeks by office days (descending)
- Take best 8: [5, 5, 5, 5, 4, 4, 4, 4] = **36 days**
- Average: 36 ÷ 8 = **4.5 days/week** ✅ Compliant!

Even with some 2-3 day weeks, you're still compliant because those weeks get dropped!

---

## 🔌 API Reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Serve frontend application |
| `/api/policy` | GET | Get current policy settings |
| `/api/policy` | POST | Update policy settings |
| `/api/holidays` | GET | Get default holidays list |
| `/api/attendance` | POST | Upload attendance & holidays data |
| `/api/validate` | GET | Check current compliance status |
| `/api/forecast` | GET | Get rolling window forecast |
| `/api/suggestions` | POST | Get WFH day recommendations |
| `/api/extract-calendar` | POST | Extract dates from calendar image |
| `/api/debug` | GET | Debug endpoint for troubleshooting |
| `/api/health` | GET | Health check endpoint |

---

## 🛠️ Technology Stack

| Component | Technology |
|-----------|------------|
| Backend | Python 3.8+, Flask, Flask-CORS |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Image Processing | OpenCV, Tesseract OCR, NumPy |
| Session Management | Flask Sessions (server-side) |

---

## 🐛 Troubleshooting

| Issue | Solution |
|-------|----------|
| "No plan loaded" | Upload attendance data first |
| "Not enough historical data" | Need at least 12 completed weeks of data |
| Calendar extraction shows wrong dates | Ensure image has clear blue highlighting |
| Tesseract not found | Install Tesseract and add to PATH |
| Holidays not loading | Ensure server is running on port 5000 |
| Policy changes not reflected | Page now auto-refreshes after update |
| Session data lost | Sessions expire after 24 hours |

---

## 🗺️ Future Roadmap

- [ ] 📊 CSV import/export
- [ ] 📆 Google Calendar API integration
- [ ] 📧 Email notifications for compliance risk
- [ ] 👥 Team/manager dashboard view
- [ ] 📱 Mobile-responsive design improvements
- [ ] 🐳 Docker containerization
- [ ] 💾 Database persistence (SQLite/PostgreSQL)

---

## 🤝 Contributing

Contributions are welcome! Feel free to:
- 🐛 Report bugs
- 💡 Suggest features
- 🔧 Submit pull requests

---

## 📄 License

MIT License - feel free to use and modify for your needs.

---

<div align="center">

**Happy WFH Planning! 🏠✨**

*Built with ❤️ for hybrid workers everywhere*

</div>
