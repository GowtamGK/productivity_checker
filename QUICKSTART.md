# FocusLens Quick Start Guide

## 🚀 Flask Version (Recommended - Smooth Video)

### Installation

```bash
# Install dependencies
py -3.10 -m pip install -r requirements.txt
```

### Run

```bash
# Start Flask server
py -3.10 app_flask.py
```

Then open **http://localhost:5000** in your browser.

### Features

✅ **Smooth real-time video** - No flickering, WebSocket-based streaming  
✅ **Instant updates** - State changes appear immediately  
✅ **Better performance** - No page refreshes  
✅ **Easy deployment** - Standard Flask app, deployable anywhere  

---

## 📱 Streamlit Version (Original)

### Run

```bash
# Start Streamlit app
py -3.10 -m streamlit run app.py
```

Then open **http://localhost:8501** in your browser.

### Note

⚠️ The Streamlit version has flickering due to page refreshes. Use Flask version for better experience.

---

## 🐛 Fixed Issues

1. ✅ **State bug fixed** - Now correctly returns to "Focused" when looking back at screen
2. ✅ **pyttsx3 threading fixed** - Voice reminders work without errors
3. ✅ **Smooth video** - Flask version eliminates flickering

---

## 📋 Requirements

- Python 3.10 or 3.11 (64-bit)
- Webcam
- Windows/Linux/Mac

---

## 🎯 Which Version to Use?

**Use Flask (`app_flask.py`)** if you want:
- Smooth, flicker-free video
- Better real-time performance
- Easy deployment to cloud platforms

**Use Streamlit (`app.py`)** if you:
- Prefer Streamlit's UI framework
- Don't mind occasional flickering
- Want to deploy to Streamlit Cloud

**Recommendation:** Use Flask version for the best experience! 🎉
