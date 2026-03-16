"""
OMR (Optical Mark Recognition) Processor — YKS Edition
Processes real YKS/ÖSYM answer sheets with:
  - Pink color filtering (HSV-based)
  - Multi-section detection (Türkçe, Sosyal, Matematik, Fen)
  - HoughCircles bubble detection + grid fallback
  - Per-section JSON output
"""

import cv2
import numpy as np
from typing import Optional

try:
    import fitz  # PyMuPDF
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

# ── Constants ──
NUM_CHOICES = 5
CHOICE_LABELS = ["A", "B", "C", "D", "E"]
FILL_THRESHOLD = 0.28
MULTIPLE_MARK_DIFF = 0.12

SECTION_NAMES = [
    ("turkce", "Türkçe"),
    ("sosyal", "Sosyal Bilimler"),
    ("matematik", "Temel Matematik"),
    ("fen", "Fen Bilimleri"),
]

# Expected questions per section (standard YKS TYT)
QUESTIONS_PER_SECTION = 40


# ═══════════════════ Image Loading ═══════════════════

def load_image_from_bytes(file_bytes: bytes, filename: str) -> np.ndarray:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        if not PDF_SUPPORT:
            raise ValueError("PDF desteği yüklü değil. 'PyMuPDF' kurulumu gerekli: pip install PyMuPDF")
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        if len(doc) == 0:
            raise ValueError("PDF dosyası boş.")
        page = doc[0]
        # Render at 300 DPI for good quality
        mat = fitz.Matrix(300 / 72, 300 / 72)
        pix = page.get_pixmap(matrix=mat)
        img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
        doc.close()
        if pix.n == 4:  # RGBA
            image = cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)
        else:  # RGB
            image = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
        return image
    else:
        nparr = np.frombuffer(file_bytes, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Görüntü yüklenemedi. Geçerli bir dosya gönderildiğinden emin olun.")
    return image


# ═══════════════════ Color Filtering ═══════════════════

def remove_pink(image: np.ndarray) -> np.ndarray:
    """
    Remove pink/magenta form elements using HSV filtering.
    Returns a grayscale image with only dark (pencil) marks remaining.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    # Pink/magenta in HSV: H roughly 140-180 (OpenCV uses 0-180 scale)
    # Also catch red-pinks: H 0-10
    lower_pink1 = np.array([140, 30, 80])
    upper_pink1 = np.array([180, 255, 255])
    lower_pink2 = np.array([0, 30, 80])
    upper_pink2 = np.array([15, 255, 255])

    mask_pink1 = cv2.inRange(hsv, lower_pink1, upper_pink1)
    mask_pink2 = cv2.inRange(hsv, lower_pink2, upper_pink2)
    mask_pink = cv2.bitwise_or(mask_pink1, mask_pink2)

    # Dilate the pink mask to also cover edges/anti-aliasing
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask_pink = cv2.dilate(mask_pink, kernel, iterations=2)

    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Replace pink areas with white
    result = gray.copy()
    result[mask_pink > 0] = 255

    return result


def get_pencil_marks(image: np.ndarray) -> np.ndarray:
    """
    Get a binary image of only pencil marks (dark marks on white paper).
    Pink elements are removed first.
    """
    filtered = remove_pink(image)
    blurred = cv2.GaussianBlur(filtered, (5, 5), 0)
    _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)

    # Clean up with morphological operations
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2, 2))
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)

    return thresh


# ═══════════════════ Section Detection ═══════════════════

def find_answer_sections(image: np.ndarray) -> list:
    """
    Find the 4 answer grid rectangles on the YKS form.
    Returns list of 4 bounding rects sorted left-to-right.
    Each rect is (x, y, w, h) in the original image coordinates.
    """
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    # Create pink mask to find the printed grid lines
    lower_pink1 = np.array([140, 25, 70])
    upper_pink1 = np.array([180, 255, 255])
    lower_pink2 = np.array([0, 25, 70])
    upper_pink2 = np.array([15, 255, 255])

    mask1 = cv2.inRange(hsv, lower_pink1, upper_pink1)
    mask2 = cv2.inRange(hsv, lower_pink2, upper_pink2)
    pink_mask = cv2.bitwise_or(mask1, mask2)

    # Morphological close to connect nearby pink elements
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    pink_mask = cv2.morphologyEx(pink_mask, cv2.MORPH_CLOSE, kernel, iterations=3)

    # Find contours in the pink mask
    contours, _ = cv2.findContours(pink_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return []

    h_img, w_img = image.shape[:2]
    img_area = h_img * w_img

    # Filter for tall, narrow rectangles that look like answer grids
    # Each answer grid is taller than wide and contains 40 rows of bubbles
    candidates = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = w * h
        aspect_ratio = h / w if w > 0 else 0

        # Answer grids should be:
        # - At least 1% of total image area
        # - Taller than wide (aspect_ratio > 1.5)
        # - In the lower portion of the image (below header area)
        if (area > img_area * 0.01 and
            aspect_ratio > 1.5 and
            y > h_img * 0.2):  # below the top 20% (header area)
            candidates.append((x, y, w, h, area))

    if not candidates:
        return []

    # Sort by area (largest first) and take top candidates
    candidates.sort(key=lambda c: c[4], reverse=True)

    # Take the 4 largest or all if fewer
    grids = candidates[:4]

    # Sort left-to-right by x coordinate
    grids.sort(key=lambda c: c[0])

    return [(x, y, w, h) for x, y, w, h, _ in grids]


# ═══════════════════ Per-Section Processing ═══════════════════

def order_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    pts = pts.reshape(4, 2)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def extract_section(image: np.ndarray, rect: tuple) -> np.ndarray:
    """Extract a section from the image given (x, y, w, h)."""
    x, y, w, h = rect
    # Add small padding
    pad = 5
    x1 = max(x - pad, 0)
    y1 = max(y - pad, 0)
    x2 = min(x + w + pad, image.shape[1])
    y2 = min(y + h + pad, image.shape[0])
    return image[y1:y2, x1:x2].copy()


def detect_circles_in_section(gray: np.ndarray, num_questions: int) -> Optional[np.ndarray]:
    """Detect circular bubbles in a section image."""
    h, w = gray.shape[:2]
    est_row_h = h / num_questions
    min_r = max(int(est_row_h * 0.15), 3)
    max_r = max(int(est_row_h * 0.6), min_r + 3)
    min_dist = max(int(est_row_h * 0.5), 8)

    circles = cv2.HoughCircles(
        gray, cv2.HOUGH_GRADIENT, dp=1, minDist=min_dist,
        param1=50, param2=20,
        minRadius=min_r, maxRadius=max_r
    )
    if circles is not None:
        return np.round(circles[0]).astype(int)
    return None


def cluster_circles(circles: np.ndarray, num_questions: int, num_choices: int = NUM_CHOICES):
    """
    Cluster circles into a grid using k-means on x (columns) and y (rows).
    Returns list of rows, each row is list of (cx, cy, r) sorted left-to-right.
    """
    if len(circles) < num_questions * num_choices * 0.3:
        return None

    try:
        # Cluster columns (x-coordinates)
        xs = circles[:, 0].reshape(-1, 1).astype(np.float32)
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 1.0)
        _, col_labels, col_centers = cv2.kmeans(xs, num_choices, None, criteria, 10, cv2.KMEANS_PP_CENTERS)
        col_order = np.argsort(col_centers.flatten())
        col_map = {old: new for new, old in enumerate(col_order)}

        # Cluster rows (y-coordinates)
        ys = circles[:, 1].reshape(-1, 1).astype(np.float32)
        n_rows = min(num_questions, len(circles) // num_choices + 1)
        if n_rows < 5:
            return None
        _, row_labels, row_centers = cv2.kmeans(ys, n_rows, None, criteria, 10, cv2.KMEANS_PP_CENTERS)
        row_order = np.argsort(row_centers.flatten())
        row_map = {old: new for new, old in enumerate(row_order)}

        # Build grid
        grid = {}
        for i, circle in enumerate(circles):
            r = row_map[row_labels[i][0]]
            c = col_map[col_labels[i][0]]
            key = (r, c)
            # If cell already occupied, keep the one closer to cluster center
            if key not in grid:
                grid[key] = circle

        # Convert to row list
        rows = []
        for r in range(n_rows):
            row = []
            for c in range(num_choices):
                if (r, c) in grid:
                    row.append(grid[(r, c)])
            if len(row) >= num_choices - 1:
                row.sort(key=lambda ci: ci[0])
                rows.append(row)

        return rows if len(rows) >= num_questions * 0.5 else None

    except Exception:
        return None


def analyze_section_circles(
    rows: list,
    thresh: np.ndarray,
    num_questions: int,
    num_choices: int = NUM_CHOICES
) -> list:
    """Measure fill ratios for each circle in the grid."""
    results = []
    for row in rows[:num_questions]:
        row_ratios = []
        for circle in row[:num_choices]:
            cx, cy, r = int(circle[0]), int(circle[1]), int(circle[2])
            mask = np.zeros(thresh.shape[:2], dtype=np.uint8)
            inner_r = max(int(r * 0.65), 2)
            cv2.circle(mask, (cx, cy), inner_r, 255, -1)
            masked = cv2.bitwise_and(thresh, thresh, mask=mask)
            filled = cv2.countNonZero(masked)
            total = cv2.countNonZero(mask)
            row_ratios.append(filled / total if total > 0 else 0.0)
        while len(row_ratios) < num_choices:
            row_ratios.append(0.0)
        results.append(row_ratios)
    while len(results) < num_questions:
        results.append([0.0] * num_choices)
    return results


def analyze_section_grid(
    thresh: np.ndarray,
    num_questions: int,
    num_choices: int = NUM_CHOICES
) -> list:
    """Grid-based fallback for a single section."""
    h, w = thresh.shape[:2]
    cell_h = h / num_questions
    cell_w = w / num_choices
    pad_y, pad_x = 0.20, 0.20

    results = []
    for q in range(num_questions):
        row_ratios = []
        for c in range(num_choices):
            y1 = int(q * cell_h + cell_h * pad_y)
            y2 = int((q + 1) * cell_h - cell_h * pad_y)
            x1 = int(c * cell_w + cell_w * pad_x)
            x2 = int((c + 1) * cell_w - cell_w * pad_x)
            roi = thresh[y1:y2, x1:x2]
            fill = cv2.countNonZero(roi) / roi.size if roi.size > 0 else 0.0
            row_ratios.append(fill)
        results.append(row_ratios)
    return results


def process_section(
    image_section: np.ndarray,
    num_questions: int = QUESTIONS_PER_SECTION
) -> list:
    """
    Process a single answer grid section.
    Returns list of fill ratios per question.
    """
    # Get pencil-only marks
    pencil_thresh = get_pencil_marks(image_section)

    # Also get a grayscale for HoughCircles (use the original with all marks)
    gray = cv2.cvtColor(image_section, cv2.COLOR_BGR2GRAY)

    # Try HoughCircles on the original grayscale (circles are visible as pink outlines)
    circles = detect_circles_in_section(gray, num_questions)

    if circles is not None and len(circles) >= num_questions * NUM_CHOICES * 0.3:
        rows = cluster_circles(circles, num_questions)
        if rows is not None:
            return analyze_section_circles(rows, pencil_thresh, num_questions)

    # Fallback: grid-based on pencil marks
    return analyze_section_grid(pencil_thresh, num_questions)


# ═══════════════════ Normalization & Results ═══════════════════

def normalize_fill_ratios(results: list) -> list:
    normalized = []
    for row in results:
        min_val = min(row)
        max_val = max(row)
        spread = max_val - min_val
        if spread < 0.02:
            normalized.append([0.0] * len(row))
        else:
            norm_row = [(v - min_val) / spread * max_val for v in row]
            normalized.append(norm_row)
    return normalized


def generate_section_results(fill_ratios: list, num_questions: int) -> dict:
    """Generate results for a single section."""
    normalized = normalize_fill_ratios(fill_ratios)

    answers = {}
    stats = {"answered": 0, "blank": 0, "multiple_marked": 0}

    for q_idx, (raw, norm) in enumerate(zip(fill_ratios, normalized)):
        if q_idx >= num_questions:
            break
        qnum = str(q_idx + 1)
        max_norm = max(norm) if norm else 0

        ratios_dict = {
            CHOICE_LABELS[i]: round(raw[i], 3)
            for i in range(min(len(raw), NUM_CHOICES))
        }

        if max_norm < FILL_THRESHOLD:
            answers[qnum] = {"selected": None, "confidence": 0.0, "all_ratios": ratios_dict}
            stats["blank"] += 1
            continue

        max_idx = norm.index(max_norm)
        marked = sum(1 for r in norm[:NUM_CHOICES] if r >= FILL_THRESHOLD)

        if marked > 1:
            sorted_n = sorted(norm[:NUM_CHOICES], reverse=True)
            if sorted_n[0] - sorted_n[1] > MULTIPLE_MARK_DIFF:
                answers[qnum] = {
                    "selected": CHOICE_LABELS[max_idx],
                    "confidence": round(min(max_norm, 1.0), 3),
                    "all_ratios": ratios_dict
                }
                stats["answered"] += 1
            else:
                mc = [CHOICE_LABELS[i] for i, r in enumerate(norm[:NUM_CHOICES]) if r >= FILL_THRESHOLD]
                answers[qnum] = {
                    "selected": None, "multiple_marked": mc,
                    "confidence": 0.0, "all_ratios": ratios_dict
                }
                stats["multiple_marked"] += 1
        else:
            answers[qnum] = {
                "selected": CHOICE_LABELS[max_idx],
                "confidence": round(min(max_norm, 1.0), 3),
                "all_ratios": ratios_dict
            }
            stats["answered"] += 1

    return {"answers": answers, "stats": stats, "total_questions": num_questions}


# ═══════════════════ Main Pipeline ═══════════════════

def process_omr(file_bytes: bytes, filename: str) -> dict:
    """
    Main entry point: process a YKS OMR form and return multi-section JSON results.
    Falls back to single-section mode if multiple sections aren't found.
    """
    try:
        # 1. Load image
        image = load_image_from_bytes(file_bytes, filename)

        # 2. Find answer grid sections
        grids = find_answer_sections(image)

        if len(grids) >= 2:
            # ── Multi-section mode (real YKS form) ──
            sections = {}
            total_stats = {"answered": 0, "blank": 0, "multiple_marked": 0}

            for i, rect in enumerate(grids[:4]):
                section_img = extract_section(image, rect)
                fill_ratios = process_section(section_img, QUESTIONS_PER_SECTION)
                section_result = generate_section_results(fill_ratios, QUESTIONS_PER_SECTION)

                if i < len(SECTION_NAMES):
                    key, name = SECTION_NAMES[i]
                else:
                    key, name = f"section_{i+1}", f"Bölüm {i+1}"

                section_result["name"] = name
                sections[key] = section_result

                for k in total_stats:
                    total_stats[k] += section_result["stats"][k]

            return {
                "success": True,
                "mode": "multi_section",
                "sections": sections,
                "total_stats": total_stats,
                "total_questions": QUESTIONS_PER_SECTION * len(grids[:4])
            }

        else:
            # ── Single-section fallback ──
            # Try processing the whole image as a single answer grid
            pencil_thresh = get_pencil_marks(image)
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

            circles = detect_circles_in_section(gray, QUESTIONS_PER_SECTION)
            fill_ratios = None

            if circles is not None and len(circles) >= QUESTIONS_PER_SECTION * NUM_CHOICES * 0.3:
                rows = cluster_circles(circles, QUESTIONS_PER_SECTION)
                if rows is not None:
                    fill_ratios = analyze_section_circles(rows, pencil_thresh, QUESTIONS_PER_SECTION)

            if fill_ratios is None:
                fill_ratios = analyze_section_grid(pencil_thresh, QUESTIONS_PER_SECTION)

            section_result = generate_section_results(fill_ratios, QUESTIONS_PER_SECTION)
            section_result["name"] = "Genel"

            return {
                "success": True,
                "mode": "single_section",
                "sections": {"genel": section_result},
                "total_stats": section_result["stats"],
                "total_questions": QUESTIONS_PER_SECTION
            }

    except ValueError as e:
        return {"success": False, "error": str(e)}
    except Exception as e:
        return {"success": False, "error": f"İşlem sırasında bir hata oluştu: {str(e)}"}
