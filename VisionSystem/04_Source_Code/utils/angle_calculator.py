"""
Modul Penghitung Sudut & Evaluasi Polaritas Kapasitor
Tugas Akhir: Quality Control Kapasitor Berdasarkan Polaritas
Husein Alhamid (4212301035)
"""

import math
from collections.abc import Sequence
from typing import Any

import cv2
import numpy as np

# Definisi Warna BGR
COLOR_BENAR   = (34, 197, 94)    # Hijau (Sesuai Referensi / Target)
COLOR_SALAH   = (38, 38, 239)    # Merah (Polaritas Terbalik / Reorientasi)
COLOR_NONELCO = (0, 165, 255)    # Oranye (Bukan Elco / Reject)

# Sudut referensi orientasi BENAR mengikuti hasil training model terbaru
# (Kapasitor_Elco_Orientas_Benar = kaki menghadap ke atas = 0.0°).
# Konvensi sudut kompas (searah jarum jam / CW): 0° = Atas, 90° = Kanan, 180° = Bawah, 270° = Kiri.
DEFAULT_SUDUT_REF = 0.0

# Kernel morfologi dipakai ulang di hot-path analisis_sudut_kontur
_MORPH_KERNEL = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
_CLOSE_KERNEL = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
_MAX_WORK_DIM = 200


def normalisasi_sudut_360(sudut: float) -> float:
    """
    Normalisasi sudut sembarang (termasuk negatif seperti -270°, atau >360°)
    ke dalam rentang standar [0.0°, 360.0°).
    Contoh: -270° -> 90.0°, -90° -> 270.0°, 450° -> 90.0°
    """
    return round(float(sudut), 2) % 360.0


def circular_median_deg(angles_deg: Sequence[float]) -> float:
    """
    Hitung median sirkular pada [0°, 360°) yang tahan terhadap wrap-around (359°/1°)
    serta outlier flip polaritas 180° pada satu frame.

    Meminimalkan jumlah jarak busur terpendek Σ min(|a - b|, 360 - |a - b|);
    jika terdapat dua kandidat seri (jumlah sampel genap), ambil rata-rata sirkularnya.
    """
    if not angles_deg:
        raise ValueError("angles_deg tidak boleh kosong.")

    norm = [normalisasi_sudut_360(a) for a in angles_deg]
    if len(norm) == 1:
        return norm[0]

    best_dist = float("inf")
    candidates: list[float] = []
    for cand in norm:
        total = 0.0
        for other in norm:
            diff = abs(cand - other)
            total += min(diff, 360.0 - diff)
        if total < best_dist - 1e-9:
            best_dist = total
            candidates = [cand]
        elif abs(total - best_dist) <= 1e-9:
            candidates.append(cand)

    if len(candidates) == 1:
        return candidates[0]

    max_arc = 0.0
    for i, a in enumerate(candidates):
        for b in candidates[i + 1:]:
            diff = abs(a - b)
            max_arc = max(max_arc, min(diff, 360.0 - diff))
    if max_arc > 45.0:
        return candidates[-1]

    sin_sum = sum(math.sin(math.radians(a)) for a in candidates)
    cos_sum = sum(math.cos(math.radians(a)) for a in candidates)
    if math.hypot(sin_sum, cos_sum) < 1e-9:
        return candidates[0]
    return normalisasi_sudut_360(math.degrees(math.atan2(sin_sum, cos_sum)))


def _label_arah_sudut(sudut_deg: float) -> str:
    """Kembalikan label arah kardinal singkat untuk sudut referensi pada overlay."""
    norm = normalisasi_sudut_360(sudut_deg)
    if abs(norm) < 1e-2 or abs(norm - 360.0) < 1e-2:
        return "Atas"
    if abs(norm - 90.0) < 1e-2:
        return "Kanan"
    if abs(norm - 180.0) < 1e-2:
        return "Bawah"
    if abs(norm - 270.0) < 1e-2:
        return "Kiri"
    return ""


def hitung_koreksi_terpendek(
    sudut_aktual: float, target_ref: float = DEFAULT_SUDUT_REF
) -> tuple:
    """
    Menghitung sudut deviasi dan koreksi putaran servo SEARAH JARUM JAM (CW).

    Konvensi:
    - Koreksi selalu >= 0 (CW / searah jarum jam)
    - Koreksi  = 0   : Posisi Sesuai (DIAM)
    - Koreksi  = 90  : Putar CW 90°
    - Koreksi  = 180 : Putar CW 180°
    - Koreksi  = 270 : Putar CW 270°

    Deviasi = seberapa jauh posisi aktual dari referensi (bisa ±).
    """
    sudut_norm = normalisasi_sudut_360(sudut_aktual)
    ref_norm = normalisasi_sudut_360(target_ref)

    # Deviasi dari referensi (untuk pelaporan, range [-180, +180])
    deviasi = (sudut_norm - ref_norm + 180.0) % 360.0 - 180.0

    # Koreksi servo selalu CW (searah jarum jam)
    # = berapa derajat CW dari posisi aktual kembali ke referensi
    koreksi = (ref_norm - sudut_norm + 360.0) % 360.0

    if abs(koreksi) < 1e-2 or abs(koreksi - 360.0) < 1e-2:
        arah = "DIAM"
        koreksi = 0.0
    else:
        arah = f"PUTAR CW {koreksi:.1f}°"

    return round(sudut_norm, 2), round(deviasi, 2), round(koreksi, 2), arah


