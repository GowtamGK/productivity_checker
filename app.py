"""
FocusLens - Main Streamlit Application
Real-Time Focus & Distraction Coach
"""

import streamlit as st
import cv2
import numpy as np
import time
from datetime import datetime, timedelta
import plotly.graph_objects as go
import plotly.express as px

from attention_tracker import AttentionTracker
from focus_engine import FocusEngine, FocusState
from intervention_system import InterventionSystem, InterventionMode
from session_analytics import SessionAnalytics


# Page configuration
st.set_page_config(
    page_title="FocusLens - Focus Coach",
    page_icon="🎥🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        text-align: center;
        margin-bottom: 1rem;
    }
    .focus-score {
        font-size: 4rem;
        font-weight: bold;
        text-align: center;
        padding: 1rem;
    }
    .state-badge {
        display: inline-block;
        padding: 0.5rem 1rem;
        border-radius: 20px;
        font-weight: bold;
        font-size: 1.2rem;
    }
    .focused { background-color: #4CAF50; color: white; }
    .distracted { background-color: #f44336; color: white; }
    .fatigued { background-color: #FF9800; color: white; }
    .absent { background-color: #9E9E9E; color: white; }
    .nudge-animation {
        animation: pulse 1s infinite;
    }
    @keyframes pulse {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.5; }
    }
</style>
""", unsafe_allow_html=True)


# Initialize session state
if 'session_active' not in st.session_state:
    st.session_state.session_active = False
    st.session_state.session_start_time = None
    st.session_state.attention_tracker = None
    st.session_state.focus_engine = None
    st.session_state.intervention_system = None
    st.session_state.analytics = None
    st.session_state.last_frame_time = None
    st.session_state.show_nudge = False
    st.session_state.nudge_timestamp = 0


def initialize_session(session_length_minutes: int, intervention_mode: str, 
                      note_taking_mode: bool, strictness: str):
    """Initialize a new focus session."""
    st.session_state.session_active = True
    st.session_state.session_start_time = time.time()
    st.session_state.session_length = session_length_minutes * 60
    
    # Initialize components
    st.session_state.attention_tracker = AttentionTracker(window_size=150)  # ~5 seconds at 30fps
    st.session_state.focus_engine = FocusEngine(window_seconds=5.0, fps=30)
    st.session_state.focus_engine.set_note_taking_mode(note_taking_mode)
    
    # Set intervention mode
    mode_map = {
        "Soft Alarm": InterventionMode.SOFT_ALARM,
        "Voice Reminder": InterventionMode.VOICE_REMINDER,
        "Gentle Nudge": InterventionMode.GENTLE_NUDGE,
        "Disabled": InterventionMode.DISABLED
    }
    st.session_state.intervention_system = InterventionSystem(mode=mode_map[intervention_mode])
    
    # Adjust strictness
    if strictness == "Relaxed":
        st.session_state.intervention_system.distraction_duration_threshold = 25.0
        st.session_state.intervention_system.focus_score_threshold = 30.0
    elif strictness == "Strict":
        st.session_state.intervention_system.distraction_duration_threshold = 10.0
        st.session_state.intervention_system.focus_score_threshold = 50.0
    
    # Initialize analytics
    st.session_state.analytics = SessionAnalytics()
    st.session_state.analytics.start_session()
    
    st.session_state.last_frame_time = time.time()
    st.session_state.show_nudge = False


def stop_session():
    """Stop the current session."""
    st.session_state.session_active = False
    if st.session_state.analytics:
        st.session_state.analytics.end_session()
    # Clean up camera
    if 'camera' in st.session_state:
        st.session_state.camera.release()
        del st.session_state.camera


def get_state_color(state: str) -> str:
    """Get color for focus state."""
    colors = {
        "Focused": "#4CAF50",
        "Distracted": "#f44336",
        "Fatigued": "#FF9800",
        "Absent": "#9E9E9E"
    }
    return colors.get(state, "#9E9E9E")


def render_diagnostic_report():
    """Render the diagnostic report after session ends."""
    st.markdown("---")
    st.markdown("# 📊 Focus Diagnostic Report")
    
    analytics = st.session_state.analytics
    summary = analytics.get_summary()
    distraction_analysis = analytics.get_distraction_analysis()
    weaknesses = analytics.get_focus_weaknesses()
    suggestions = analytics.get_suggestions()
    
    # Focus Summary Card
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Focus Score", f"{summary['final_score']:.0f} / 100")
    
    with col2:
        duration_min = int(summary['duration'] / 60)
        st.metric("Session Duration", f"{duration_min} min")
    
    with col3:
        st.metric("Interventions", summary['intervention_count'])
    
    # Playful summary message
    score = summary['final_score']
    if score >= 80:
        message = "🎉 Excellent focus! You're a concentration champion!"
    elif score >= 60:
        message = "👍 Pretty solid — but your phone was tempting today 😅"
    elif score >= 40:
        message = "📱 Room for improvement. Distractions got the better of you."
    else:
        message = "🔄 Let's try again. Start with shorter sessions."
    
    st.info(f"**{message}**")
    
    # Time Breakdown
    st.markdown("### ⏱️ Time Breakdown")
    
    state_durations = summary['state_durations']
    total_duration = summary['duration']
    
    if state_durations:
        # Create donut chart
        labels = list(state_durations.keys())
        values = [state_durations[s] / 60 for s in labels]  # Convert to minutes
        colors_list = [get_state_color(s) for s in labels]
        
        fig = go.Figure(data=[go.Pie(
            labels=labels,
            values=values,
            hole=0.4,
            marker_colors=colors_list
        )])
        fig.update_layout(
            title="Time Distribution",
            height=400,
            showlegend=True
        )
        st.plotly_chart(fig, use_container_width=True)
        
        # Timeline visualization
        timeline_df = analytics.get_timeline_data()
        if not timeline_df.empty:
            fig = px.line(
                timeline_df,
                x='time',
                y='score',
                color='state',
                title="Focus Score Over Time",
                labels={'time': 'Time (seconds)', 'score': 'Focus Score'},
                color_discrete_map={
                    'Focused': '#4CAF50',
                    'Distracted': '#f44336',
                    'Fatigued': '#FF9800',
                    'Absent': '#9E9E9E'
                }
            )
            fig.update_layout(height=300)
            st.plotly_chart(fig, width='stretch')
    
    # Distraction Analysis
    st.markdown("### 👀 Distraction Analysis")
    
    if distraction_analysis['total_events'] > 0:
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Distraction Events", distraction_analysis['total_events'])
        with col2:
            st.metric("Avg Duration", f"{distraction_analysis['average_duration']:.1f}s")
        with col3:
            st.metric("Phone-Like Glances", distraction_analysis['phone_like_glances'])
        
        if distraction_analysis['most_common_time']:
            st.info(f"⚠️ You lose focus most often after **{distraction_analysis['most_common_time']} minutes**.")
    else:
        st.success("🎯 No major distractions detected! Great job!")
    
    # Focus Weaknesses
    if weaknesses:
        st.markdown("### 🧩 Focus Weaknesses")
        for weakness in weaknesses:
            st.warning(f"• {weakness}")
    
    # Suggestions
    if suggestions:
        st.markdown("### 🎯 Personalized Suggestions")
        for suggestion in suggestions:
            st.info(f"💡 {suggestion}")
    
    # Playful Ending
    st.markdown("### 🏆 Session Complete")
    if summary['intervention_count'] == 0:
        st.success("**Distraction Boss defeated! 🎮**")
    elif summary['intervention_count'] < 3:
        st.success("**Distraction Boss defeated... almost! 💪**")
    else:
        st.info("**Next session: beat your high score! 📈**")
    
    st.button("🔄 Start New Session", on_click=stop_session, type="primary")


def main():
    """Main application."""
    # Header
    st.markdown('<div class="main-header">🎥🧠 FocusLens</div>', unsafe_allow_html=True)
    st.markdown('<p style="text-align: center; font-size: 1.2rem; color: #666;">A Real-Time Focus & Distraction Coach</p>', unsafe_allow_html=True)
    
    # Sidebar - Session Controls
    with st.sidebar:
        st.header("⚙️ Session Settings")
        
        if not st.session_state.session_active:
            session_length = st.selectbox(
                "Session Length",
                [25, 50, 90],
                index=0,
                format_func=lambda x: f"{x} minutes"
            )
            
            intervention_mode = st.selectbox(
                "Intervention Mode",
                ["Voice Reminder", "Soft Alarm", "Gentle Nudge", "Disabled"]
            )
            
            note_taking_mode = st.checkbox(
                "I write notes by hand",
                value=False,
                help="Reduces false alarms when looking down to write"
            )
            
            strictness = st.select_slider(
                "Sensitivity",
                options=["Relaxed", "Balanced", "Strict"],
                value="Balanced"
            )
            
            if st.button("🚀 Start Session", type="primary", use_container_width=True):
                initialize_session(session_length, intervention_mode, note_taking_mode, strictness)
                st.rerun()
        else:
            st.warning("⚠️ Session Active")
            
            elapsed = time.time() - st.session_state.session_start_time
            remaining = max(0, st.session_state.session_length - elapsed)
            remaining_min = int(remaining / 60)
            remaining_sec = int(remaining % 60)
            
            st.metric("Time Remaining", f"{remaining_min}:{remaining_sec:02d}")
            
            if st.button("⏹️ End Session", type="secondary", use_container_width=True):
                stop_session()
                st.rerun()
    
    # Main content
    if not st.session_state.session_active:
        # Welcome screen
        st.markdown("""
        ### Welcome to FocusLens! 👋
        
        **FocusLens** helps you build better focus habits by tracking your attention through your webcam.
        
        #### How it works:
        1. 📹 **Webcam Tracking**: Monitors your face, eye gaze, and head position
        2. 🧠 **Smart Detection**: Distinguishes between productive work and distractions
        3. 🔔 **Gentle Reminders**: Alerts you when you lose focus (customizable)
        4. 📊 **Insights**: Get detailed reports after each session
        
        #### Privacy First:
        - All processing happens locally on your device
        - No data is sent to any server
        - Your privacy is protected
        
        **Configure your session in the sidebar and click "Start Session" to begin!**
        """)
        
        # Show previous session report if available
        if st.session_state.analytics and st.session_state.analytics.session_end_time:
            render_diagnostic_report()
    else:
        # Active session view
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Webcam feed
            st.markdown("### 📹 Live Feed")
            video_placeholder = st.empty()
            frame_placeholder = st.empty()
        
        with col2:
            # Focus metrics placeholder (will be updated after processing)
            metrics_placeholder = st.empty()
        
        # Process webcam frames using Streamlit's camera input
        # Note: For better performance, consider using streamlit-webrtc
        # For now, we'll use OpenCV with auto-refresh
        
        # Initialize camera if not already done
        if 'camera' not in st.session_state:
            st.session_state.camera = cv2.VideoCapture(0)
            if not st.session_state.camera.isOpened():
                st.error("❌ Could not access webcam. Please check permissions.")
                stop_session()
                st.rerun()
                return
        
        # Process single frame per rerun
        ret, frame = st.session_state.camera.read()
        if not ret:
            st.warning("⚠️ Could not read from webcam. Trying again...")
            time.sleep(0.1)
            st.rerun()
            return
        
        # Flip frame horizontally for mirror effect
        frame = cv2.flip(frame, 1)
        
        # Process frame
        tracker = st.session_state.attention_tracker
        engine = st.session_state.focus_engine
        intervention = st.session_state.intervention_system
        analytics = st.session_state.analytics
        
        signals = tracker.process_frame(frame)
        focus_result = engine.update(signals)
        
        # Check for intervention
        if intervention.should_intervene(
            focus_result['state'].value,
            focus_result['score'],
            focus_result['state_duration'],
            focus_result['is_note_taking']
        ):
            intervention.intervene()
            analytics.record_intervention()
            if intervention.mode == InterventionMode.GENTLE_NUDGE:
                st.session_state.show_nudge = True
                st.session_state.nudge_timestamp = time.time()
        
        # Record analytics
        analytics.record_frame(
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
        
        # Draw debug info (face detection status)
        face_status = "Face: YES" if signals.get('face_present', False) else "Face: NO"
        face_color = (0, 255, 0) if signals.get('face_present', False) else (0, 0, 255)
        cv2.putText(frame, face_status, (10, 110), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, face_color, 2)
        
        # Draw gaze direction
        gaze_text = f"Gaze: {signals.get('gaze_direction', 'unknown')}"
        cv2.putText(frame, gaze_text, (10, 140), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Draw head away status
        if signals.get('head_away', False):
            cv2.putText(frame, "Head Away!", (10, 170), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        # Draw note-taking indicator
        if focus_result['is_note_taking']:
            cv2.putText(frame, "Writing Notes", (10, 200), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        
        # Convert to RGB for Streamlit
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Show nudge animation
        if st.session_state.show_nudge:
            if time.time() - st.session_state.nudge_timestamp < 2.0:
                # Add pulsing effect
                overlay = frame_rgb.copy()
                cv2.rectangle(overlay, (0, 0), (w, h), (255, 200, 0), -1)
                frame_rgb = cv2.addWeighted(frame_rgb, 0.7, overlay, 0.3, 0)
            else:
                st.session_state.show_nudge = False
        
        # Display frame
        video_placeholder.image(frame_rgb, channels="RGB", width='stretch')
        
        # Update metrics
        with metrics_placeholder.container():
            st.markdown("### 📊 Live Metrics")
            
            score = focus_result['score']
            state = focus_result['state'].value
            
            # Focus score display
            score_color = "#4CAF50" if score >= 70 else "#FF9800" if score >= 40 else "#f44336"
            st.markdown(
                f'<div class="focus-score" style="color: {score_color};">{score:.0f}</div>',
                unsafe_allow_html=True
            )
            
            # State badge
            state_class = state.lower()
            st.markdown(
                f'<div class="state-badge {state_class}">{state}</div>',
                unsafe_allow_html=True
            )
            
            # Additional metrics
            if analytics:
                summary = analytics.get_summary()
                st.metric("Avg Score", f"{summary.get('average_score', 0):.0f}")
                st.metric("Interventions", summary.get('intervention_count', 0))
                
                # Show note-taking indicator
                if focus_result['is_note_taking']:
                    st.info("✍️ Writing notes detected")
        
        # Check session time
        elapsed = time.time() - st.session_state.session_start_time
        if elapsed >= st.session_state.session_length:
            if 'camera' in st.session_state:
                st.session_state.camera.release()
                del st.session_state.camera
            stop_session()
            st.rerun()
            return
        
        # Auto-refresh for continuous video
        # NOTE: Streamlit reruns the entire script on each st.rerun(), which causes flickering.
        # Reduced to 10 FPS (0.1s) to minimize flicker while maintaining responsiveness.
        # For smoother video, consider using streamlit-webrtc or a different framework.
        time.sleep(0.1)  # ~10 FPS - smoother, less flickering than 30 FPS
        st.rerun()
    
    # Show diagnostic report if session just ended
    if (not st.session_state.session_active and 
        st.session_state.analytics and 
        st.session_state.analytics.session_end_time):
        render_diagnostic_report()


if __name__ == "__main__":
    main()
