"""
Focus State Engine - Classifies attention state and computes focus scores.
"""

import time
from collections import deque
from typing import Dict, List, Optional
from enum import Enum


class FocusState(Enum):
    """Focus state classifications."""
    FOCUSED = "Focused"
    DISTRACTED = "Distracted"
    FATIGUED = "Fatigued"
    ABSENT = "Absent"


class FocusEngine:
    """Manages focus state classification and scoring."""
    
    def __init__(self, window_seconds: float = 5.0, fps: int = 30):
        """
        Initialize the focus engine.
        
        Args:
            window_seconds: Size of rolling time window in seconds
            fps: Expected frames per second
        """
        self.window_size = int(window_seconds * fps)
        self.window_seconds = window_seconds
        
        # Rolling window of signals
        self.signal_history = deque(maxlen=self.window_size)
        
        # State thresholds
        self.distraction_threshold = 0.6  # 60% of window must be distracted (more lenient)
        self.fatigue_threshold = 25.0  # blinks per minute
        self.eyes_closed_threshold = 2.0  # seconds
        
        # Note-taking detection thresholds
        self.note_writing_min_duration = 15.0  # seconds
        self.note_writing_max_duration = 120.0  # seconds
        self.phone_glance_max_duration = 5.0  # seconds
        self.head_stability_threshold = 0.5  # variance threshold
        
        # Current state - start as FOCUSED to avoid initial "Distracted" state
        self.current_state = FocusState.FOCUSED
        self.current_score = 100.0
        self.note_taking_mode = False
        self.state_start_time = time.time()  # Initialize state start time
        
        # Frame counters for state transitions (like proctoring systems)
        self.focused_frames = 3  # Start with 3 to begin in FOCUSED state
        self.distracted_frames = 0
        self.focused_threshold = 2  # Need 2 consecutive focused frames to return to focused (faster recovery)
        self.distracted_threshold = 10  # Need 10 consecutive distracted frames to mark as distracted (very lenient)
        self._debug_frame_count = 0
        
    def update(self, signals: Dict) -> Dict:
        """
        Update focus state based on new signals.
        
        Args:
            signals: Dictionary of attention signals from AttentionTracker
            
        Returns:
            Dictionary with:
            - state: FocusState
            - score: float (0-100)
            - is_note_taking: bool
            - state_duration: float (seconds in current state)
        """
        current_time = time.time()
        self.signal_history.append({
            'time': current_time,
            'signals': signals.copy()
        })
        
        # Analyze window
        if len(self.signal_history) < 3:
            # Not enough data yet
            return {
                'state': FocusState.FOCUSED,
                'score': 100.0,
                'is_note_taking': False,
                'state_duration': 0.0
            }
        
        # Check for note-taking first (overrides distraction)
        is_note_taking = self._detect_note_taking(signals)
        
        # Classify state
        state = self._classify_state(signals, is_note_taking)
        
        # Calculate focus score
        score = self._calculate_focus_score(signals, is_note_taking)
        
        # Update current state and reset counters if state changed
        if state != self.current_state:
            self.state_start_time = current_time
            # Reset counters when state changes for clean transitions
            if state == FocusState.FOCUSED:
                self.focused_frames = self.focused_threshold  # Set to threshold to maintain state
            elif state == FocusState.DISTRACTED:
                self.distracted_frames = self.distracted_threshold  # Set to threshold to maintain state
        
        self.current_state = state
        self.current_score = score
        
        state_duration = current_time - getattr(self, 'state_start_time', current_time)
        
        return {
            'state': state,
            'score': score,
            'is_note_taking': is_note_taking,
            'state_duration': state_duration
        }
    
    def _detect_note_taking(self, signals: Dict) -> bool:
        """
        Detect if user is writing notes (vs. using phone).
        
        Logic:
        - Long continuous down-gaze (> 15s) = writing
        - Short repeated down-gaze (< 5s) = phone
        - Stable head position = writing
        - Unstable head = phone scrolling
        """
        down_gaze_duration = signals.get('down_gaze_duration', 0.0)
        head_stability = signals.get('head_stability', 1.0)
        gaze_direction = signals.get('gaze_direction', 'center')
        
        # Check if currently looking down
        if gaze_direction != 'down':
            return False
        
        # Long continuous down-gaze with stable head = note-taking
        if (down_gaze_duration >= self.note_writing_min_duration and 
            down_gaze_duration <= self.note_writing_max_duration and
            head_stability < self.head_stability_threshold):
            return True
        
        # Short down-gaze = likely phone
        if down_gaze_duration < self.phone_glance_max_duration:
            return False
        
        # Medium duration with stable head = probably writing
        if (down_gaze_duration >= self.phone_glance_max_duration and
            head_stability < self.head_stability_threshold):
            return True
        
        return False
    
    def _classify_state(self, signals: Dict, is_note_taking: bool) -> FocusState:
        """
        Classify current focus state using frame counters (like proctoring systems).
        Uses consecutive frame counting for smooth state transitions.
        """
        face_present = signals.get('face_present', False)
        gaze_direction = signals.get('gaze_direction', 'center')
        head_away = signals.get('head_away', False)
        eyes_closed = signals.get('eyes_closed', False)
        eyes_closed_duration = signals.get('eyes_closed_duration', 0.0)
        blink_rate = signals.get('blink_rate', 0.0)
        face_absence_duration = signals.get('face_absence_duration', 0.0)
        
        # Check absence first (only if face is actually not present)
        if not face_present:
            # Only mark as absent if face has been missing for more than 2 seconds
            if face_absence_duration > 2.0:
                self.focused_frames = 0
                self.distracted_frames = 0
                return FocusState.ABSENT
            # If just disappeared, might be a brief detection glitch - don't immediately mark absent
        
        # Check fatigue
        if (eyes_closed_duration > self.eyes_closed_threshold or 
            blink_rate > self.fatigue_threshold):
            self.focused_frames = 0
            self.distracted_frames = 0
            return FocusState.FATIGUED
        
        # Check distraction (but not if note-taking)
        if is_note_taking:
            self.focused_frames += 1
            self.distracted_frames = 0
            return FocusState.FOCUSED  # Note-taking is considered focused
        
        # Determine if CURRENT frame shows focused state
        # Check both gaze AND head position (head_away is critical!)
        current_gaze_center = (gaze_direction in ['center', 'up'])
        current_head_centered = not head_away  # IMPORTANT: Track head_away!
        current_focused = current_gaze_center and current_head_centered and face_present
        
        # Debug: Log state classification details (every 30 frames)
        if not hasattr(self, '_debug_frame_count'):
            self._debug_frame_count = 0
        self._debug_frame_count += 1
        
        if self._debug_frame_count % 30 == 0:
            print(f"[FOCUS] Gaze={gaze_direction}, HeadAway={head_away}, HeadCentered={current_head_centered}, "
                  f"Face={'YES' if face_present else 'NO'}, CurrentFocused={current_focused} | "
                  f"Counters: Focused={self.focused_frames}/{self.focused_threshold}, "
                  f"Distracted={self.distracted_frames}/{self.distracted_threshold} | "
                  f"CurrentState={self.current_state.value}")
        
        # Use frame counters for state transitions (like proctoring systems)
        new_state = self.current_state
        if current_focused:
            # Current frame is focused - increment focused counter, reset distracted counter
            self.focused_frames += 1
            self.distracted_frames = 0
            
            # Quick recovery: if we have enough consecutive focused frames, return FOCUSED
            if self.focused_frames >= self.focused_threshold:
                new_state = FocusState.FOCUSED
            # If we were distracted but now getting focused frames, transition VERY quickly (1 frame)
            elif self.current_state == FocusState.DISTRACTED and self.focused_frames >= 1:
                new_state = FocusState.FOCUSED
        else:
            # Current frame is distracted - increment distracted counter, reset focused counter
            self.distracted_frames += 1
            self.focused_frames = 0
            
            # Mark as distracted if we have enough consecutive distracted frames
            if self.distracted_frames >= self.distracted_threshold:
                new_state = FocusState.DISTRACTED
        
        # Debug state transitions
        if new_state != self.current_state and self._debug_frame_count % 1 == 0:
            print(f"[STATE TRANSITION] {self.current_state.value} → {new_state.value} | "
                  f"Reason: FocusedFrames={self.focused_frames}, DistractedFrames={self.distracted_frames}")
        
        # If counters haven't reached thresholds, maintain current state
        # This prevents flickering between states
        return new_state
    
    def _calculate_focus_score(self, signals: Dict, is_note_taking: bool) -> float:
        """
        Calculate focus score (0-100).
        
        Formula:
        - Base: 100
        - Face absent: -50
        - Gaze off-screen: -20 per second (capped)
        - Head away: -15 per second (capped)
        - Eyes closed: -10 per second (capped)
        - High blink rate: -5 per excess blink
        """
        score = 100.0
        
        face_present = signals.get('face_present', False)
        gaze_direction = signals.get('gaze_direction', 'center')
        head_away = signals.get('head_away', False)
        eyes_closed_duration = signals.get('eyes_closed_duration', 0.0)
        blink_rate = signals.get('blink_rate', 0.0)
        face_absence_duration = signals.get('face_absence_duration', 0.0)
        
        # Face absent penalty (only if face is actually absent)
        if not face_present:
            score -= 50.0
            # Additional penalty for long absence
            if face_absence_duration > 0:
                score -= min(face_absence_duration * 5, 30)  # Max additional -30
        
        # Note-taking: don't penalize
        if is_note_taking:
            return max(score, 80.0)  # Keep score high for note-taking
        
        # Gaze off-screen penalty
        if gaze_direction not in ['center', 'up']:
            # Use recent history to estimate duration
            off_screen_duration = 0.0
            for entry in list(self.signal_history)[-10:]:  # Last 10 frames
                if entry['signals'].get('gaze_direction', 'center') not in ['center', 'up']:
                    off_screen_duration += 1.0 / 30.0  # Assume 30 fps
            
            score -= min(off_screen_duration * 20, 40)
        
        # Head away penalty
        if head_away:
            score -= 15.0
        
        # Eyes closed penalty
        if eyes_closed_duration > 0:
            score -= min(eyes_closed_duration * 10, 30)
        
        # Blink rate penalty (only if excessive)
        if blink_rate > 20.0:  # Normal is ~15-20 blinks/min
            excess_blinks = blink_rate - 20.0
            score -= min(excess_blinks * 0.5, 20)
        
        return max(0.0, min(100.0, score))
    
    def set_note_taking_mode(self, enabled: bool):
        """Enable/disable note-taking mode (user setting)."""
        self.note_taking_mode = enabled
    
    def get_current_state(self) -> Dict:
        """Get current focus state and score."""
        return {
            'state': self.current_state,
            'score': self.current_score
        }
    
    def reset(self):
        """Reset the focus engine."""
        self.signal_history.clear()
        self.current_state = FocusState.FOCUSED
        self.current_score = 100.0
        self.state_start_time = time.time()
        self.focused_frames = 3
        self.distracted_frames = 0
        self.window.clear()
        self._debug_frame_count = 0
        print("[FOCUS ENGINE] Reset - Starting in FOCUSED state")