def _fit_robust_border_stats(
    img: np.ndarray,
) -> tuple[np.ndarray, float, np.ndarray, float]:
    """
    Estimasi latar melalui bidang iluminasi linear 2-pass (MAD-trimmed) pada batas 1-px ROI.
    Tahan terhadap gradien pencahayaan serta objek yang menyentuh tepi ROI.
    Mengembalikan (max_channel_absdiff_uint8, border_residual_sigma, dark_deficit_f32, bg_luma).
    """
    h, w = img.shape[:2]
    is_color = img.ndim == 3 and img.shape[2] >= 3
    img_c = img[:, :, :3] if is_color else img[:, :, None]
    gray_f = (
        cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY).astype(np.float32)
        if is_color
        else img.astype(np.float32)
    )

    xs_top = np.linspace(-1.0, 1.0, w, dtype=np.float32)
    ys_side = np.linspace(-1.0, 1.0, h, dtype=np.float32)

    bx = np.concatenate(
        (xs_top, xs_top, np.full(h, -1.0, np.float32), np.full(h, 1.0, np.float32))
    )
    by = np.concatenate(
        (np.full(w, -1.0, np.float32), np.full(w, 1.0, np.float32), ys_side, ys_side)
    )
    bv = np.concatenate(
        (img_c[0, :, :], img_c[-1, :, :], img_c[:, 0, :], img_c[:, -1, :]),
        axis=0,
    ).astype(np.float32)

    med = np.median(bv, axis=0)
    init_res = np.max(np.abs(bv - med), axis=1)
    init_mad = float(np.median(init_res))
    inliers = init_res <= max(3.5 * 1.4826 * init_mad, 15.0)
    if int(np.count_nonzero(inliers)) < 6:
        inliers = np.ones(bv.shape[0], dtype=bool)

    n_in = int(np.count_nonzero(inliers))
    a_mat = np.column_stack((bx[inliers], by[inliers], np.ones(n_in, dtype=np.float32)))
    reg = 1e-4 * np.eye(3, dtype=np.float32)
    try:
        coef = np.linalg.solve(a_mat.T @ a_mat + reg, a_mat.T @ bv[inliers])
    except np.linalg.LinAlgError:
        coef = np.zeros((3, bv.shape[1]), dtype=np.float32)
        coef[2, :] = med

    pred_b = bx[:, None] * coef[0:1, :] + by[:, None] * coef[1:2, :] + coef[2:3, :]
    res_b = np.max(np.abs(bv - pred_b), axis=1)
    mad_b = float(np.median(res_b))
    inliers2 = res_b <= max(3.0 * 1.4826 * mad_b, 8.0)
    n_in2 = int(np.count_nonzero(inliers2))
    if n_in2 >= 6:
        a_mat2 = np.column_stack(
            (bx[inliers2], by[inliers2], np.ones(n_in2, dtype=np.float32))
        )
        try:
            coef = np.linalg.solve(a_mat2.T @ a_mat2 + reg, a_mat2.T @ bv[inliers2])
            pred_b = bx[:, None] * coef[0:1, :] + by[:, None] * coef[1:2, :] + coef[2:3, :]
            res_b = np.max(np.abs(bv - pred_b), axis=1)
            mad_b = float(np.median(res_b))
        except np.linalg.LinAlgError:
            pass

    sigma = 1.4826 * mad_b
    max_slope = float(np.max(np.abs(coef[:2, :])))

    if max_slope < 2.0:
        bg_val = tuple(float(np.clip(round(float(v)), 0, 255)) for v in coef[2, :])
        if is_color:
            diff_c = cv2.absdiff(img[:, :, :3], bg_val)
            b_ch, g_ch, r_ch = cv2.split(diff_c)
            diff_u8 = cv2.max(cv2.max(b_ch, g_ch), r_ch)
            bg_luma = 0.114 * float(coef[2, 0]) + 0.587 * float(coef[2, 1]) + 0.299 * float(coef[2, 2])
        else:
            diff_u8 = cv2.absdiff(img, bg_val[0])
            bg_luma = float(coef[2, 0])
        dark_deficit = np.clip(bg_luma - gray_f, 0.0, 255.0)
        return diff_u8, sigma, dark_deficit, bg_luma

    if is_color:
        diff_u8 = np.zeros((h, w), dtype=np.uint8)
        plane_luma = np.zeros((h, w), dtype=np.float32)
        luma_weights = (0.114, 0.587, 0.299)
        for ch in range(3):
            gx = xs_top * coef[0, ch] + coef[2, ch]
            gy = ys_side * coef[1, ch]
            plane_f = np.clip(gx[None, :] + gy[:, None], 0.0, 255.0)
            plane_luma += luma_weights[ch] * plane_f
            cv2.max(diff_u8, cv2.absdiff(img[:, :, ch], plane_f.astype(np.uint8)), dst=diff_u8)
        bg_luma = float(np.median(plane_luma))
        dark_deficit = np.clip(plane_luma - gray_f, 0.0, 255.0)
        return diff_u8, sigma, dark_deficit, bg_luma

    gx = xs_top * coef[0, 0] + coef[2, 0]
    gy = ys_side * coef[1, 0]
    plane_f = np.clip(gx[None, :] + gy[:, None], 0.0, 255.0)
    bg_luma = float(np.median(plane_f))
    dark_deficit = np.clip(plane_f - gray_f, 0.0, 255.0)
    return cv2.absdiff(img, plane_f.astype(np.uint8)), sigma, dark_deficit, bg_luma


