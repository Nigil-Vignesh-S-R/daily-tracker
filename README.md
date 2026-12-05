# Daily Tracker
Daily Tracker is a modern desktop habit-tracking application built with **Python**, **PyQt5**, and **SQLite3**. It helps users build consistent routines by allowing them to create habits, track daily progress, maintain streaks, and write daily notes through a clean and responsive desktop interface.

Unlike web-based habit trackers, Daily Tracker stores all data locally using SQLite, making it lightweight, portable, and easy to set up—no external database server is required.

---

# Features

## Habit Management

- Create and delete habits with ease.
- Prevents duplicate habit entries.
- Input validation for reliable data.
- Instant UI updates after modifications.
- Preserves the creation date of every habit.
---

## Daily Habit Tracking

- Mark habits as completed for the current day.
- Completion history is permanently stored.
- Only today's entries are editable.
- Browse previous and upcoming months using the integrated calendar.
- Color-coded completion indicators (✓ Completed / ✗ Incomplete).
- Completion indicators are only shown from a habit's creation date onward.
---

## Progress Dashboard

- Live completion percentage.
- Progress bar with visual feedback.
- Completed habits vs total habits.
- Statistics update automatically.

---

## Streak Tracking

- Automatically calculates your current streak.
- Restores streak correctly after restarting the application.
- Encourages consistency through daily progress.

> **Consistency Beats Intensity.**

---

## Interactive Calendar

- Navigate seamlessly between months.
- Automatically synchronizes with the habit table.
- Supports months with 28, 29, 30, and 31 days.
- Review previous completion history effortlessly.

---

## Daily Notes

- Write notes for each day.
- Automatically saves your notes.
- Loads previously saved notes when reopening the application.

---

## Local SQLite Database

- Stores habits, completion records, and notes locally.
- No database installation required.
- Lightweight and portable.
- Uses relational tables with foreign key support.
- Clean separation between the user interface and database layer.

---

## Stats & Streak Analytics

- Stats page: today's completion donut, monthly completion chart(year wise display), daily completion rate(month wise chart), and best performing habit.
- Streak page: longest streak, best week, habit which needs attention, weekly consistency, consistency calendar and habit performance over time.
- Charts built with Matplotlib and follow the active theme.
- Analytics are computed in background threads, so the interface stays responsive.
- Pages reload only when your data changes.

---

## Responsive User Experience

- Database operations run in background threads using **QThread**.
- Prevents the interface from freezing during database operations.
- Uses Qt's signal-slot mechanism for real-time updates.
- Smooth and responsive desktop experience.

---

## Modern Desktop Interface

- Modern dark & light themes.
- Custom SVG icons.
- Interactive calendar.
- Progress dashboard.
- Statistics panel.
- Dedicated streak widget.
- Responsive tables with synchronized scrolling.
- Highlights the current day for improved usability.
- Color-coded habit completion indicators.

---

# Tech Stack

- Python
- PyQt5
- SQLite3
- pandas
- Matplotlib
- Qt Signals & Slots
- QThread

---

# Installation

## 1. Clone the repository

```bash
git clone https://github.com/Nigil-Vignesh-S-R/daily-tracker.git

cd daily-tracker
```

---

## 2. Install the required packages

```bash
pip install -r requirements.txt
```

---

## 3. Run the application

```bash
python dailytracker_ui.py
```

---

   ## Download (Windows)

   Get the latest build from the [Releases page](https://github.com/Nigil-Vignesh-S-R/daily-tracker/releases),
   unzip it, and run `DailyTracker.exe`. No Python needed.

---
# Screenshots
### Dark theme
<img width="1201" height="749" alt="image" src="https://github.com/user-attachments/assets/5ccc8246-b1fa-4b01-9537-a4ac939319ed" />

**cursor over dashboard**
<img width="1199" height="746" alt="image" src="https://github.com/user-attachments/assets/06756167-2a95-448a-bafa-0d99bcfdaa60" />
<img width="1200" height="748" alt="image" src="https://github.com/user-attachments/assets/1645ff0d-7901-4b57-836f-3bdb6956acbd" />
<img width="1199" height="766" alt="image" src="https://github.com/user-attachments/assets/dcbcf0e7-1062-4aad-80c4-3793dc1115e8" />
<img width="1198" height="761" alt="image" src="https://github.com/user-attachments/assets/d986c288-1a5d-45f7-af96-75ed2458b781" />
<img width="1198" height="750" alt="image" src="https://github.com/user-attachments/assets/384a79e2-c66a-40de-8beb-a62d80ba51d7" />

### Light Theme
<img width="1200" height="749" alt="image" src="https://github.com/user-attachments/assets/3ac8c77b-0f45-4c49-b87b-ecf7ab04354c" />
<img width="1199" height="750" alt="image" src="https://github.com/user-attachments/assets/1b1ebb87-f87b-4b49-97a6-3d2b5c6674f5" />
<img width="1200" height="759" alt="image" src="https://github.com/user-attachments/assets/8c7f73f6-265e-4b8d-b55b-26577533b8ce" />
<img width="1199" height="746" alt="image" src="https://github.com/user-attachments/assets/fd08bc31-ad41-4c1d-933c-1efe70891e8c" />

---

# Current Features

- ✅ Habit Management
- ✅ Daily Habit Tracking
- ✅ Progress Dashboard
- ✅ Current Streak
- ✅ Calendar Navigation
- ✅ Daily Notes
- ✅ Responsive UI using QThread
- ✅ SQLite Database
- ✅ Modern Dark & Light Theme
- ✅ Stats Page
- ✅ Streak Analytics

---

# Roadmap

### Completed

- [x] Habit Management
- [x] Daily Tracking
- [x] Calendar Navigation
- [x] Progress Dashboard
- [x] Current Streak
- [x] Daily Notes
- [x] Responsive Database Operations
- [x] Theme switching
- [x] Bottom status bar
- [x] Drag-and-drop habit reordering
- [x] Renaming/Updating habit names
- [x] Settings Page
- [x] Longest Streak Statistics
- [x] Habit-wise Analytics
- [x] CSV Export
- [x] Monthly Analytics
- [x] Completion Graphs (Matplotlib)

---

# Version

**Current Version:** `v1.0.9`

### Recent Improvements

- Added the Stats page (completion donut, monthly chart, 7-day rate, best habit)
- Streak page now shows best day, best week, and per-habit streak bars
- Faster Streak page loading and fixes for chart and layout issues

---

# Objectives

This project was developed to improve productivity:

- Desktop application development with **PyQt5**
- Multithreading using **QThread**
- SQLite database design
- Qt's Signal-Slot architecture
- Responsive GUI programming
- Clean application architecture
- Object-oriented programming in Python

---

## Support

If you found this project useful, consider giving it a **⭐ Star** on GitHub.

It helps others discover the project and motivates future development.

**Author:** S R Nigil Vignesh
