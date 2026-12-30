import math
from collections import deque
from statistics import median
from typing import Any

from .angle_calculator import (
    DEFAULT_SUDUT_REF,
    circular_median_deg,
    hitung_koreksi_terpendek,
)

VALID_FLOW_DIRS = ("down", "up", "right", "left")
DEFAULT_PASS_TOLERANCE_DEG = 15.0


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
        self.prev_pos: float | None = None
        self.prev_y: float | None = None
        cls_init = int(detection.get("class_id", 1))
        self.class_history: deque[int] = deque(maxlen=angle_window)
        self.class_history.append(cls_init)
        self.angle_history: deque[float | None] = deque(maxlen=angle_window)
        ang_init = detection.get("angle")
        if (
            cls_init != 0
            and ang_init is not None
            and math.isfinite(float(ang_init))
        ):
            self.angle_history.append(float(ang_init))
        else:
            self.angle_history.append(None)
        self.diameter_history: deque[float | None] = deque(maxlen=angle_window)
        diam = detection.get("diameter_mm")
        if diam is not None and math.isfinite(float(diam)) and float(diam) > 0.0:
            self.diameter_history.append(float(diam))
        else:
            self.diameter_history.append(None)


class ConveyorTracker:
    def __init__(
        self,
        max_disappeared: int = 15,
        max_distance: float = 80.0,
        inspection_line_y: float = 0.5,
        angle_window: int = 5,
        flow_dir: str = "down",
        pass_tolerance_deg: float = DEFAULT_PASS_TOLERANCE_DEG,
    ):
        """
        Args:
            max_disappeared: Frames before dropping a lost track
            max_distance: Maximum centroid distance (pixels) to match existing track
            inspection_line_y: Fraction of frame span along flow axis (0.0..1.0)
                for the inspection trigger line (Y for down/up, X for right/left)
            angle_window: Number of recent frames used for circular-median angle smoothing (>= 1)
            flow_dir: Conveyor motion direction in image coordinates ('down', 'up', 'right', 'left')
            pass_tolerance_deg: Maximum |deviation| in degrees treated as PASS (class_id=1)
        """
        if angle_window < 1:
            raise ValueError(f"angle_window harus >= 1, diterima: {angle_window}")
        flow_norm = str(flow_dir).strip().lower()
        if flow_norm not in VALID_FLOW_DIRS:
            raise ValueError(
                f"flow_dir tidak valid: {flow_dir!r}. Pilih salah satu dari {VALID_FLOW_DIRS}."
            )
        if pass_tolerance_deg <= 0.0:
            raise ValueError(
                f"pass_tolerance_deg harus > 0, diterima: {pass_tolerance_deg}"
            )
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance
        self.inspection_line_y = inspection_line_y
        self.angle_window = angle_window
        self.flow_dir = flow_norm
        self.pass_tolerance_deg = float(pass_tolerance_deg)

        self.next_track_id = 1
        self.tracks: dict[int, TrackInfo] = {}

    @property
    def is_horizontal(self) -> bool:
        return self.flow_dir in ("right", "left")

    def _get_centroid(self, bbox) -> tuple:
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    def _calculate_distance(self, c1: tuple, c2: tuple) -> float:
        return math.hypot(c1[0] - c2[0], c1[1] - c2[1])

    def update(
        self,
        detections: list[dict[str, Any]],
        frame_height: int,
        frame_width: int | None = None,
    ) -> list[dict[str, Any]]:
        """
        Process new frame's detections and return list of objects that just crossed
        the inspection line for the FIRST time along `self.flow_dir`.

        Args:
            detections: list of dicts with keys: 'bbox' (x1,y1,x2,y2), 'class_id', 'class_name', 'conf', 'roi', 'angle', 'correction'
            frame_height: height of the camera frame in pixels
            frame_width: width of the camera frame in pixels (required for flow_dir 'right'/'left')

        Returns:
            list of dicts for objects that should trigger downstream action (crossed inspection line for first time)
        """
        trigger_list = []
        if self.is_horizontal:
            if frame_width is None or frame_width <= 0:
                raise ValueError(
                    f"frame_width (> 0) wajib diberikan untuk flow_dir={self.flow_dir!r}."
                )
            axis_idx = 0
            inspection_abs = self.inspection_line_y * frame_width
        else:
            axis_idx = 1
            inspection_abs = self.inspection_line_y * frame_height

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
                    track.prev_pos = track.centroid[axis_idx]
                    track.prev_y = track.centroid[1]
                    track.centroid = detection_centroids[j]
                    track.detection = detections[j]
                    track.disappeared = 0
                    cls_j = int(detections[j].get("class_id", 1))
                    track.class_history.append(cls_j)
                    ang_j = detections[j].get("angle")
                    if (
                        cls_j != 0
                        and ang_j is not None
                        and math.isfinite(float(ang_j))
                    ):
                        track.angle_history.append(float(ang_j))
                    else:
                        track.angle_history.append(None)
                    diam_j = detections[j].get("diameter_mm")
                    if diam_j is not None and math.isfinite(float(diam_j)) and float(diam_j) > 0.0:
                        track.diameter_history.append(float(diam_j))
                    else:
                        track.diameter_history.append(None)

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
        forward = self.flow_dir in ("down", "right")
        for t_id in list(self.tracks.keys()):
            track = self.tracks[t_id]
            if track.disappeared > self.max_disappeared:
                del self.tracks[t_id]
            else:
                pos = track.centroid[axis_idx]
                if forward:
                    crossed = track.rearmed or (
                        track.prev_pos is not None and track.prev_pos < inspection_abs
                    )
                    past_line = inspection_abs <= pos
                else:
                    crossed = track.rearmed or (
                        track.prev_pos is not None and track.prev_pos > inspection_abs
                    )
                    past_line = pos <= inspection_abs

                if not track.triggered and crossed and past_line:
                    result_dict = track.detection.copy()
                    orig_class_id = int(result_dict.get('class_id', 1))
                    result_dict['yolo_class_id'] = orig_class_id
                    valid_angles = [a for a in track.angle_history if a is not None]
                    valid_diams = [d for d in track.diameter_history if d is not None]
                    # Smoothing mayoritas kelas: hindari 1 frame flicker ke Bukan_Kapasitor (0)
                    # pada objek yang mayoritas framenya adalah kapasitor Elco (1/2)
                    elco_votes = sum(1 for c in track.class_history if c != 0)
                    non_elco_votes = len(track.class_history) - elco_votes
                    effective_is_elco = (
                        orig_class_id != 0
                        or (elco_votes > non_elco_votes and len(valid_angles) > 0)
                    )
                    if effective_is_elco and len(valid_angles) == 0:
                        # Keep track armed past the line until a valid angle arrives
                        track.rearmed = True
                        continue
                    track.triggered = True
                    track.rearmed = False
                    result_dict['angle_raw'] = result_dict.get('angle')
                    result_dict['angle_samples'] = len(valid_angles)
                    if effective_is_elco and len(valid_angles) > 1:
                        final_angle = circular_median_deg(valid_angles)
                        result_dict['angle'] = final_angle
                    elif effective_is_elco and len(valid_angles) == 1:
                        final_angle = float(valid_angles[-1])
                        result_dict['angle'] = final_angle
                    else:
                        final_angle = result_dict.get('angle')

                    if effective_is_elco and final_angle is not None:
                        target_ref = float(result_dict.get('sudut_ref', DEFAULT_SUDUT_REF))
                        _, dev, kor, arah = hitung_koreksi_terpendek(
                            final_angle, target_ref=target_ref
                        )
                        if 'correction' in result_dict:
                            result_dict['correction'] = kor
                        if 'deviasi' in result_dict:
                            result_dict['deviasi'] = dev
                        if 'arah' in result_dict:
                            result_dict['arah'] = arah
                        if abs(dev) < self.pass_tolerance_deg:
                            result_dict['class_id'] = 1
                            if 'correction' in result_dict:
                                result_dict['correction'] = 0.0
                            if 'arah' in result_dict:
                                result_dict['arah'] = "DIAM"
                            if 'status_qc' in result_dict:
                                result_dict['status_qc'] = "BENAR (SESUAI REFERENSI)"
                            if 'aksi' in result_dict:
                                result_dict['aksi'] = "LANJUT KE JIG (PASS)"
                        else:
                            result_dict['class_id'] = 2
                            if 'status_qc' in result_dict:
                                result_dict['status_qc'] = "SALAH (PERLU REORIENTASI)"
                            if 'aksi' in result_dict:
                                result_dict['aksi'] = f"PUTAR SERVO CW {kor:.1f}°"
                    result_dict['diameter_samples'] = len(valid_diams)
                    if len(valid_diams) > 0:
                        result_dict['diameter_mm'] = float(median(valid_diams))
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
