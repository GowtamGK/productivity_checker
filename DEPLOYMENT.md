# FocusLens Deployment Guide

## Quick Start (Flask Version - Recommended)

The Flask version provides smooth real-time video streaming without page refreshes.

### Local Development

1. **Install dependencies:**
   ```bash
   py -3.10 -m pip install -r requirements.txt
   ```

2. **Run the Flask server:**
   ```bash
   py -3.10 app_flask.py
   ```

3. **Open in browser:**
   - Navigate to `http://localhost:5000`
   - The app will automatically connect via WebSocket

### Deployment Options

#### Option 1: Railway (Recommended - Easiest)

1. **Create account:** Go to [railway.app](https://railway.app)
2. **New Project:** Click "New Project" → "Deploy from GitHub repo"
3. **Select repository:** Choose your FocusLens repository
4. **Configure:**
   - **Start Command:** `python app_flask.py`
   - **Port:** Railway auto-detects (Flask uses 5000)
5. **Deploy:** Railway will automatically deploy

**Note:** Railway provides free tier with 500 hours/month. Perfect for personal projects.

#### Option 2: Render

1. **Create account:** Go to [render.com](https://render.com)
2. **New Web Service:** Connect your GitHub repo
3. **Settings:**
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python app_flask.py`
   - **Environment:** Python 3.10
4. **Deploy:** Render handles the rest

**Note:** Free tier available, but services spin down after inactivity.

#### Option 3: Heroku

1. **Install Heroku CLI:** [heroku.com](https://devcenter.heroku.com/articles/heroku-cli)
2. **Create Procfile:**
   ```
   web: python app_flask.py
   ```
3. **Deploy:**
   ```bash
   heroku create your-app-name
   git push heroku main
   ```

#### Option 4: DigitalOcean App Platform

1. **Create account:** [digitalocean.com](https://www.digitalocean.com)
2. **New App:** Connect GitHub repository
3. **Configure:**
   - **Type:** Web Service
   - **Run Command:** `python app_flask.py`
   - **Environment:** Python 3.10
4. **Deploy:** DigitalOcean handles deployment

### Important Notes for Deployment

1. **Webcam Access:**
   - **Local:** Works automatically
   - **Cloud:** Most cloud platforms don't have webcam access
   - **Solution:** FocusLens is designed for local use. For cloud deployment, you'd need to stream video from client to server.

2. **WebSocket Support:**
   - All recommended platforms support WebSockets
   - Flask-SocketIO uses long-polling as fallback if WebSockets aren't available

3. **Environment Variables:**
   - For production, set `SECRET_KEY` in environment:
     ```bash
     export SECRET_KEY="your-secret-key-here"
     ```

4. **Port Configuration:**
   - Flask defaults to port 5000
   - Most platforms auto-detect and configure ports
   - If needed, modify `app_flask.py`:
     ```python
     socketio.run(app, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
     ```

### Comparison: Flask vs Streamlit

| Feature | Flask (WebSocket) | Streamlit |
|---------|------------------|-----------|
| Video Smoothness | ✅ Smooth, no flicker | ❌ Flickers (page refresh) |
| Real-time Updates | ✅ WebSocket (instant) | ❌ Rerun (slow) |
| Deployment | ✅ Easy (standard Flask) | ⚠️ Streamlit Cloud only |
| Scalability | ✅ Better | ⚠️ Limited |
| Customization | ✅ Full control | ⚠️ Limited |

**Recommendation:** Use Flask version for production deployment.

### Troubleshooting

**Issue:** WebSocket connection fails
- **Solution:** Check firewall settings. WebSockets use port 5000 (or configured port)

**Issue:** Video not showing
- **Solution:** Ensure webcam permissions are granted in browser

**Issue:** "Module not found" errors
- **Solution:** Ensure Python 3.10 is used and all dependencies are installed

**Issue:** Deployment fails
- **Solution:** Check build logs. Ensure `requirements.txt` includes all dependencies.

### Local vs Cloud

**Local Deployment (Recommended):**
- ✅ Full webcam access
- ✅ No latency
- ✅ Privacy (all processing local)
- ✅ Free

**Cloud Deployment:**
- ⚠️ No direct webcam access (would need client-side streaming)
- ⚠️ Latency for video processing
- ⚠️ Privacy concerns (video sent to server)
- ⚠️ Costs money (after free tier)

**Best Practice:** Run FocusLens locally for the best experience. Cloud deployment is possible but requires additional architecture for video streaming.
