"""
Generate a test OMR form by taking the real PDF optical form,
rendering it as an image, and filling in bubbles with pencil-like marks.
This creates a realistic test image for OMR processing.
"""

import cv2
import numpy as np

try:
    import fitz  # PyMuPDF
except ImportError:
    raise ImportError("PyMuPDF gerekli: pip install PyMuPDF")


# ── Configuration ──
PDF_PATH = "18112015_Lise_Optik_Formu.pdf"
OUTPUT_PATH = "test_filled_form.png"

# Answers to fill in (per section, 1-indexed question numbers)
# Format: {section_index: {question_number: choice_index (0=A, 1=B, 2=C, 3=D, 4=E)}}
# Section order: 0=Türkçe, 1=Sosyal, 2=Matematik, 3=Fen

ANSWERS = {
    # Türkçe (1-40)
    0: {
        1: 1,   # B
        2: 0,   # A
        3: 3,   # D
        5: 2,   # C
        7: 4,   # E
        8: 0,   # A
        10: 1,  # B
        12: 2,  # C
        14: 3,  # D
        15: 0,  # A
        17: 4,  # E
        19: 1,  # B
        20: 2,  # C
        22: 0,  # A
        25: 3,  # D
        27: 1,  # B
        30: 4,  # E
        32: 0,  # A
        35: 2,  # C
        37: 3,  # D
        40: 1,  # B
    },
    # Sosyal Bilimler (1-20)
    1: {
        1: 0,   # A
        3: 2,   # C
        4: 1,   # B
        6: 4,   # E
        9: 3,   # D
        11: 0,  # A
        13: 1,  # B
        15: 2,  # C
        17: 4,  # E
        20: 3,  # D
    },
    # Temel Matematik (1-40)
    2: {
        2: 1,   # B
        4: 0,   # A
        5: 3,   # D
        7: 2,   # C
        10: 4,  # E
        12: 0,  # A
        14: 1,  # B
        15: 3,  # D
        18: 2,  # C
        20: 0,  # A
        21: 4,  # E
        24: 1,  # B
        26: 3,  # D
        29: 2,  # C
        31: 0,  # A
        34: 4,  # E
        36: 1,  # B
        39: 3,  # D
    },
    # Fen Bilimleri (1-20)
    3: {
        1: 2,   # C
        3: 0,   # A
        5: 4,   # E
        6: 1,   # B
        8: 3,   # D
        11: 2,  # C
        13: 0,  # A
        16: 4,  # E
        19: 1,  # B
        20: 3,  # D
    },
}

CHOICE_LABELS = ["A", "B", "C", "D", "E"]
SECTION_NAMES = ["Türkçe", "Sosyal Bilimler", "Temel Matematik", "Fen Bilimleri"]


def load_pdf_as_image(pdf_path: str, dpi: int = 300) -> np.ndarray:
    """Load first page of PDF and convert to OpenCV image."""
    doc = fitz.open(pdf_path)
    page = doc[0]
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat)
    img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)
    doc.close()

    if pix.n == 4:
        return cv2.cvtColor(img_array, cv2.COLOR_RGBA2BGR)
    else:
        return cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)


