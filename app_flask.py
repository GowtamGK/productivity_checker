"""
FocusLens - Flask Application with WebSocket Support
Real-Time Focus & Distraction Coach with smooth video streaming
"""

from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
import cv2
import numpy as np
import time
import base64
import threading
from datetime import datetime

from attention_tracker import AttentionTracker
from focus_engine import FocusEngine, FocusState
from intervention_system import InterventionSystem, InterventionMode
from session_analytics import SessionAnalytics

app = Flask(__name__)
app.config['SECRET_KEY'] = 'focuslens-secret-key-change-in-production'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Global state
sessions = {}  # session_id -> session_data


class SessionData:
    """Holds session state for a client."""
    def __init__(self, session_id):
        self.session_id = session_id
        self.active = False
        self.camera = None
        self.attention_tracker = None
        self.focus_engine = None
        self.intervention_system = None
        self.analytics = None
        self.session_start_time = None
        self.session_length = 0
        self.processing_thread = None
        self.stop_processing = False
        self.note_taking_mode = False
        self.strictness = "Balanced"


@app.route('/')
def index():
    """Serve the main page."""
    return render_template('index.html')


@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    session_id = request.sid
    sessions[session_id] = SessionData(session_id)
    print(f"Client connected: {session_id}")
    emit('connected', {'session_id': session_id})


@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    session_id = request.sid
    if session_id in sessions:
        session = sessions[session_id]
        stop_session(session)
        del sessions[session_id]
    print(f"Client disconnected: {session_id}")


@socketio.on('start_session')
def handle_start_session(data):
    """Start a new focus session."""
    session_id = request.sid
    print(f"Received start_session request from {session_id}")
    print(f"Data: {data}")
    
    if session_id not in sessions:
        error_msg = 'Session not found. Please refresh the page.'
        print(f"ERROR: {error_msg}")
        emit('error', {'message': error_msg})
        return
    
    session = sessions[session_id]
    
    if session.active:
        error_msg = 'Session is already active. Please stop the current session first.'
        print(f"ERROR: {error_msg}")
        emit('error', {'message': error_msg})
        return
    
    # Extract parameters
    session_length_minutes = data.get('session_length', 25)
    intervention_mode_str = data.get('intervention_mode', 'Voice Reminder')
    note_taking_mode = data.get('note_taking_mode', False)
    strictness = data.get('strictness', 'Balanced')
    
    # Initialize session
    session.active = True
    session.session_start_time = time.time()
    session.session_length = session_length_minutes * 60
    session.note_taking_mode = note_taking_mode
    session.strictness = strictness
    
    # Initialize components
    session.attention_tracker = AttentionTracker(window_size=150)
    session.focus_engine = FocusEngine(window_seconds=5.0, fps=30)
    session.focus_engine.set_note_taking_mode(note_taking_mode)
    
    # Set intervention mode
    mode_map = {
        "Soft Alarm": InterventionMode.SOFT_ALARM,
        "Voice Reminder": InterventionMode.VOICE_REMINDER,
        "Gentle Nudge": InterventionMode.GENTLE_NUDGE,
        "Disabled": InterventionMode.DISABLED
    }
    session.intervention_system = InterventionSystem(mode=mode_map.get(intervention_mode_str, InterventionMode.VOICE_REMINDER))
    
    # Adjust strictness
    if strictness == "Relaxed":
        session.intervention_system.distraction_duration_threshold = 25.0
        session.intervention_system.focus_score_threshold = 30.0
    elif strictness == "Strict":
        session.intervention_system.distraction_duration_threshold = 10.0
        session.intervention_system.focus_score_threshold = 50.0
    
    # Initialize analytics
    session.analytics = SessionAnalytics()
    session.analytics.start_session()
    
    # Initialize camera
    print(f"Attempting to open camera for session {session_id}")
    session.camera = cv2.VideoCapture(0)
    
    # Try to set camera properties for better compatibility
    session.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    session.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    if not session.camera.isOpened():
        error_msg = 'Could not access webcam. Please check:\n1. Webcam is connected\n2. No other app is using the webcam\n3. Browser permissions are granted'
        print(f"ERROR: {error_msg}")
        emit('error', {'message': error_msg})
        session.active = False
        return
    
    print(f"Camera opened successfully for session {session_id}")
    
    # Start processing thread
    session.stop_processing = False
    session.processing_thread = threading.Thread(
        target=process_video_frames,
        args=(session,),
        daemon=True
    )
    session.processing_thread.start()
    
    print(f"Session {session_id} started successfully")
    emit('session_started', {'message': 'Session started successfully'})