def _filter_small_components(mask: np.ndarray, min_area: int) -> np.ndarray:
    """Buang noise titik kecil sambil mempertahankan kawat kaki logam yang tipis."""
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if num_labels <= 1:
        return mask
    areas = stats[1:, cv2.CC_STAT_AREA]
    max_area = int(areas.max())
    eff_min = max(min_area, min(40, int(max_area * 0.005)))
    keep = np.zeros(num_labels, dtype=np.uint8)
    keep[1:] = (areas >= eff_min).astype(np.uint8) * 255
    if not np.any(keep):
        keep[1 + int(np.argmax(areas))] = 255
    return keep[labels]


def extract_padded_roi_with_origin(
    frame: np.ndarray,
    bbox: tuple[int, int, int, int],
    *,
    min_pad: int = 8,
    pad_ratio: float = 0.06,
) -> tuple[np.ndarray, tuple[int, int]]:
    """
    Potong ROI ber-margin beserta titik asal `(px1, py1)` pada koordinat frame penuh.
    """
    fh, fw = frame.shape[:2]
    x1, y1, x2, y2 = bbox
    bw = x2 - x1
    bh = y2 - y1
    if bw < 5 or bh < 5 or x2 <= 0 or y2 <= 0 or x1 >= fw or y1 >= fh:
        return frame[0:0, 0:0], (0, 0)
    pad = max(min_pad, round(pad_ratio * min(bw, bh)))
    px1 = max(0, x1 - pad)
    py1 = max(0, y1 - pad)
    px2 = min(fw, x2 + pad)
    py2 = min(fh, y2 + pad)
    return frame[py1:py2, px1:px2], (px1, py1)


def extract_padded_roi(
    frame: np.ndarray,
    bbox: tuple[int, int, int, int],
    *,
    min_pad: int = 8,
    pad_ratio: float = 0.06,
) -> np.ndarray:
    """
    Potong ROI dari frame dengan margin latar kecil di sekeliling bounding box YOLO.

    Margin 8 px+ memastikan tepi ROI berisi sabuk konveyor murni sehingga
    `_fit_robust_border_stats` (BG_DIFF) tidak terganggu oleh bodi kapasitor yang
    menempel ketat pada 3 sisi bounding box vertikal/horizontal.
    """
    roi, _ = extract_padded_roi_with_origin(
        frame, bbox, min_pad=min_pad, pad_ratio=pad_ratio
    )
    return roi


def _border_touch_fraction(mask: np.ndarray) -> float:
    border = np.concatenate((mask[0, :], mask[-1, :], mask[:, 0], mask[:, -1]))
    return float(np.count_nonzero(border)) / max(border.size, 1)


def _otsu_fallback(
    blurred: np.ndarray, roi_area: int
) -> tuple[np.ndarray | None, str, dict[str, np.ndarray]]:
    masks: dict[str, np.ndarray] = {}
    best_mask: np.ndarray | None = None
    best_name = ""
    best_aspect = 0.0
    is_flat = int(blurred.max()) - int(blurred.min()) < 3
    for name, ttype in (
        ("BINARY_INV", cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU),
        ("BINARY", cv2.THRESH_BINARY + cv2.THRESH_OTSU),
    ):
        _, thresh = cv2.threshold(blurred, 0, 255, ttype)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, _MORPH_KERNEL, iterations=2)
        masks[name] = thresh
        if is_flat:
            continue
        fg_frac = float(cv2.countNonZero(thresh)) / roi_area
        if fg_frac > 0.90 or fg_frac < 0.02:
            continue
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        cnt = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(cnt)
        if area > 0.90 * roi_area or area < 0.02 * roi_area:
            continue
        rect = cv2.minAreaRect(cnt)
        (_, _), (rw, rh), _ = rect
        if min(rw, rh) < 1.0:
            continue
        aspect = max(rw, rh) / (min(rw, rh) + 1e-6)
        if aspect > best_aspect:
            best_aspect = aspect
            best_mask = thresh
            best_name = name
    return best_mask, best_name, masks


