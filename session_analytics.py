"""
Session Analytics - Tracks and analyzes focus data for diagnostic reports.
"""

import time
from typing import Dict, List, Optional
from collections import defaultdict
import pandas as pd
import numpy as np


class SessionAnalytics:
    """Tracks session data and generates diagnostic reports."""
    
    def __init__(self):
        """Initialize session analytics."""
        self.session_start_time = None
        self.session_end_time = None
        self.session_duration = 0.0
        
        # Time series data
        self.timeline = []  # List of (timestamp, state, score, signals)
        
        # Aggregated statistics
        self.state_durations = defaultdict(float)  # state -> seconds
        self.focus_scores = []  # List of scores over time
        self.intervention_times = []  # Timestamps of interventions
        
        # Pattern detection
        self.distraction_events = []  # List of distraction periods
        self.fatigue_events = []  # List of fatigue periods
        self.note_taking_periods = []  # List of note-taking periods
        
        # Peak moments
        self.peak_focus_time = None
        self.peak_focus_score = 0.0
        self.worst_distraction_time = None
        self.worst_distraction_score = 100.0
        
    def start_session(self):
        """Start a new session."""
        self.session_start_time = time.time()
        self.timeline.clear()
        self.state_durations.clear()
        self.focus_scores.clear()
        self.intervention_times.clear()
        self.distraction_events.clear()
        self.fatigue_events.clear()
        self.note_taking_periods.clear()
        self.peak_focus_time = None
        self.peak_focus_score = 0.0
        self.worst_distraction_time = None
        self.worst_distraction_score = 100.0
        self.current_state_start = None
        self.last_state = None
    
    def record_frame(self, state: str, score: float, signals: Dict, 
                    is_note_taking: bool = False):
        """
        Record a frame of data.
        
        Args:
            state: Current focus state
            score: Current focus score
            signals: Attention signals
            is_note_taking: Whether user is writing notes
        """
        current_time = time.time()
        relative_time = current_time - self.session_start_time if self.session_start_time else 0.0
        
        # Record timeline entry
        self.timeline.append({
            'timestamp': current_time,
            'relative_time': relative_time,
            'state': state,
            'score': score,
            'signals': signals.copy(),
            'is_note_taking': is_note_taking
        })
        
        # Track state changes
        if state != self.last_state:
            if self.last_state and self.current_state_start:
                # Record duration of previous state
                duration = current_time - self.current_state_start
                self.state_durations[self.last_state] += duration
                
                # Track state-specific events
                if self.last_state == "Distracted":
                    self.distraction_events.append({
                        'start': self.current_state_start,
                        'end': current_time,
                        'duration': duration
                    })
                elif self.last_state == "Fatigued":
                    self.fatigue_events.append({
                        'start': self.current_state_start,
                        'end': current_time,
                        'duration': duration
                    })
            
            self.current_state_start = current_time
            self.last_state = state
        
        # Track note-taking periods
        if is_note_taking:
            if not self.note_taking_periods or self.note_taking_periods[-1]['end'] < current_time - 1.0:
                # New note-taking period
                self.note_taking_periods.append({
                    'start': current_time,
                    'end': current_time
                })
            else:
                # Extend current period
                self.note_taking_periods[-1]['end'] = current_time
        
        # Track focus scores
        self.focus_scores.append(score)
        
        # Track peaks
        if score > self.peak_focus_score:
            self.peak_focus_score = score
            self.peak_focus_time = relative_time
        
        if score < self.worst_distraction_score:
            self.worst_distraction_score = score
            self.worst_distraction_time = relative_time
    
    def record_intervention(self):
        """Record an intervention event."""
        current_time = time.time()
        relative_time = current_time - self.session_start_time if self.session_start_time else 0.0
        self.intervention_times.append(relative_time)
    
    def end_session(self):
        """End the session and finalize statistics."""
        if self.session_start_time:
            self.session_end_time = time.time()
            self.session_duration = self.session_end_time - self.session_start_time
            
            # Finalize last state duration
            if self.last_state and self.current_state_start:
                duration = self.session_end_time - self.current_state_start
                self.state_durations[self.last_state] += duration
    
    def get_summary(self) -> Dict:
        """Get session summary statistics."""
        if not self.session_start_time:
            return {}
        
        total_duration = self.session_duration or (time.time() - self.session_start_time)
        
        # Calculate percentages
        state_percentages = {}
        for state, duration in self.state_durations.items():
            state_percentages[state] = (duration / total_duration * 100) if total_duration > 0 else 0
        
        # Average focus score
        avg_score = np.mean(self.focus_scores) if self.focus_scores else 0.0
        
        # Final score (average of last 10% of session)
        final_scores = self.focus_scores[-int(len(self.focus_scores) * 0.1):] if self.focus_scores else []
        final_score = np.mean(final_scores) if final_scores else avg_score
        
        return {
            'duration': total_duration,
            'average_score': avg_score,
            'final_score': final_score,
            'peak_score': self.peak_focus_score,
            'peak_time': self.peak_focus_time,
            'worst_score': self.worst_distraction_score,
            'worst_time': self.worst_distraction_time,
            'state_durations': dict(self.state_durations),
            'state_percentages': state_percentages,
            'intervention_count': len(self.intervention_times),
            'distraction_count': len(self.distraction_events),
            'fatigue_count': len(self.fatigue_events),
            'note_taking_duration': sum(
                (p['end'] - p['start']) for p in self.note_taking_periods
            ) if self.note_taking_periods else 0.0
        }
    
    def get_distraction_analysis(self) -> Dict:
        """Analyze distraction patterns."""
        if not self.distraction_events:
            return {
                'total_events': 0,
                'average_duration': 0.0,
                'total_duration': 0.0,
                'most_common_time': None,
                'phone_like_glances': 0
            }
        
        total_duration = sum(e['duration'] for e in self.distraction_events)
        avg_duration = total_duration / len(self.distraction_events)
        
        # Find most common distraction time (bin into minutes)
        time_bins = defaultdict(int)
        for event in self.distraction_events:
            bin_minute = int((event['start'] - self.session_start_time) / 60)
            time_bins[bin_minute] += 1
        
        most_common_time = max(time_bins.items(), key=lambda x: x[1])[0] if time_bins else None
        
        # Count phone-like glances (short distractions)
        phone_like = sum(1 for e in self.distraction_events if e['duration'] < 5.0)
        
        return {
            'total_events': len(self.distraction_events),
            'average_duration': avg_duration,
            'total_duration': total_duration,
            'most_common_time': most_common_time,
            'phone_like_glances': phone_like
        }
    
    def get_focus_weaknesses(self) -> List[str]:
        """Generate actionable focus weakness insights."""
        weaknesses = []
        summary = self.get_summary()
        distraction_analysis = self.get_distraction_analysis()
        
        # Check distraction patterns
        if distraction_analysis['total_events'] > 0:
            if distraction_analysis['phone_like_glances'] > 5:
                weaknesses.append(f"Phone-like gaze detected {distraction_analysis['phone_like_glances']} times.")
            
            if distraction_analysis['most_common_time']:
                weaknesses.append(
                    f"You lose focus most often after {distraction_analysis['most_common_time']} minutes."
                )
        
        # Check fatigue
        if summary['fatigue_count'] > 3:
            weaknesses.append("Fatigue spikes detected multiple times. Consider shorter sessions.")
        
        # Check focus score trends
        if len(self.focus_scores) > 10:
            first_half = np.mean(self.focus_scores[:len(self.focus_scores)//2])
            second_half = np.mean(self.focus_scores[len(self.focus_scores)//2:])
            
            if second_half < first_half - 10:
                weaknesses.append("Focus declines significantly in the second half of sessions.")
        
        return weaknesses
    
    def get_suggestions(self) -> List[str]:
        """Generate personalized improvement suggestions."""
        suggestions = []
        summary = self.get_summary()
        distraction_analysis = self.get_distraction_analysis()
        
        # Session length suggestions
        if summary['duration'] > 45 * 60:  # > 45 minutes
            if summary['state_percentages'].get('Distracted', 0) > 20:
                suggestions.append("Try 25-minute sessions instead of 50. Shorter bursts improve focus.")
        
        # Phone suggestions
        if distraction_analysis['phone_like_glances'] > 5:
            suggestions.append("Put your phone face-down or in another room during sessions.")
        
        # Break suggestions
        if summary['fatigue_count'] > 2:
            suggestions.append("Take short eye breaks every 15 minutes. Look at something 20 feet away for 20 seconds.")
        
        # Note-taking encouragement
        if summary['note_taking_duration'] > 60:
            suggestions.append("Great job staying focused while taking notes! Keep it up.")
        
        # General encouragement
        if summary['average_score'] > 70:
            suggestions.append("You're maintaining good focus! Keep building this habit.")
        elif summary['average_score'] < 50:
            suggestions.append("Start with shorter sessions and gradually increase duration as focus improves.")
        
        return suggestions
    
    def get_timeline_data(self) -> pd.DataFrame:
        """Get timeline data as DataFrame for visualization."""
        if not self.timeline:
            return pd.DataFrame()
        
        data = []
        for entry in self.timeline:
            data.append({
                'time': entry['relative_time'],
                'state': entry['state'],
                'score': entry['score']
            })
        
        return pd.DataFrame(data)
