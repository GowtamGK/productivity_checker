"""
Intervention System - Handles alerts, voice reminders, and nudges.
"""

import time
import threading
from enum import Enum
from typing import Optional, Callable
import pyttsx3
import numpy as np


class InterventionMode(Enum):
    """Intervention modes."""
    SOFT_ALARM = "soft_alarm"
    VOICE_REMINDER = "voice_reminder"
    GENTLE_NUDGE = "gentle_nudge"
    DISABLED = "disabled"


class InterventionSystem:
    """Manages interventions when user is distracted."""
    
    def __init__(self, mode: InterventionMode = InterventionMode.VOICE_REMINDER):
        """
        Initialize intervention system.
        
        Args:
            mode: Intervention mode to use
        """
        self.mode = mode
        self.enabled = True
        self.cooldown_seconds = 30.0
        self.last_intervention_time = 0.0
        
        # Distraction thresholds
        self.distraction_duration_threshold = 15.0  # seconds
        self.focus_score_threshold = 40.0
        
        # State tracking
        self.distraction_start_time = None
        self.intervention_count = 0
        
        # Voice engine (lazy initialization)
        self.voice_engine = None
        self.voice_messages = [
            "Hey, focus on your work.",
            "Phone later. Study now.",
            "Back to the screen, please.",
            "Let's get back on track.",
            "Time to refocus.",
        ]
        
        # Alarm settings
        self.alarm_volume = 0.3
        self.alarm_frequency = 440.0  # Hz
        
    def _get_voice_engine(self):
        """Lazy initialization of TTS engine."""
        if self.voice_engine is None:
            self.voice_engine = pyttsx3.init()
            # Set voice properties
            voices = self.voice_engine.getProperty('voices')
            if voices:
                # Prefer female voice if available (often sounds friendlier)
                for voice in voices:
                    if 'female' in voice.name.lower() or 'zira' in voice.name.lower():
                        self.voice_engine.setProperty('voice', voice.id)
                        break
            self.voice_engine.setProperty('rate', 150)  # Speech rate
            self.voice_engine.setProperty('volume', 0.7)
        return self.voice_engine
    
    def _play_soft_alarm(self):
        """Play a soft alarm sound (using system beep or generated tone)."""
        try:
            import winsound
            # Windows beep
            winsound.Beep(int(self.alarm_frequency), 200)  # 200ms beep
        except:
            # Fallback: print to console
            print("\a")  # ASCII bell
    
    def _play_voice_reminder(self):
        """Play a voice reminder using TTS."""
        if self.mode != InterventionMode.VOICE_REMINDER:
            return
        
        try:
            # Create a new engine instance per thread to avoid threading issues
            import random
            message = random.choice(self.voice_messages)
            
            # Run in thread to avoid blocking
            def speak():
                try:
                    # Create a fresh engine instance for this thread
                    engine = pyttsx3.init()
                    voices = engine.getProperty('voices')
                    if voices:
                        for voice in voices:
                            if 'female' in voice.name.lower() or 'zira' in voice.name.lower():
                                engine.setProperty('voice', voice.id)
                                break
                    engine.setProperty('rate', 150)
                    engine.setProperty('volume', 0.7)
                    engine.say(message)
                    engine.runAndWait()
                    engine.stop()  # Clean up
                except Exception as e:
                    print(f"TTS error in thread: {e}")
            
            thread = threading.Thread(target=speak, daemon=True)
            thread.start()
        except Exception as e:
            print(f"Voice reminder error: {e}")
            # Fallback to alarm
            self._play_soft_alarm()
    
    def _show_gentle_nudge(self, callback: Optional[Callable] = None):
        """Show a gentle visual nudge (handled by UI)."""
        if callback:
            callback()
    
    def should_intervene(self, focus_state: str, focus_score: float, 
                        state_duration: float, is_note_taking: bool) -> bool:
        """
        Determine if intervention should be triggered.
        
        Args:
            focus_state: Current focus state
            focus_score: Current focus score (0-100)
            state_duration: How long in current state (seconds)
            is_note_taking: Whether user is writing notes
            
        Returns:
            True if intervention should be triggered
        """
        if not self.enabled or self.mode == InterventionMode.DISABLED:
            return False
        
        # Don't intervene during note-taking
        if is_note_taking:
            return False
        
        # Check cooldown
        current_time = time.time()
        if current_time - self.last_intervention_time < self.cooldown_seconds:
            return False
        
        # Check if distracted
        if focus_state == "Distracted":
            if self.distraction_start_time is None:
                self.distraction_start_time = current_time
            
            distraction_duration = current_time - self.distraction_start_time
            
            if distraction_duration >= self.distraction_duration_threshold:
                return True
        else:
            self.distraction_start_time = None
        
        # Check focus score
        if focus_score < self.focus_score_threshold and state_duration > 5.0:
            return True
        
        return False
    
    def intervene(self, callback: Optional[Callable] = None):
        """
        Trigger an intervention based on current mode.
        
        Args:
            callback: Optional callback for visual nudges
        """
        if not self.enabled:
            return
        
        current_time = time.time()
        
        # Check cooldown again
        if current_time - self.last_intervention_time < self.cooldown_seconds:
            return
        
        self.last_intervention_time = current_time
        self.intervention_count += 1
        
        if self.mode == InterventionMode.SOFT_ALARM:
            self._play_soft_alarm()
        elif self.mode == InterventionMode.VOICE_REMINDER:
            self._play_voice_reminder()
        elif self.mode == InterventionMode.GENTLE_NUDGE:
            self._show_gentle_nudge(callback)
    
    def set_mode(self, mode: InterventionMode):
        """Change intervention mode."""
        self.mode = mode
    
    def set_cooldown(self, seconds: float):
        """Set cooldown between interventions."""
        self.cooldown_seconds = seconds
    
    def set_enabled(self, enabled: bool):
        """Enable/disable interventions."""
        self.enabled = enabled
    
    def get_intervention_count(self) -> int:
        """Get total number of interventions this session."""
        return self.intervention_count
    
    def reset(self):
        """Reset intervention system."""
        self.last_intervention_time = 0.0
        self.distraction_start_time = None
        self.intervention_count = 0
