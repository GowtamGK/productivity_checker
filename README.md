# 🎥🧠 FocusLens
## A Real-Time Focus & Distraction Coach Using Your Webcam

FocusLens is a privacy-first application that helps you build better focus habits by tracking observable attention signals through your webcam. It acts as a "mirror for your attention" - measuring focus without judging intelligence or emotion.

### ✨ Features

- **Real-Time Attention Tracking**: Monitors face presence, eye gaze, head pose, and blink patterns
- **Smart Focus Detection**: Distinguishes between productive note-taking and phone distractions
- **Gentle Interventions**: Customizable alerts (sound, voice, or visual nudges)
- **Session Analytics**: Detailed diagnostic reports with actionable insights
- **100% Local Processing**: All data stays on your device for complete privacy

### 🚀 Quick Start

#### Prerequisites

- **Python 3.8 or higher** (required for MediaPipe)
- **64-bit Python** (MediaPipe doesn't support 32-bit)
- Webcam access
- Windows/Mac/Linux

> ⚠️ **Important**: If you're using Python 3.7 or 32-bit Python, you'll need to upgrade. Download the latest 64-bit Python from [python.org](https://www.python.org/downloads/).

#### Installation

1. **Upgrade pip** (recommended):
```bash
python -m pip install --upgrade pip
```

2. **Install dependencies**:
```bash
pip install -r requirements.txt
```

3. **Test your setup**:
```bash
python test_setup.py
```

4. **Run the app**:
```bash
streamlit run app.py
```

5. Grant webcam permissions when prompted

### 🎯 How It Works

FocusLens uses MediaPipe Face Mesh to extract facial landmarks and computes attention signals:
- **Face Presence**: Detects if you're at your desk
- **Eye Gaze**: Tracks where you're looking (screen vs. phone)
- **Head Pose**: Monitors head orientation
- **Blink Rate**: Identifies fatigue patterns

The system uses a rolling time window to smooth noise and classify your focus state (Focused/Distracted/Fatigued/Absent).

### 🧠 Smart Note-Taking Detection

**This is a key feature that prevents false alarms!**

FocusLens intelligently distinguishes between:
- ✍️ **Writing notes**: 
  - Long, continuous down-gaze (>15 seconds)
  - Stable head position (low variance)
  - Smooth, sustained pattern
- 📱 **Phone usage**: 
  - Short, repeated glances (2-5 seconds)
  - Frequent micro-movements
  - Irregular gaze switching

**How it works:**
- The system uses duration-based logic: long down-gaze = writing, short bursts = phone
- Head stability analysis: stable head = writing, jittery = phone scrolling
- Blink pattern analysis: normal blinks = writing, irregular = phone

**Result:** No false alarms when you're actually working! The system recognizes productive behavior and doesn't penalize you for taking notes.

### 📊 Diagnostic Reports

After each session, get insights like:
- Focus score breakdown
- Time distribution across states
- Distraction patterns
- Personalized improvement suggestions

### ⚙️ Customization

- Session length (25/50 minutes)
- Intervention mode (Soft Alarm / Voice / Gentle Nudge)
- Sensitivity levels
- Note-taking mode toggle

### 🛠️ Tech Stack

- **Computer Vision**: OpenCV, MediaPipe Face Mesh
- **Processing**: Python, NumPy
- **UI**: Streamlit
- **Voice**: pyttsx3 (Text-to-Speech)

### 🔧 Troubleshooting

#### "Could not find a version that satisfies the requirement mediapipe"

This error means you're using an incompatible Python version or architecture.

**Solution:**
1. Check your Python version:
   ```bash
   python --version
   ```
2. Check if you're using 64-bit:
   ```bash
   python -c "import platform; print(platform.architecture()[0])"
   ```
3. If you see Python 3.7 or "32bit", you need to upgrade:
   - Download Python 3.8+ (64-bit) from [python.org](https://www.python.org/downloads/)
   - Make sure to select the "64-bit" installer
   - Reinstall dependencies after upgrading

#### "Could not access webcam"

- Make sure no other application is using your webcam
- Check webcam permissions in your OS settings
- Try a different camera index: modify `cv2.VideoCapture(0)` to `cv2.VideoCapture(1)` in `app.py`

#### Voice reminders not working

- On Linux, you may need to install `espeak`:
  ```bash
  sudo apt-get install espeak
  ```
- On Windows, TTS should work out of the box
- You can switch to "Soft Alarm" or "Gentle Nudge" mode if TTS doesn't work

### 📝 License

MIT License - Feel free to use and modify!