def find_answer_grids(image: np.ndarray) -> list:
    """Find the 4 answer grid sections on the form using pink color detection."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    lower_pink1 = np.array([140, 25, 70])
    upper_pink1 = np.array([180, 255, 255])
    lower_pink2 = np.array([0, 25, 70])
    upper_pink2 = np.array([15, 255, 255])

    mask1 = cv2.inRange(hsv, lower_pink1, upper_pink1)
    mask2 = cv2.inRange(hsv, lower_pink2, upper_pink2)
    pink_mask = cv2.bitwise_or(mask1, mask2)

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    pink_mask = cv2.morphologyEx(pink_mask, cv2.MORPH_CLOSE, kernel, iterations=3)

    contours, _ = cv2.findContours(pink_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return []

    h_img, w_img = image.shape[:2]
    img_area = h_img * w_img

    candidates = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        area = w * h
        aspect_ratio = h / w if w > 0 else 0

        if (area > img_area * 0.01 and
            aspect_ratio > 1.5 and
            y > h_img * 0.2):
            candidates.append((x, y, w, h, area))

    if not candidates:
        return []

    candidates.sort(key=lambda c: c[4], reverse=True)
    grids = candidates[:4]
    grids.sort(key=lambda c: c[0])

    return [(x, y, w, h) for x, y, w, h, _ in grids]


def find_bubble_positions(image: np.ndarray, rect: tuple, num_questions: int = 40, num_choices: int = 5):
    """
    Detect bubble positions within a section using HoughCircles.
    Returns a grid: list of rows, each row is list of (cx, cy, r).
    """
    x, y, w, h = rect
    pad = 5
    x1 = max(x - pad, 0)
    y1 = max(y - pad, 0)
    x2 = min(x + w + pad, image.shape[1])
    y2 = min(y + h + pad, image.shape[0])
    section = image[y1:y2, x1:x2]

    gray = cv2.cvtColor(section, cv2.COLOR_BGR2GRAY)

    est_row_h = (y2 - y1) / num_questions
    min_r = max(int(est_row_h * 0.15), 3)
    max_r = max(int(est_row_h * 0.6), min_r + 3)
    min_dist = max(int(est_row_h * 0.5), 8)

    circles = cv2.HoughCircles(
        gray, cv2.HOUGH_GRADIENT, dp=1, minDist=min_dist,
        param1=50, param2=20,
        minRadius=min_r, maxRadius=max_r
    )

    if circles is None:
        # Fallback: generate grid positions
        print(f"  HoughCircles bulunamadı, grid fallback kullanılıyor...")
        return generate_grid_positions(x1, y1, x2 - x1, y2 - y1, num_questions, num_choices)

    circles_abs = np.round(circles[0]).astype(int)
    # Convert to absolute coordinates
    circles_abs[:, 0] += x1
    circles_abs[:, 1] += y1

    # Cluster into grid
    try:
        xs = circles_abs[:, 0].reshape(-1, 1).astype(np.float32)
        ys = circles_abs[:, 1].reshape(-1, 1).astype(np.float32)
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 1.0)

        _, col_labels, col_centers = cv2.kmeans(xs, num_choices, None, criteria, 10, cv2.KMEANS_PP_CENTERS)
        col_order = np.argsort(col_centers.flatten())
        col_map = {old: new for new, old in enumerate(col_order)}

        n_rows = min(num_questions, len(circles_abs) // num_choices + 1)
        if n_rows < 5:
            return generate_grid_positions(x1, y1, x2 - x1, y2 - y1, num_questions, num_choices)

        _, row_labels, row_centers = cv2.kmeans(ys, n_rows, None, criteria, 10, cv2.KMEANS_PP_CENTERS)
        row_order = np.argsort(row_centers.flatten())
        row_map = {old: new for new, old in enumerate(row_order)}

        grid = {}
        for i, circle in enumerate(circles_abs):
            r = row_map[row_labels[i][0]]
            c = col_map[col_labels[i][0]]
            key = (r, c)
            if key not in grid:
                grid[key] = circle

        rows = []
        for r in range(n_rows):
            row = []
            for c in range(num_choices):
                if (r, c) in grid:
                    row.append(tuple(grid[(r, c)]))
                else:
                    row.append(None)
            rows.append(row)

        return rows

    except Exception as e:
        print(f"  Clustering hatası: {e}, grid fallback kullanılıyor...")
        return generate_grid_positions(x1, y1, x2 - x1, y2 - y1, num_questions, num_choices)


def generate_grid_positions(x, y, w, h, num_questions, num_choices):
    """Fallback: generate evenly-spaced grid positions."""
    cell_h = h / num_questions
    cell_w = w / num_choices
    radius = int(min(cell_h, cell_w) * 0.3)

    rows = []
    for q in range(num_questions):
        row = []
        cy = int(y + (q + 0.5) * cell_h)
        for c in range(num_choices):
            cx = int(x + (c + 0.5) * cell_w)
            row.append((cx, cy, radius))
        rows.append(row)
    return rows


def fill_bubble(image: np.ndarray, cx: int, cy: int, radius: int):
    """
    Fill a bubble with a dark pencil-like mark.
    Uses multiple overlapping circles with slight variations for realism.
    """
    # Main dark fill
    fill_r = max(int(radius * 0.85), 2)
    cv2.circle(image, (cx, cy), fill_r, (30, 30, 30), -1)

    # Slightly lighter outer ring for pencil edge effect
    cv2.circle(image, (cx, cy), fill_r, (50, 50, 50), 1)

    # Add slight noise/texture for realism
    for _ in range(3):
        dx = np.random.randint(-2, 3)
        dy = np.random.randint(-2, 3)
        small_r = max(fill_r - 2, 1)
        cv2.circle(image, (cx + dx, cy + dy), small_r, (25, 25, 25), -1)


def generate_filled_form():
    """Main function to generate a filled test form."""
    print(f"PDF yükleniyor: {PDF_PATH}")
    image = load_pdf_as_image(PDF_PATH, dpi=300)
    print(f"Görüntü boyutu: {image.shape[1]}x{image.shape[0]}")

    print("Cevap bölümleri aranıyor...")
    grids = find_answer_grids(image)
    print(f"{len(grids)} bölüm bulundu")

    if len(grids) < 2:
        print("HATA: Yeterli bölüm bulunamadı!")
        return

    total_filled = 0

    for i, rect in enumerate(grids[:4]):
        if i >= len(SECTION_NAMES):
            break

        section_name = SECTION_NAMES[i]
        section_answers = ANSWERS.get(i, {})

        if not section_answers:
            print(f"\n{section_name}: Cevap yok, atlanıyor...")
            continue

        print(f"\n{section_name} bölümü işleniyor...")
        print(f"  Bölüm alanı: x={rect[0]}, y={rect[1]}, w={rect[2]}, h={rect[3]}")

        # Find bubble positions
        rows = find_bubble_positions(image, rect)

        if not rows:
            print(f"  HATA: {section_name} için bubble pozisyonları bulunamadı!")
            continue

        print(f"  {len(rows)} satır bulundu")

        # Fill in the answers
        filled_count = 0
        for q_num, choice_idx in section_answers.items():
            row_idx = q_num - 1  # Convert to 0-indexed
            if row_idx < len(rows) and rows[row_idx] is not None:
                row = rows[row_idx]
                if choice_idx < len(row) and row[choice_idx] is not None:
                    cx, cy, r = row[choice_idx]
                    fill_bubble(image, cx, cy, r)
                    filled_count += 1

        print(f"  {filled_count}/{len(section_answers)} cevap dolduruldu")
        total_filled += filled_count

    # Save the result
    cv2.imwrite(OUTPUT_PATH, image)
    print(f"\n{'='*50}")
    print(f"Test formu kaydedildi: {OUTPUT_PATH}")
    print(f"Toplam doldurulan: {total_filled} soru")
    print(f"{'='*50}")

    # Print answer key
    print("\nCevap Anahtarı:")
    for i, section_name in enumerate(SECTION_NAMES):
        section_answers = ANSWERS.get(i, {})
        if section_answers:
            print(f"\n  {section_name}:")
            for q_num in sorted(section_answers.keys()):
                choice = CHOICE_LABELS[section_answers[q_num]]
                print(f"    Soru {q_num:2d}: {choice}")

    return OUTPUT_PATH


if __name__ == "__main__":
    generate_filled_form()
