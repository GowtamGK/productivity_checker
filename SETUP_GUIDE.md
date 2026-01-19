# FocusLens Setup Guide

## ⚠️ CRITICAL: Python Version Requirements

**Use Python 3.10 or 3.11** - These are the most stable versions for MediaPipe.

### Why Not Python 3.14?
- MediaPipe officially supports Python 3.9-3.12
- Python 3.13+ is NOT supported yet
- You'll get import errors and missing modules

### Why Not MediaPipe 0.10.31?
- MediaPipe 0.10.31 removed the `solutions` API
- We use `mp.solutions.face_mesh` which doesn't exist in 0.10.31
- MediaPipe 0.10.9 still has the solutions API and works perfectly

## 📥 Installation Steps

### Step 1: Install Python 3.10 or 3.11

1. **Download Python 3.10 or 3.11** (64-bit):
   - Go to: https://www.python.org/downloads/
   - Download Python 3.10.11 or Python 3.11.9 (latest 3.10/3.11)
   - **IMPORTANT**: Select "64-bit" installer, NOT 32-bit
   - During installation, check "Add Python to PATH"

2. **Verify installation**:
   ```bash
   python --version
   # Should show: Python 3.10.x or Python 3.11.x
   
   python -c "import platform; print(platform.architecture()[0])"
   # Should show: 64bit
   ```

### Step 2: Install Dependencies

```bash
cd C:\Users\garap\OneDrive\Desktop\fun\focuslens

# Upgrade pip
python -m pip install --upgrade pip

# Install MediaPipe 0.10.9 (has solutions API)
python -m pip install mediapipe==0.10.9

# Install other dependencies
python -m pip install -r requirements.txt
```

### Step 3: Test Setup

```bash
python test_setup.py
```

### Step 4: Run the App

```bash
streamlit run app.py
```

## 🔍 If You Still Have Issues

### Check Python Version
```bash
python --version
```
Must be 3.10.x or 3.11.x

### Check MediaPipe Version
```bash
python -c "import mediapipe as mp; print(mp.__version__)"
```
Should be 0.10.9

### Check if solutions API exists
```bash
python -c "import mediapipe as mp; print(hasattr(mp, 'solutions'))"
```
Should print: `True`

## 📚 Reference Projects

These exam proctoring projects use similar setup:
- **AaravMehta/Exam-Cheating-Detection**: Uses MediaPipe with solutions API
- **Python-Gaze-Face-Tracker**: Uses `mp.solutions.face_mesh`
- **Face-Recognition**: Uses MediaPipe face detection

All these projects use Python 3.10/3.11 with MediaPipe 0.10.x (not 0.10.31).

## ✅ Quick Checklist

- [ ] Python 3.10 or 3.11 installed (64-bit)
- [ ] MediaPipe 0.10.9 installed (NOT 0.10.31)
- [ ] `python -c "import mediapipe as mp; print(hasattr(mp, 'solutions'))"` returns `True`
- [ ] `python test_setup.py` passes all tests
- [ ] Webcam accessible

## 🚨 Common Errors

### "No module named 'mediapipe.python'"
- **Cause**: Using MediaPipe 0.10.31
- **Fix**: `python -m pip install mediapipe==0.10.9`

### "module 'mediapipe' has no attribute 'solutions'"
- **Cause**: Using MediaPipe 0.10.31
- **Fix**: `python -m pip install mediapipe==0.10.9`

### "Could not find a version that satisfies the requirement mediapipe"
- **Cause**: Wrong Python version (3.13+) or 32-bit Python
- **Fix**: Install Python 3.10 or 3.11 (64-bit)
