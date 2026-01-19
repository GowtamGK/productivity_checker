"""
Core attention signal extraction module.
Tracks face presence, eye gaze, head pose, and blink patterns.
"""

import cv2
import mediapipe as mp
import numpy as np
from collections import deque
from typing import Dict, Optional, Tuple
import time
import math


class AttentionTracker:
    """Extracts attention signals from webcam frames."""
    
    def __init__(self, window_size: int = 10):
        """
        Initialize the attention tracker.
        
        Args:
            window_size: Size of rolling window for smoothing (in frames)
        """
        # Use legacy solutions API (available in MediaPipe 0.10.9)
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # Landmark indices for key features
        self.LEFT_EYE_INDICES = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246]
        self.RIGHT_EYE_INDICES = [362, 382, 381, 380, 374, 373, 390, 249, 263, 466, 388, 387, 386, 385, 384, 398]
        self.LEFT_IRIS = [468, 469, 470, 471, 472]
        self.RIGHT_IRIS = [473, 474, 475, 476, 477]
        self.FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
        
        # Rolling windows for smoothing
        self.window_size = window_size
        self.gaze_history = deque(maxlen=window_size)
        self.head_angle_history = deque(maxlen=window_size)
        self.blink_history = deque(maxlen=window_size * 2)  # Longer for blink detection
        
        # State tracking
        self.face_present = False
        self.face_absence_start = None
        self.eyes_closed_start = None
        self.last_blink_time = time.time()
        self.blink_count = 0
        self.blink_window_start = time.time()
        
        # Note-taking detection
        self.down_gaze_start = None
        self.down_gaze_duration = 0
        self.head_stability_history = deque(maxlen=window_size)
        
        # Head away smoothing
        self.head_away_history = deque(maxlen=5)
        
        # Calibration for head pose (to normalize user's natural head position)
        self.head_pose_calibrated = False
        self.base_yaw = 0.0
        self.base_pitch = 0.0
        self.calibration_samples = []
        self.calibration_frames_needed = 30  # Calibrate over 1 second at 30fps
        
    def _calculate_eye_aspect_ratio(self, landmarks, eye_indices) -> float:
        """Calculate Eye Aspect Ratio (EAR) for blink detection."""
        eye_points = np.array([(landmarks[i].x, landmarks[i].y) for i in eye_indices])
        
        # Vertical distances
        vertical_1 = np.linalg.norm(eye_points[1] - eye_points[5])
        vertical_2 = np.linalg.norm(eye_points[2] - eye_points[4])
        
        # Horizontal distance
        horizontal = np.linalg.norm(eye_points[0] - eye_points[3])
        
        if horizontal == 0:
            return 0.5
        
        ear = (vertical_1 + vertical_2) / (2.0 * horizontal)
        return ear
    
    def _detect_blink(self, left_ear: float, right_ear: float, threshold: float = 0.25) -> bool:
        """Detect if eyes are closed (blink or fatigue)."""
        avg_ear = (left_ear + right_ear) / 2.0
        self.blink_history.append(avg_ear)
        
        # Blink detection: EAR drops below threshold
        if avg_ear < threshold:
            if self.eyes_closed_start is None:
                self.eyes_closed_start = time.time()
            return True
        else:
            if self.eyes_closed_start is not None:
                # Check if it was a blink (< 0.4s) or prolonged closure
                closure_duration = time.time() - self.eyes_closed_start
                if closure_duration < 0.4:  # Quick blink
                    self.blink_count += 1
                self.eyes_closed_start = None
            return False
    
    def _calculate_gaze_direction(self, landmarks, image_shape) -> str:
        """
        Calculate gaze direction based on iris position.
        Returns: 'center', 'left', 'right', 'down', 'up'
        """
        h, w = image_shape[:2]
        
        # Get iris centers
        left_iris_center = np.mean([(landmarks[i].x * w, landmarks[i].y * h) for i in self.LEFT_IRIS], axis=0)
        right_iris_center = np.mean([(landmarks[i].x * w, landmarks[i].y * h) for i in self.RIGHT_IRIS], axis=0)
        
        # Get eye centers
        left_eye_center = np.mean([(landmarks[i].x * w, landmarks[i].y * h) for i in self.LEFT_EYE_INDICES[:4]], axis=0)
        right_eye_center = np.mean([(landmarks[i].x * w, landmarks[i].y * h) for i in self.RIGHT_EYE_INDICES[:4]], axis=0)
        
        # Calculate relative iris position
        left_offset = left_iris_center - left_eye_center
        right_offset = right_iris_center - right_eye_center
        avg_offset = (left_offset + right_offset) / 2.0
        
        # Thresholds (tuned empirically)
        # Increased thresholds to be more lenient - avoid false left/right when looking center
        horizontal_threshold = w * 0.04  # Increased from 0.02 to 0.04 (4% of width)
        vertical_threshold = h * 0.03  # Slightly increased for vertical
        
        # Determine gaze direction
        if abs(avg_offset[1]) > vertical_threshold:
            if avg_offset[1] > 0:  # Looking down
                return 'down'
            else:  # Looking up
                return 'up'
        elif abs(avg_offset[0]) > horizontal_threshold:
            if avg_offset[0] > 0:  # Looking right
                return 'right'
            else:  # Looking left
                return 'left'
        else:
            return 'center'
    
    def _calculate_head_pose(self, landmarks, image_shape) -> Tuple[float, float, float]:
        """
        Calculate head pose angles (yaw, pitch, roll) using correct Euler angle extraction.
        Returns: (yaw, pitch, roll) in degrees
        """
        h, w = image_shape[:2]
        
        # Key facial landmarks for head pose estimation (using correct MediaPipe indices)
        # Nose tip, chin, left/right eye corners, mouth corners
        image_points = np.array([
            (landmarks[1].x * w, landmarks[1].y * h),      # Nose tip (index 1)
            (landmarks[199].x * w, landmarks[199].y * h),  # Chin (index 199, not 175!)
            (landmarks[33].x * w, landmarks[33].y * h),    # Left eye outer corner
            (landmarks[263].x * w, landmarks[263].y * h),   # Right eye outer corner
            (landmarks[61].x * w, landmarks[61].y * h),    # Left mouth corner
            (landmarks[291].x * w, landmarks[291].y * h),   # Right mouth corner
        ], dtype=np.float64)
        
        # 3D model points (in mm, approximate face model)
        model_points = np.array([
            (0.0, 0.0, 0.0),             # Nose tip
            (0.0, -330.0, -65.0),        # Chin
            (-225.0, 170.0, -135.0),     # Left eye outer corner
            (225.0, 170.0, -135.0),      # Right eye outer corner
            (-150.0, -150.0, -125.0),    # Left mouth corner
            (150.0, -150.0, -125.0),     # Right mouth corner
        ], dtype=np.float64)
        
        # Camera matrix (approximate - focal length typically equals image width)
        focal_length = float(w)
        center = (w / 2.0, h / 2.0)
        camera_matrix = np.array([
            [focal_length, 0, center[0]],
            [0, focal_length, center[1]],
            [0, 0, 1]
        ], dtype=np.float64)
        
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)
        
        # Solve PnP
        success, rotation_vector, translation_vector = cv2.solvePnP(
            model_points, image_points, camera_matrix, dist_coeffs, 
            flags=cv2.SOLVEPNP_ITERATIVE
        )
        
        if not success:
            return (0.0, 0.0, 0.0)
        
        # Convert rotation vector to rotation matrix
        rotation_matrix, _ = cv2.Rodrigues(rotation_vector)
        
        # Extract Euler angles correctly (roll, pitch, yaw)
        # Using proper Euler angle extraction method
        sy = math.sqrt(rotation_matrix[0, 0] * rotation_matrix[0, 0] + 
                       rotation_matrix[1, 0] * rotation_matrix[1, 0])
        
        singular = sy < 1e-6
        
        if not singular:
            roll = math.atan2(rotation_matrix[2, 1], rotation_matrix[2, 2])
            pitch = math.atan2(-rotation_matrix[2, 0], sy)
            yaw = math.atan2(rotation_matrix[1, 0], rotation_matrix[0, 0])
        else:
            roll = math.atan2(-rotation_matrix[1, 2], rotation_matrix[1, 1])
            pitch = math.atan2(-rotation_matrix[2, 0], sy)
            yaw = 0
        
        # Convert to degrees
        roll = math.degrees(roll)
        pitch = math.degrees(pitch)
        yaw = math.degrees(yaw)
        
        # Normalize angles to [-180, 180] range
        # Handle angle wrapping (e.g., -172 is close to 180, might be same as 8)
        def normalize_angle(angle):
            """Normalize angle to [-180, 180] range."""
            while angle > 180:
                angle -= 360
            while angle < -180:
                angle += 360
            return angle
        
        yaw = normalize_angle(yaw)
        pitch = normalize_angle(pitch)
        roll = normalize_angle(roll)
        
        return (yaw, pitch, roll)
    
    def _is_head_away(self, yaw: float, pitch: float, threshold: float = 50.0) -> bool:
        """
        Check if head is turned away from screen.
        Uses normalized angles (after calibration) to detect significant head turns.
        """
        # Use normalized angles (relative to user's natural position)
        # Threshold is now relative to calibrated baseline
        yaw_abs = abs(yaw)
        pitch_abs = abs(pitch)
        
        # Only mark as "away" if head is significantly turned from natural position
        # Require either:
        # 1. Extreme turn (> 60 degrees) in one direction, OR
        # 2. Moderate turn (> 50 degrees yaw AND > 40 degrees pitch)
        
        # Extreme single-axis turn
        if yaw_abs > 60.0 or pitch_abs > 60.0:
            return True
        
        # Both angles must be significant to mark as away
        if yaw_abs > threshold and pitch_abs > 40.0:
            return True
        
        # Otherwise, head is considered centered
        return False
    
    def process_frame(self, frame: np.ndarray) -> Dict:
        """
        Process a single frame and extract attention signals.
        
        Returns:
            Dictionary with attention signals:
            - face_present: bool
            - gaze_direction: str
            - head_angle: tuple (yaw, pitch, roll)
            - head_away: bool
            - eyes_closed: bool
            - blink_rate: float (blinks per minute)
            - face_absence_duration: float (seconds)
            - eyes_closed_duration: float (seconds)
            - down_gaze_duration: float (seconds)
            - head_stability: float (variance of head angles)
        """
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb_frame)
        
        current_time = time.time()
        
        # Initialize default values
        signals = {
            'face_present': False,
            'gaze_direction': 'center',
            'head_angle': (0.0, 0.0, 0.0),
            'head_away': False,
            'eyes_closed': False,
            'blink_rate': 0.0,
            'face_absence_duration': 0.0,
            'eyes_closed_duration': 0.0,
            'down_gaze_duration': 0.0,
            'head_stability': 1.0,  # Lower = more stable
        }
        
        if results.multi_face_landmarks:
            self.face_present = True
            signals['face_present'] = True  # CRITICAL: Update the signal!
            self.face_absence_start = None
            signals['face_absence_duration'] = 0.0  # Reset absence duration
            
            landmarks = results.multi_face_landmarks[0].landmark
            
            # Calculate eye aspect ratios for blink detection
            left_ear = self._calculate_eye_aspect_ratio(landmarks, self.LEFT_EYE_INDICES)
            right_ear = self._calculate_eye_aspect_ratio(landmarks, self.RIGHT_EYE_INDICES)
            
            # Detect blink/eye closure
            eyes_closed = self._detect_blink(left_ear, right_ear)
            signals['eyes_closed'] = eyes_closed
            
            if eyes_closed and self.eyes_closed_start:
                signals['eyes_closed_duration'] = current_time - self.eyes_closed_start
            
            # Calculate blink rate (blinks per minute)
            time_window = current_time - self.blink_window_start
            if time_window >= 60.0:  # Reset every minute
                signals['blink_rate'] = self.blink_count / (time_window / 60.0)
                self.blink_count = 0
                self.blink_window_start = current_time
            else:
                signals['blink_rate'] = self.blink_count / max(time_window / 60.0, 0.1)
            
            # Calculate gaze direction
            gaze = self._calculate_gaze_direction(landmarks, frame.shape)
            signals['gaze_direction'] = gaze
            self.gaze_history.append(gaze)
            
            # Track down-gaze duration (for note-taking detection)
            if gaze == 'down':
                if self.down_gaze_start is None:
                    self.down_gaze_start = current_time
                signals['down_gaze_duration'] = current_time - self.down_gaze_start
            else:
                if self.down_gaze_start is not None:
                    self.down_gaze_duration = current_time - self.down_gaze_start
                    self.down_gaze_start = None
                    signals['down_gaze_duration'] = 0.0
            
            # Calculate head pose
            yaw, pitch, roll = self._calculate_head_pose(landmarks, frame.shape)
            
            # Calibrate head pose on first frames (normalize to user's natural position)
            if not self.head_pose_calibrated:
                self.calibration_samples.append((yaw, pitch))
                calibration_progress = len(self.calibration_samples) / self.calibration_frames_needed * 100
                if len(self.calibration_samples) % 10 == 0:  # Print every 10 frames
                    print(f"[CALIBRATION] Progress: {calibration_progress:.0f}% | Raw Yaw: {yaw:.1f}°, Raw Pitch: {pitch:.1f}°")
                if len(self.calibration_samples) >= self.calibration_frames_needed:
                    # Calculate average as baseline
                    self.base_yaw = np.mean([s[0] for s in self.calibration_samples])
                    self.base_pitch = np.mean([s[1] for s in self.calibration_samples])
                    self.head_pose_calibrated = True
                    print(f"[CALIBRATION] ✓ Complete! Baseline: Yaw={self.base_yaw:.1f}°, Pitch={self.base_pitch:.1f}°")
            
            # Normalize angles relative to calibrated baseline
            if self.head_pose_calibrated:
                normalized_yaw = yaw - self.base_yaw
                normalized_pitch = pitch - self.base_pitch
                # Normalize to [-180, 180] range
                def normalize_angle(angle):
                    while angle > 180:
                        angle -= 360
                    while angle < -180:
                        angle += 360
                    return angle
                normalized_yaw = normalize_angle(normalized_yaw)
                normalized_pitch = normalize_angle(normalized_pitch)
            else:
                # Use raw angles during calibration (but still normalize range)
                def normalize_angle(angle):
                    while angle > 180:
                        angle -= 360
                    while angle < -180:
                        angle += 360
                    return angle
                normalized_yaw = normalize_angle(yaw)
                normalized_pitch = normalize_angle(pitch)
            
            signals['head_angle'] = (normalized_yaw, normalized_pitch, roll)
            
            # Debug output every 30 frames (~1 second at 30fps)
            if hasattr(self, '_debug_frame_count'):
                self._debug_frame_count += 1
            else:
                self._debug_frame_count = 0
            
            if self._debug_frame_count % 30 == 0 and self.head_pose_calibrated:
                print(f"[DEBUG] Raw: Yaw={yaw:.1f}°, Pitch={pitch:.1f}° | "
                      f"Normalized: Yaw={normalized_yaw:.1f}°, Pitch={normalized_pitch:.1f}° | "
                      f"Gaze={gaze} | Face={'YES' if self.face_present else 'NO'}")
            
            # Smooth head_away detection using history to reduce noise
            # Use normalized angles for head_away detection
            current_head_away = self._is_head_away(normalized_yaw, normalized_pitch)
            self.head_away_history.append(current_head_away)
            
            # Debug head_away detection
            if self._debug_frame_count % 30 == 0 and self.head_pose_calibrated:
                away_count = sum(self.head_away_history)
                away_ratio = away_count / len(self.head_away_history) if len(self.head_away_history) > 0 else 0
                print(f"[DEBUG] Head Away: Current={current_head_away}, History={away_count}/{len(self.head_away_history)} ({away_ratio*100:.0f}%), Final={signals.get('head_away', False)}")
            
            # Only mark as head_away if majority of recent frames show head away
            # This prevents flickering from noisy head pose estimation
            # Use 80% threshold - need 4 out of 5 frames to show head away
            if len(self.head_away_history) >= 5:
                away_count = sum(self.head_away_history)
                signals['head_away'] = (away_count / len(self.head_away_history)) >= 0.8  # 80% threshold (very strict)
            elif len(self.head_away_history) >= 3:
                away_count = sum(self.head_away_history)
                signals['head_away'] = (away_count / len(self.head_away_history)) >= 0.67  # 2 out of 3 frames
            else:
                # For first few frames, be very lenient - don't mark as away unless very clear
                signals['head_away'] = False  # Default to False for initial frames
            
            self.head_angle_history.append((yaw, pitch, roll))
            self.head_stability_history.append((yaw, pitch))
            
            # Calculate head stability (variance of head angles)
            if len(self.head_stability_history) > 1:
                angles_array = np.array(self.head_stability_history)
                variance = np.var(angles_array, axis=0).sum()
                signals['head_stability'] = variance
            else:
                signals['head_stability'] = 1.0
        else:
            # No face detected
            self.face_present = False
            signals['face_present'] = False  # Explicitly set to False
            if self.face_absence_start is None:
                self.face_absence_start = current_time
            signals['face_absence_duration'] = current_time - self.face_absence_start
        
        return signals
    
    def get_recent_gaze_history(self) -> list:
        """Get recent gaze direction history."""
        return list(self.gaze_history)
    
    def reset(self):
        """Reset all tracking state."""
        self.face_present = False
        self.face_absence_start = None
        self.eyes_closed_start = None
        self.blink_count = 0
        self.blink_window_start = time.time()
        self.down_gaze_start = None
        self.down_gaze_duration = 0
        self.gaze_history.clear()
        self.head_angle_history.clear()
        self.blink_history.clear()
        self.head_stability_history.clear()
        # Reset calibration
        self.head_pose_calibrated = False
        self.base_yaw = 0.0
        self.base_pitch = 0.0
        self.calibration_samples.clear()
        self.head_away_history.clear()