def analisis_sudut_kontur(
    roi_bgr: np.ndarray, *, collect_debug: bool = False
) -> dict[str, Any]:
    """
    Hitung sudut orientasi polaritas kontinu [0.0°, 360.0°) beserta metadata diagnostik.

    Strategi:
    1. Segmentasi dua-sisi terhadap bidang latar tepi ROI (BG_DIFF) agar bodi kapasitor
       gelap di atas konveyor gelap maupun kaki/pantulan terang sama-sama tersegmentasi,
       dengan fallback Otsu untuk crop sangat ketat.
    2. Hitung sumbu mayor kontinu [0°, 180°) via momen biner PCA (`cv2.moments`).
    3. Tentukan polaritas (ujung kaki vs bodi) secara hibrida:
       - Jika rasio massa dua ujung >= 1.45 (kapasitor dengan kaki tipis & bodi lebar),
         ujung bermassa lebih kecil adalah sisi kaki (tahan pantulan bodi).
       - Jika kedua ujung simetris (< 1.45, mis. ROI sintetis/kaki terpotong), sisi
         foreground yang lebih terang adalah sisi kaki.
    """
    if roi_bgr is None or roi_bgr.size == 0 or roi_bgr.shape[0] < 5 or roi_bgr.shape[1] < 5:
        return {"angle_deg": 0.0, "method": "invalid", "mask_name": "NONE"}

    h_orig, w_orig = roi_bgr.shape[:2]
    max_dim = max(h_orig, w_orig)
    if max_dim > _MAX_WORK_DIM:
        scale = _MAX_WORK_DIM / max_dim
        work_bgr = cv2.resize(
            roi_bgr,
            (max(5, round(w_orig * scale)), max(5, round(h_orig * scale))),
            interpolation=cv2.INTER_LINEAR,
        )
    else:
        scale = 1.0
        work_bgr = roi_bgr

    is_color = work_bgr.ndim == 3 and work_bgr.shape[2] >= 3
    src = work_bgr[:, :, :3] if is_color else work_bgr
    gray = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY) if is_color else src
    blur_src = cv2.GaussianBlur(src, (5, 5), 0)
    blurred = cv2.cvtColor(blur_src, cv2.COLOR_BGR2GRAY) if is_color else blur_src

    h_w, w_w = gray.shape[:2]
    roi_area = h_w * w_w
    min_comp_area = max(10, int(roi_area * 0.001))

    diff_u8, sigma, dark_deficit, bg_luma = _fit_robust_border_stats(blur_src)
    thr = round(float(np.clip(3.5 * sigma, 10.0, 26.0)))
    _, bg_mask = cv2.threshold(diff_u8, thr, 255, cv2.THRESH_BINARY)

    # Dark-belt body rescue: saat sabuk konveyor sangat gelap (bg_luma < 24, mis. eksposur 8 ms),
    # bodi elco hitam (gray 0..3) tidak mungkin melampaui thr >= 10 terhadap sabuk.
    # Deteksi piksel yang lebih gelap dari bidang latar agar bodi tetap tersegmentasi
    # dan tidak dikalahkan oleh garis pantulan spekular di permukaan silinder.
    dark_rescue_applied = False
    if 3.0 <= bg_luma < 24.0 and sigma < 3.0:
        dark_thr = max(2.5 * sigma, 2.0)
        if (bg_luma - dark_thr) >= 0.5:
            dark_mask = (dark_deficit >= dark_thr).astype(np.uint8) * 255
            dark_mask = cv2.morphologyEx(dark_mask, cv2.MORPH_OPEN, _MORPH_KERNEL, iterations=1)
            if cv2.countNonZero(dark_mask) >= min_comp_area:
                bg_mask = cv2.bitwise_or(bg_mask, dark_mask)
                dark_rescue_applied = True

    bg_mask = cv2.morphologyEx(bg_mask, cv2.MORPH_CLOSE, _CLOSE_KERNEL, iterations=2)
    bg_mask = _filter_small_components(bg_mask, min_comp_area)
    if dark_rescue_applied:
        # Tutup lubang internal (mis. tulisan label abu-abu di bodi hitam yang sewarna sabuk)
        # tanpa menghubungkan dua kawat kaki yang terbuka.
        ext_contours, _ = cv2.findContours(bg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if ext_contours:
            cv2.drawContours(bg_mask, ext_contours, -1, 255, cv2.FILLED)

    bg_fg = float(cv2.countNonZero(bg_mask)) / roi_area
    bg_border_frac = _border_touch_fraction(bg_mask)

    mask: np.ndarray | None = None
    mask_name = "NONE"
    debug_masks: dict[str, np.ndarray] = {"BG_DIFF": bg_mask} if collect_debug else {}

    if 0.015 <= bg_fg <= 0.85 and bg_border_frac < 0.72:
        mask = bg_mask
        mask_name = "BG_DIFF"
        if collect_debug:
            _, _, otsu_masks = _otsu_fallback(blurred, roi_area)
            debug_masks.update(otsu_masks)
    else:
        otsu_mask, otsu_name, otsu_masks = _otsu_fallback(blurred, roi_area)
        if collect_debug:
            debug_masks.update(otsu_masks)
        if otsu_mask is not None:
            mask = otsu_mask
            mask_name = otsu_name
        elif 0.005 <= bg_fg <= 0.92:
            mask = bg_mask
            mask_name = "BG_DIFF"

    if mask is None or cv2.countNonZero(mask) < 5:
        m = cv2.moments(diff_u8)
        if m["m00"] <= 1e-6:
            return {
                "angle_deg": 0.0,
                "method": "flat_fallback",
                "mask_name": "NONE",
                "masks": debug_masks,
            }
        cx = m["m10"] / m["m00"]
        cy = m["m01"] / m["m00"]
        theta = 0.5 * math.atan2(2.0 * m["mu11"], m["mu20"] - m["mu02"])
        ux, uy = math.cos(theta), math.sin(theta)
        p85 = float(np.percentile(diff_u8, 85))
        ys, xs = np.where(diff_u8 > max(p85, 1.0))
        if xs.size < 4:
            sudut_norm = normalisasi_sudut_360(math.degrees(math.atan2(ux, -uy)))
            return {
                "angle_deg": sudut_norm,
                "method": "weight_pca_only",
                "mask_name": "NONE",
                "masks": debug_masks,
            }
        mask_name = "WEIGHT_PCA"
    else:
        m = cv2.moments(mask, binaryImage=True)
        if m["m00"] <= 0:
            return {
                "angle_deg": 0.0,
                "method": "empty_mask",
                "mask_name": mask_name,
                "masks": debug_masks,
            }
        cx = m["m10"] / m["m00"]
        cy = m["m01"] / m["m00"]
        theta = 0.5 * math.atan2(2.0 * m["mu11"], m["mu20"] - m["mu02"])
        ux, uy = math.cos(theta), math.sin(theta)
        ys, xs = np.where(mask > 0)

    s = (xs.astype(np.float32) - cx) * ux + (ys.astype(np.float32) - cy) * uy
    s_min = float(s.min())
    s_max = float(s.max())
    span = s_max - s_min
    if span < 1.0:
        return {
            "angle_deg": 0.0,
            "method": "degenerate_span",
            "mask_name": mask_name,
            "masks": debug_masks,
        }

    s_mid = 0.5 * (s_min + s_max)
    margin = 0.15 * span
    pos_sel = s >= (s_mid + margin)
    neg_sel = s <= (s_mid - margin)
    n_pos = int(np.count_nonzero(pos_sel))
    n_neg = int(np.count_nonzero(neg_sel))
    if n_pos == 0 or n_neg == 0:
        pos_sel = s > s_mid
        neg_sel = s <= s_mid
        n_pos = int(np.count_nonzero(pos_sel))
        n_neg = int(np.count_nonzero(neg_sel))

    b_pos = float(gray[ys[pos_sel], xs[pos_sel]].mean()) if n_pos > 0 else 0.0
    b_neg = float(gray[ys[neg_sel], xs[neg_sel]].mean()) if n_neg > 0 else 0.0
    mass_ratio = max(n_pos, n_neg) / max(min(n_pos, n_neg), 1)

    if mass_ratio >= 1.45:
        lead_is_pos = n_pos < n_neg
        pol_cue = "taper_mass"
    else:
        lead_is_pos = b_pos >= b_neg
        pol_cue = "brightness"

    if not lead_is_pos:
        ux, uy = -ux, -uy
        b_lead, b_body = b_neg, b_pos
        n_lead, n_body = n_neg, n_pos
        s_lead, s_body = -s_min, -s_max
    else:
        b_lead, b_body = b_pos, b_neg
        n_lead, n_body = n_pos, n_neg
        s_lead, s_body = s_max, s_min

    sudut_norm = normalisasi_sudut_360(math.degrees(math.atan2(ux, -uy)))

    # Estimasi diameter bodi kapasitor (deteksi plateau bodi kontinu sepanjang rentang,
    # tahan rotasi & tidak terpengaruh panjang kaki meskipun kaki >> bodi)
    inv_s = 1.0 / scale
    s_oriented = s if lead_is_pos else -s
    vx, vy = -uy, ux
    t_perp = (xs.astype(np.float32) - cx) * vx + (ys.astype(np.float32) - cy) * vy
    n_bins = 24
    bin_edges = np.linspace(s_body + 0.02 * span, s_body + 0.98 * span, n_bins + 1)
    bin_step = max(1.0, float(bin_edges[1] - bin_edges[0]))
    slices: list[tuple[int, float, float, float]] = []
    for b_idx in range(n_bins):
        sel = (s_oriented >= bin_edges[b_idx]) & (s_oriented <= bin_edges[b_idx + 1])
        cnt = int(np.count_nonzero(sel))
        if cnt >= 2:
            t_slice = np.sort(t_perp[sel])
            t_min_b = float(t_slice[0])
            t_max_b = float(t_slice[-1])
            w_b = t_max_b - t_min_b
            max_gap = float(np.max(np.diff(t_slice))) if t_slice.size >= 2 else 0.0
            fill_ratio = cnt / max(1.0, (w_b + 1.0) * bin_step)
            # Hanya terima irisan bodi padat (bukan dua kaki terpisah dengan celah kosong di tengah)
            if fill_ratio >= 0.55 and max_gap <= max(2.5, 0.20 * w_b):
                slices.append(
                    (
                        b_idx,
                        w_b,
                        0.5 * (t_min_b + t_max_b),
                        0.5 * float(bin_edges[b_idx] + bin_edges[b_idx + 1]),
                    )
                )

    body_diameter_px: float | None = None
    body_edge_pts_roi: tuple[tuple[float, float], tuple[float, float]] | None = None
    if slices:
        w_peak = max(item[1] for item in slices)
        if w_peak >= 3.0:
            body_thresh = 0.72 * w_peak
            runs: list[list[tuple[int, float, float, float]]] = []
            cur_run: list[tuple[int, float, float, float]] = []
            for item in slices:
                if item[1] >= body_thresh:
                    if cur_run and item[0] == cur_run[-1][0] + 1:
                        cur_run.append(item)
                    else:
                        if cur_run:
                            runs.append(cur_run)
                        cur_run = [item]
                else:
                    if cur_run:
                        runs.append(cur_run)
                        cur_run = []
            if cur_run:
                runs.append(cur_run)

            valid_runs = [r for r in runs if len(r) >= 3]
            if valid_runs:
                # Pilih plateau kontinu terpanjang; jika seri, pilih yang terdekat ke sisi bodi
                best_run = max(valid_runs, key=lambda r: (len(r), -r[0][0]))
                core = best_run[1:-1] if len(best_run) >= 5 else best_run
                med_w = float(np.median([item[1] for item in core]))
                med_t = float(np.median([item[2] for item in core]))
                med_s = float(np.median([item[3] for item in core]))
                half_w = 0.5 * med_w
                body_diameter_px = med_w * inv_s
                p1_x = (cx + ux * med_s + vx * (med_t - half_w)) * inv_s
                p1_y = (cy + uy * med_s + vy * (med_t - half_w)) * inv_s
                p2_x = (cx + ux * med_s + vx * (med_t + half_w)) * inv_s
                p2_y = (cy + uy * med_s + vy * (med_t + half_w)) * inv_s
                body_edge_pts_roi = ((float(p1_x), float(p1_y)), (float(p2_x), float(p2_y)))

    result: dict[str, Any] = {
        "angle_deg": sudut_norm,
        "method": f"{mask_name}+{pol_cue}",
        "mask_name": mask_name,
        "pol_cue": pol_cue,
        "b_lead": b_lead,
        "b_body": b_body,
        "n_lead": n_lead,
        "n_body": n_body,
        "mass_ratio": mass_ratio,
        "body_diameter_px": body_diameter_px,
        "body_edge_pts_roi": body_edge_pts_roi,
    }
    if collect_debug:
        inv_s = 1.0 / scale
        s_mid_dir = 0.5 * (s_body + s_lead)
        result.update(
            {
                "center": (cx * inv_s, cy * inv_s),
                "dir": (ux, uy),
                "span": span * inv_s,
                "s_body": s_body * inv_s,
                "s_lead": s_lead * inv_s,
                "pt_lead": (
                    float(
                        np.clip(
                            (cx + ux * (s_mid_dir + 0.30 * span)) * inv_s,
                            0,
                            w_orig - 1,
                        )
                    ),
                    float(
                        np.clip(
                            (cy + uy * (s_mid_dir + 0.30 * span)) * inv_s,
                            0,
                            h_orig - 1,
                        )
                    ),
                ),
                "pt_body": (
                    float(
                        np.clip(
                            (cx + ux * (s_mid_dir - 0.30 * span)) * inv_s,
                            0,
                            w_orig - 1,
                        )
                    ),
                    float(
                        np.clip(
                            (cy + uy * (s_mid_dir - 0.30 * span)) * inv_s,
                            0,
                            h_orig - 1,
                        )
                    ),
                ),
                "selected_mask": mask,
                "blurred": blurred,
                "masks": debug_masks,
                "scale": scale,
            }
        )
    return result


def hitung_sudut_kontur(roi_bgr: np.ndarray) -> float:
    """
    Menghitung sudut orientasi polaritas kapasitor dalam range [0°, 360°).

    Konvensi sudut kompas / searah jarum jam (sesuai tampilan layar):
        0°   = Kaki di atas (polaritas BENAR / referensi model terbaru)
        90°  = Kaki di kanan
        180° = Kaki di bawah (terbalik terhadap referensi terbaru)
        270° = Kaki di kiri
    """
    if roi_bgr.size == 0 or roi_bgr.shape[0] < 5 or roi_bgr.shape[1] < 5:
        return 0.0
    return float(analisis_sudut_kontur(roi_bgr, collect_debug=False)["angle_deg"])


def estimate_body_diameter_mm(
    analysis: dict[str, Any] | None,
    roi_origin: tuple[int, int],
    coord_mapper: Any,
) -> float | None:
    """
    Proyeksikan kedua titik tepi bodi kapasitor dari ROI ke koordinat dunia (mm)
    untuk memperoleh estimasi diameter bodi (tinggi di atas sabuk saat rebah).
    """
    if analysis is None or coord_mapper is None:
        return None
    edge_pts = analysis.get("body_edge_pts_roi")
    if edge_pts is None:
        return None
    (x1_r, y1_r), (x2_r, y2_r) = edge_pts
    ox, oy = roi_origin
    try:
        p1_mm = coord_mapper.pixel_to_mm(x1_r + ox, y1_r + oy)
        p2_mm = coord_mapper.pixel_to_mm(x2_r + ox, y2_r + oy)
    except (ValueError, TypeError):
        return None
    d_mm = math.hypot(p2_mm[0] - p1_mm[0], p2_mm[1] - p1_mm[1])
    if not (math.isfinite(d_mm) and d_mm > 0.0):
        return None
    return float(d_mm)


def evaluasi_qc_dan_servo(
    class_id: int,
    class_name: str,
    roi_bgr: np.ndarray | None = None,
    sudut_manual: float | None = None,
    sudut_ref: float = DEFAULT_SUDUT_REF,
    *,
    analysis: dict[str, Any] | None = None,
):
    """
    Menentukan status QC, deviasi sudut, koreksi putaran micro-servo (CW),
    serta format framing UART ke ESP32.
    """
    nama_lower = class_name.lower()
    sudut_ref = normalisasi_sudut_360(sudut_ref)

    is_elco = ("benar" in nama_lower) or ("salah" in nama_lower)

    if not is_elco:
        # ─── Bukan Elco → Reject ───
        sudut_act = 0.0
        dev = 0.0
        kor_servo = 0.0
        arah_servo = "DIAM"
        status_qc = "BUKAN ELCO (REJECT)"
        aksi = "ABAIKAN / REJECT"
        uart_msg = f"K{class_id},S0.0,R0.0\n"
        return sudut_act, sudut_ref, dev, kor_servo, arah_servo, status_qc, aksi, uart_msg

    if sudut_manual is not None:
        sudut_deteksi = sudut_manual
    elif analysis is not None or (
        roi_bgr is not None and roi_bgr.size > 0 and roi_bgr.shape[0] >= 5 and roi_bgr.shape[1] >= 5
    ):
        diag = analysis if analysis is not None else analisis_sudut_kontur(roi_bgr)  # type: ignore[arg-type]
        if diag.get("method") in {"invalid", "flat_fallback", "empty_mask", "degenerate_span"}:
            return (
                None,
                sudut_ref,
                0.0,
                0.0,
                "INVALID",
                "UKUR GAGAL",
                "ABAIKAN (ROI TIDAK VALID)",
                "",
            )
        sudut_deteksi = float(diag["angle_deg"])
    else:
        return (
            None,
            sudut_ref,
            0.0,
            0.0,
            "INVALID",
            "UKUR GAGAL",
            "ABAIKAN (ROI TIDAK VALID)",
            "",
        )
    sudut_act, dev, kor_servo, arah_servo = hitung_koreksi_terpendek(sudut_deteksi, sudut_ref)

    if abs(dev) < 15.0:
        status_qc = "BENAR (SESUAI REFERENSI)"
        aksi = "LANJUT KE JIG (PASS)"
        kor_servo = 0.0
        arah_servo = "DIAM"
    else:
        status_qc = "SALAH (PERLU REORIENTASI)"
        aksi = f"PUTAR SERVO CW {kor_servo:.1f}°"

    uart_msg = f"K{class_id},S{sudut_act:.1f},R{kor_servo:.1f}\n"

    return sudut_act, sudut_ref, dev, kor_servo, arah_servo, status_qc, aksi, uart_msg


def suppress_overlapping_boxes(
    detections: list[tuple[tuple[int, int, int, int], int, float]],
    iou_threshold: float,
    containment_threshold: float = 0.65,
) -> list[tuple[tuple[int, int, int, int], int, float]]:
    """Class-agnostic IoU + containment (IoS) NMS safeguard (keeps highest-confidence class per physical object)."""
    if len(detections) <= 1:
        return detections
    ordered = sorted(
        detections,
        key=lambda item: (
            -float(item[2]),
            -max(0, item[0][2] - item[0][0]) * max(0, item[0][3] - item[0][1]),
            item[0][1],
            item[0][0],
            item[0][3],
            item[0][2],
            int(item[1]),
        ),
    )
    kept: list[tuple[tuple[int, int, int, int], int, float]] = []
    for det in ordered:
        x1, y1, x2, y2 = det[0]
        area_a = max(0, x2 - x1) * max(0, y2 - y1)
        duplicate = False
        for prev in kept:
            px1, py1, px2, py2 = prev[0]
            iw = max(0, min(x2, px2) - max(x1, px1))
            ih = max(0, min(y2, py2) - max(y1, py1))
            inter = iw * ih
            if inter <= 0:
                continue
            area_b = max(0, px2 - px1) * max(0, py2 - py1)
            union = area_a + area_b - inter
            min_area = min(area_a, area_b)
            iou_val = (inter / union) if union > 0 else 0.0
            ios_val = (inter / min_area) if min_area > 0 else 0.0
            if iou_val >= iou_threshold or ios_val >= containment_threshold:
                duplicate = True
                break
        if not duplicate:
            kept.append(det)
    return kept


def gambar_anotasi(
    image: np.ndarray,
    box: tuple,
    class_name: str,
    conf: float,
    sudut_aktual: float | None,
    deviasi: float,
    koreksi_servo: float,
    status_qc: str,
    aksi: str,
    sudut_ref: float = DEFAULT_SUDUT_REF,
    *,
    inplace: bool = False,
    pos_mm: tuple[float, float] | None = None,
    out_of_x_bounds: bool = False,
) -> np.ndarray:
    """
    Menggambar bounding box, panah referensi (default 0° / kaki di atas),
    panah polaritas aktual, serta overlay informasi Quality Control.
    """
    img = image if inplace else image.copy()
    x1, y1, x2, y2 = map(int, box)
    cx = (x1 + x2) // 2
    cy = (y1 + y2) // 2

    nama_lower = class_name.lower()
    status_lower = status_qc.lower()
    if "benar" in status_lower:
        is_benar_status = True
        is_salah_status = False
        warna = COLOR_BENAR
    elif "salah" in status_lower:
        is_benar_status = False
        is_salah_status = True
        warna = COLOR_SALAH
    elif any(k in status_lower for k in ("bukan", "gagal", "reject")):
        is_benar_status = False
        is_salah_status = False
        warna = COLOR_NONELCO
    elif "benar" in nama_lower:
        is_benar_status = True
        is_salah_status = False
        warna = COLOR_BENAR
    elif "salah" in nama_lower:
        is_benar_status = False
        is_salah_status = True
        warna = COLOR_SALAH
    else:
        is_benar_status = False
        is_salah_status = False
        warna = COLOR_NONELCO

    # Bounding box
    cv2.rectangle(img, (x1, y1), (x2, y2), warna, 2)
    corner_len = 10
    for px, py, dx, dy in [(x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)]:
        cv2.line(img, (px, py), (px + dx * corner_len, py), warna, 3)
        cv2.line(img, (px, py), (px, py + dy * corner_len), warna, 3)

    # Proyeksi Trigonometri Vektor Panah Kompas (0° = Atas, 90° = Kanan, 180° = Bawah, 270° = Kiri)
    h_box = y2 - y1
    w_box = x2 - x1
    panjang_vektor = int(max(24, min(w_box, h_box) * 0.55))

    # 1. Panah Referensi Target hanya ditampilkan saat orientasi SALAH (perlu reorientasi)
    ref_norm = normalisasi_sudut_360(sudut_ref)
    arah_ref = _label_arah_sudut(ref_norm)
    ref_suffix = f" ({arah_ref})" if arah_ref else ""
    if is_salah_status:
        rad_ref = math.radians(ref_norm)
        dx_ref = math.sin(rad_ref)
        dy_ref = -math.cos(rad_ref)
        end_ref = (int(cx + dx_ref * panjang_vektor), int(cy + dy_ref * panjang_vektor))
        color_ref = (255, 230, 0)  # Cyan/Kuning cerah (BGR)
        cv2.arrowedLine(img, (cx, cy), end_ref, color_ref, 2, tipLength=0.3, line_type=cv2.LINE_AA)
        cv2.putText(img, f"Ref: {ref_norm:.0f}{ref_suffix}", (end_ref[0] + 4, end_ref[1] + 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, color_ref, 1, cv2.LINE_AA)

    # 2. Panah Polaritas Aktual Objek (skip jika pengukuran gagal)
    cv2.circle(img, (cx, cy), 4, (255, 255, 255), -1, lineType=cv2.LINE_AA)
    cv2.circle(img, (cx, cy), 2, (0, 0, 0), -1, lineType=cv2.LINE_AA)
    if sudut_aktual is not None:
        rad_act = math.radians(normalisasi_sudut_360(sudut_aktual))
        dx_act = math.sin(rad_act)
        dy_act = -math.cos(rad_act)
        end_pt = (int(cx + dx_act * panjang_vektor), int(cy + dy_act * panjang_vektor))
        cv2.arrowedLine(img, (cx, cy), end_pt, warna, 3, tipLength=0.35, line_type=cv2.LINE_AA)
        kor_tampil = 0.0 if is_benar_status else koreksi_servo
        sudut_line = f"Sudut/R : {sudut_aktual:.1f} deg | Kor CW: {kor_tampil:.1f} deg"
    else:
        sudut_line = "Sudut/R : N/A | Kor CW: N/A"

    # Overlay Info
    teks_list = [
        f"{class_name} ({conf*100:.1f}%)",
        f"Status  : {status_qc}",
        f"Ref     : {ref_norm:.1f} deg{ref_suffix}",
        sudut_line,
        f"Aksi    : {aksi}",
    ]
    if pos_mm is not None:
        pos_tag = " [LUAR BATAS X]" if out_of_x_bounds else ""
        teks_list.append(f"Pos (mm): X={pos_mm[0]:.1f} | Y={pos_mm[1]:.1f}{pos_tag}")

    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.45
    thickness = 1
    line_h = 18

    max_w = max(cv2.getTextSize(t, font, font_scale, thickness)[0][0] for t in teks_list) + 12
    box_h = len(teks_list) * line_h + 8

    bg_y1 = max(0, y1 - box_h)
    bg_y2 = bg_y1 + box_h
    bg_x1 = max(0, x1)
    bg_x2 = min(img.shape[1], bg_x1 + max_w)

    sub_img = img[bg_y1:bg_y2, bg_x1:bg_x2]
    if sub_img.shape[0] > 0 and sub_img.shape[1] > 0:
        dark_rect = np.zeros(sub_img.shape, dtype=np.uint8)
        dark_rect[:] = (15, 15, 15)
        res = cv2.addWeighted(sub_img, 0.2, dark_rect, 0.8, 0)
        img[bg_y1:bg_y2, bg_x1:bg_x2] = res

    for idx, t in enumerate(teks_list):
        t_y = bg_y1 + (idx + 1) * line_h - 3
        if idx == 0:
            c_text = warna
        elif pos_mm is not None and idx == len(teks_list) - 1:
            c_text = (38, 38, 239) if out_of_x_bounds else (0, 255, 255)
        else:
            c_text = (255, 255, 255)
        cv2.putText(img, t, (bg_x1 + 6, t_y), font, font_scale, c_text, thickness, cv2.LINE_AA)

    return img