@socketio.on('stop_session')
def handle_stop_session():
    """Stop the current session."""
    session_id = request.sid
    if session_id in sessions:
        session = sessions[session_id]
        stop_session(session)
        
        # Generate comprehensive summary
        summary = session.analytics.get_summary()
        distraction_analysis = session.analytics.get_distraction_analysis()
        weaknesses = session.analytics.get_focus_weaknesses()
        suggestions = session.analytics.get_suggestions()
        
        # Get timeline data for charts
        timeline_df = session.analytics.get_timeline_data()
        timeline_data = []
        if not timeline_df.empty:
            # Sample every 10th point for performance (or use time-based sampling)
            sample_rate = max(1, len(timeline_df) // 200)  # Max 200 points
            for idx, row in timeline_df.iloc[::sample_rate].iterrows():
                timeline_data.append({
                    'time': round(row['time'] / 60, 1),  # Convert to minutes
                    'score': round(row['score'], 1),
                    'state': row['state']
                })
        
        emit('session_stopped', {
            'message': 'Session stopped',
            'summary': summary,
            'distraction_analysis': distraction_analysis,
            'weaknesses': weaknesses,
            'suggestions': suggestions,
            'timeline': timeline_data
        })


def stop_session(session: SessionData):
    """Stop a session and clean up resources."""
    session.active = False
    session.stop_processing = True
    
    if session.camera:
        session.camera.release()
        session.camera = None
    
    if session.analytics:
        session.analytics.end_session()
    
    if session.processing_thread and session.processing_thread.is_alive():
        session.processing_thread.join(timeout=2.0)


def process_video_frames(session: SessionData):
    """Process video frames and send updates via WebSocket."""
    fps_target = 10  # 10 FPS for smooth but not too resource-intensive
    frame_time = 1.0 / fps_target
    
    while session.active and not session.stop_processing:
        if not session.camera or not session.camera.isOpened():
            break
        
        frame_start = time.time()
        
        # Capture frame
        ret, frame = session.camera.read()
        if not ret:
            time.sleep(0.1)
            continue
        
        # Flip for mirror effect
        frame = cv2.flip(frame, 1)
        
        # Process frame
        signals = session.attention_tracker.process_frame(frame)
        focus_result = session.focus_engine.update(signals)
        
        # Debug output every 30 frames (~1 second at 30fps)
        if not hasattr(session, '_debug_frame_count'):
            session._debug_frame_count = 0
        session._debug_frame_count += 1
        
        if session._debug_frame_count % 30 == 0:
            state = focus_result['state'].value
            score = focus_result['score']
            head_angle = signals.get('head_angle', (0, 0, 0))
            yaw, pitch, roll = head_angle
            print(f"[SESSION] State: {state} | Score: {score:.0f} | "
                  f"Yaw: {yaw:.1f}° | Pitch: {pitch:.1f}° | "
                  f"Gaze: {signals.get('gaze_direction', 'unknown')} | "
                  f"Head Away: {signals.get('head_away', False)} | "
                  f"Face: {'YES' if signals.get('face_present', False) else 'NO'}")
        
        # Check for intervention
        if session.intervention_system.should_intervene(
            focus_result['state'].value,
            focus_result['score'],
            focus_result['state_duration'],
            focus_result['is_note_taking']
        ):
            session.intervention_system.intervene()
            session.analytics.record_intervention()
            socketio.emit('intervention', {
                'mode': session.intervention_system.mode.value
            }, room=session.session_id)
        
        # Record analytics
        session.analytics.record_frame(
            focus_result['state'].value,
            focus_result['score'],
            signals,
            focus_result['is_note_taking']
        )
        
        # Draw overlay on frame
        h, w = frame.shape[:2]
        
        # Draw state indicator
        state_text = focus_result['state'].value
        state_color = (0, 255, 0) if state_text == "Focused" else (0, 0, 255) if state_text == "Distracted" else (0, 165, 255) if state_text == "Fatigued" else (128, 128, 128)
        cv2.putText(frame, state_text, (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, state_color, 2)
        
        # Draw score
        score_text = f"Score: {focus_result['score']:.0f}"
        score_color = (0, 255, 0) if focus_result['score'] >= 70 else (0, 165, 255) if focus_result['score'] >= 40 else (0, 0, 255)
        cv2.putText(frame, score_text, (10, 70), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, score_color, 2)
        
        # Draw debug info
        face_status = "Face: YES" if signals.get('face_present', False) else "Face: NO"
        face_color = (0, 255, 0) if signals.get('face_present', False) else (0, 0, 255)
        cv2.putText(frame, face_status, (10, 110), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, face_color, 2)
        
        gaze_text = f"Gaze: {signals.get('gaze_direction', 'unknown')}"
        cv2.putText(frame, gaze_text, (10, 140), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Show head angles for debugging (normalized after calibration)
        head_angle = signals.get('head_angle', (0, 0, 0))
        yaw, pitch, roll = head_angle
        angle_text = f"Yaw: {yaw:.1f} Pitch: {pitch:.1f}"
        cv2.putText(frame, angle_text, (10, 170), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        
        # Show calibration status
        if hasattr(session.attention_tracker, 'head_pose_calibrated'):
            if not session.attention_tracker.head_pose_calibrated:
                cv2.putText(frame, "Calibrating...", (10, 190), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1)
        
        if signals.get('head_away', False):
            cv2.putText(frame, "Head Away!", (10, 190), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        if focus_result['is_note_taking']:
            cv2.putText(frame, "Writing Notes", (10, 200), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        
        # Convert to RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Encode frame as JPEG
        _, buffer = cv2.imencode('.jpg', frame_rgb, [cv2.IMWRITE_JPEG_QUALITY, 85])
        frame_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # Calculate time remaining
        elapsed = time.time() - session.session_start_time
        remaining = max(0, session.session_length - elapsed)
        
        # Send frame and metrics
        socketio.emit('frame_update', {
            'frame': f'data:image/jpeg;base64,{frame_base64}',
            'state': focus_result['state'].value,
            'score': round(focus_result['score']),
            'gaze_direction': signals.get('gaze_direction', 'unknown'),
            'face_present': signals.get('face_present', False),
            'head_away': signals.get('head_away', False),
            'is_note_taking': focus_result['is_note_taking'],
            'time_remaining': int(remaining),
            'avg_score': round(session.analytics.get_summary().get('average_score', 0)),
            'interventions': session.analytics.get_summary().get('intervention_count', 0)
        }, room=session.session_id)
        
        # Check if session time is up
        if elapsed >= session.session_length:
            stop_session(session)
            
            # Generate comprehensive summary
            summary = session.analytics.get_summary()
            distraction_analysis = session.analytics.get_distraction_analysis()
            weaknesses = session.analytics.get_focus_weaknesses()
            suggestions = session.analytics.get_suggestions()
            
            # Get timeline data for charts
            timeline_df = session.analytics.get_timeline_data()
            timeline_data = []
            if not timeline_df.empty:
                # Sample every 10th point for performance (or use time-based sampling)
                sample_rate = max(1, len(timeline_df) // 200)  # Max 200 points
                for idx, row in timeline_df.iloc[::sample_rate].iterrows():
                    timeline_data.append({
                        'time': round(row['time'] / 60, 1),  # Convert to minutes
                        'score': round(row['score'], 1),
                        'state': row['state']
                    })
            
            socketio.emit('session_stopped', {
                'message': 'Session completed',
                'summary': summary,
                'distraction_analysis': distraction_analysis,
                'weaknesses': weaknesses,
                'suggestions': suggestions,
                'timeline': timeline_data
            }, room=session.session_id)
            break
        
        # Maintain target FPS
        elapsed_frame = time.time() - frame_start
        sleep_time = max(0, frame_time - elapsed_frame)
        if sleep_time > 0:
            time.sleep(sleep_time)


if __name__ == '__main__':
    print("Starting FocusLens Flask server...")
    print("Open http://localhost:5000 in your browser")
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)
