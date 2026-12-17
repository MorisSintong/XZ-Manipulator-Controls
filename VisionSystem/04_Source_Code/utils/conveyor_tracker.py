import math
from collections import deque
from typing import Any

from .angle_calculator import (
    DEFAULT_SUDUT_REF,
    circular_median_deg,
    hitung_koreksi_terpendek,
)


class TrackInfo:
    def __init__(
        self,
        centroid: tuple,
        detection: dict[str, Any],
        angle_window: int = 5,
    ):
        self.centroid = centroid
        self.detection = detection
        self.disappeared = 0
        self.triggered = False
        self.rearmed = False
        self.retry_count = 0
        self.prev_y: float | None = None
        self.angle_history: deque[float] = deque(maxlen=angle_window)
        if "angle" in detection and detection["angle"] is not None:
            self.angle_history.append(float(detection["angle"]))


class ConveyorTracker:
    def __init__(
        self,
        max_disappeared: int = 15,
        max_distance: float = 80.0,
        inspection_line_y: float = 0.5,
        angle_window: int = 5,
    ):
        """
        Args:
            max_disappeared: Frames before dropping a lost track
            max_distance: Maximum centroid distance (pixels) to match existing track
            inspection_line_y: Fraction of frame height (0.0=top, 1.0=bottom) for the inspection trigger line
            angle_window: Number of recent frames used for circular-median angle smoothing (>= 1)
        """
        if angle_window < 1:
            raise ValueError(f"angle_window harus >= 1, diterima: {angle_window}")
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance
        self.inspection_line_y = inspection_line_y
        self.angle_window = angle_window

        self.next_track_id = 1
        self.tracks: dict[int, TrackInfo] = {}

    def _get_centroid(self, bbox) -> tuple:
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    def _calculate_distance(self, c1: tuple, c2: tuple) -> float:
        return math.hypot(c1[0] - c2[0], c1[1] - c2[1])

    def update(self, detections: list[dict[str, Any]], frame_height: int) -> list[dict[str, Any]]:
        """
        Process new frame's detections and return list of objects that just crossed 
        the inspection line for the FIRST time.
        
        Args:
            detections: list of dicts with keys: 'bbox' (x1,y1,x2,y2), 'class_id', 'class_name', 'conf', 'roi', 'angle', 'correction'
            frame_height: height of the camera frame in pixels
        
        Returns:
            list of dicts for objects that should trigger UART send (crossed inspection line for first time)
            Each dict has: 'track_id', 'bbox', 'class_id', 'class_name', 'conf', 'roi', 'angle', 'correction', 'centroid'
        """
        trigger_list = []
        inspection_y_abs = self.inspection_line_y * frame_height

        if len(self.tracks) == 0:
            for det in detections:
                centroid = self._get_centroid(det['bbox'])
                self.tracks[self.next_track_id] = TrackInfo(
                    centroid, det, angle_window=self.angle_window
                )
                self.next_track_id += 1
        else:
            if len(detections) > 0:
                detection_centroids = [self._get_centroid(det['bbox']) for det in detections]
                
                track_ids = list(self.tracks.keys())
                track_centroids = [self.tracks[tid].centroid for tid in track_ids]

                # Greedy matching over all (track, detection) pairs sorted by distance
                flat_distances = [
                    (self._calculate_distance(t_cent, d_cent), i, j)
                    for i, t_cent in enumerate(track_centroids)
                    for j, d_cent in enumerate(detection_centroids)
                ]
                flat_distances.sort()

                used_tracks = set()
                used_detections = set()

                for dist, i, j in flat_distances:
                    if dist > self.max_distance:
                        continue
                    if i in used_tracks or j in used_detections:
                        continue
                    
                    # Match found
                    t_id = track_ids[i]
                    track = self.tracks[t_id]
                    track.prev_y = track.centroid[1]
                    track.centroid = detection_centroids[j]
                    track.detection = detections[j]
                    track.disappeared = 0
                    if "angle" in detections[j] and detections[j]["angle"] is not None:
                        track.angle_history.append(float(detections[j]["angle"]))

                    used_tracks.add(i)
                    used_detections.add(j)

                # Add new tracks for unmatched detections
                for j in range(len(detections)):
                    if j not in used_detections:
                        centroid = detection_centroids[j]
                        self.tracks[self.next_track_id] = TrackInfo(
                            centroid, detections[j], angle_window=self.angle_window
                        )
                        self.next_track_id += 1
                
                # Increment disappeared for unmatched tracks
                for i in range(len(track_ids)):
                    if i not in used_tracks:
                        t_id = track_ids[i]
                        self.tracks[t_id].disappeared += 1
            else:
                for t_id in list(self.tracks.keys()):
                    self.tracks[t_id].disappeared += 1

        # Remove disappeared tracks and check for triggers
        for t_id in list(self.tracks.keys()):
            track = self.tracks[t_id]
            if track.disappeared > self.max_disappeared:
                del self.tracks[t_id]
            else:
                centroid_y = track.centroid[1]
                crossed = track.rearmed or (
                    track.prev_y is not None and track.prev_y < inspection_y_abs
                )
                if not track.triggered and crossed and inspection_y_abs <= centroid_y:
                    result_dict = track.detection.copy()
                    if result_dict.get('class_id', 1) != 0 and len(track.angle_history) == 0:
                        # Keep track armed past the line until a valid angle arrives
                        track.rearmed = True
                        continue
                    track.triggered = True
                    track.rearmed = False
                    if len(track.angle_history) > 1:
                        smoothed_angle = circular_median_deg(track.angle_history)
                        result_dict['angle_raw'] = result_dict.get('angle')
                        result_dict['angle'] = smoothed_angle
                        result_dict['angle_samples'] = len(track.angle_history)
                        if result_dict.get('class_id', 1) != 0 and 'correction' in result_dict:
                            target_ref = float(result_dict.get('sudut_ref', DEFAULT_SUDUT_REF))
                            _, dev, kor, arah = hitung_koreksi_terpendek(
                                smoothed_angle, target_ref=target_ref
                            )
                            result_dict['correction'] = kor
                            if 'deviasi' in result_dict:
                                result_dict['deviasi'] = dev
                            if 'arah' in result_dict:
                                result_dict['arah'] = arah
                            if abs(dev) < 15.0:
                                if 'status_qc' in result_dict:
                                    result_dict['status_qc'] = "BENAR (SESUAI REFERENSI)"
                                if 'aksi' in result_dict:
                                    result_dict['aksi'] = "LANJUT KE JIG (PASS)"
                            else:
                                if 'status_qc' in result_dict:
                                    result_dict['status_qc'] = "SALAH (PERLU REORIENTASI)"
                                if 'aksi' in result_dict:
                                    result_dict['aksi'] = f"PUTAR SERVO CW {kor:.1f}°"
                    else:
                        result_dict['angle_samples'] = len(track.angle_history)
                    result_dict['track_id'] = t_id
                    result_dict['centroid'] = track.centroid
                    trigger_list.append(result_dict)
        return trigger_list

    def untrigger(self, track_id: int, max_retries: int = 5) -> bool:
        """Re-arm a triggered track (up to max_retries) if UART admission fails."""
        track = self.tracks.get(track_id)
        if track is None or not track.triggered:
            return False
        if track.retry_count >= max_retries:
            return False
        track.retry_count += 1
        track.triggered = False
        track.rearmed = True
        return True

    def reset(self):
        """Clear all tracks."""
        self.next_track_id = 1
        self.tracks.clear()
