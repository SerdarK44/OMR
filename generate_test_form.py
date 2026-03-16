"""
Generate a test OMR answer sheet image for testing purposes.
Creates an image with known answers for easy verification.
"""

import numpy as np
import cv2

NUM_QUESTIONS = 40
NUM_CHOICES = 5
CHOICE_LABELS = ["A", "B", "C", "D", "E"]

# Known answers for verification
KNOWN_ANSWERS = {
    1: "B", 2: "A", 3: "D", 4: "C", 5: "E",
    6: "A", 7: "B", 8: "C", 9: "D", 10: "A",
    11: "E", 12: "B", 13: "A", 14: "C", 15: "D",
    16: "B", 17: "E", 18: "A", 19: "C", 20: "B",
    21: "D", 22: "A", 23: "E", 24: "B", 25: "C",
    26: "A", 27: "D", 28: "B", 29: "E", 30: "C",
    31: "A", 32: "B", 33: "D", 34: "C", 35: "E",
    36: "B", 37: "A", 38: "D", 39: "C", 40: "B",
}

# Leave some questions blank
BLANK_QUESTIONS = {3, 15, 28}


def generate_test_form(output_path: str = "test_form.png"):
    """Generate a clean test OMR form image."""

    # Larger image for better resolution
    width = 800
    height = 1400

    # Grid layout
    grid_left = 120           # where the bubble grid left boundary starts
    grid_top = 120            # top of bubble grid
    bubble_radius = 12
    bubble_spacing_x = 100    # horizontal spacing between bubble centers
    bubble_spacing_y = 28     # vertical spacing between bubble centers

    # Create white background
    img = np.ones((height, width, 3), dtype=np.uint8) * 255

    # Draw title
    cv2.putText(img, "OMR TEST FORMU", (width // 2 - 140, 50),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 2)
    cv2.putText(img, "40 Soru - 5 Sik (A-E)", (width // 2 - 130, 80),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 100, 100), 1)

    # Column header x-positions (bubble centers)
    choice_x_positions = [grid_left + 60 + c * bubble_spacing_x for c in range(NUM_CHOICES)]

    # Draw column headers ("A", "B", "C", "D", "E") above the grid
    for c in range(NUM_CHOICES):
        x = choice_x_positions[c]
        cv2.putText(img, CHOICE_LABELS[c], (x - 5, grid_top - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)

    # Draw grid border (outer rectangle surrounding the bubbles only)
    grid_right = choice_x_positions[-1] + bubble_spacing_x // 2
    grid_bottom = grid_top + NUM_QUESTIONS * bubble_spacing_y + 10
    grid_left_border = grid_left - 10

    cv2.rectangle(img, (grid_left_border, grid_top - 5),
                  (grid_right, grid_bottom),
                  (0, 0, 0), 2)

    # Draw bubbles
    for q in range(NUM_QUESTIONS):
        y = grid_top + 15 + q * bubble_spacing_y

        # Question number on the left
        num_text = str(q + 1)
        text_x = grid_left + 10
        cv2.putText(img, num_text, (text_x, y + 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)

        for c in range(NUM_CHOICES):
            x = choice_x_positions[c]

            # Draw bubble outline
            cv2.circle(img, (x, y), bubble_radius, (0, 0, 0), 1)

            # Fill if this is the correct answer (skip blanks)
            if (q + 1) not in BLANK_QUESTIONS:
                answer = KNOWN_ANSWERS.get(q + 1)
                if answer and CHOICE_LABELS[c] == answer:
                    # Solid fill (dark, simulating pencil mark)
                    cv2.circle(img, (x, y), bubble_radius - 1, (20, 20, 20), -1)

    # Save
    cv2.imwrite(output_path, img)
    print(f"Test form saved to: {output_path}")
    print(f"Image size: {width}x{height}")
    print(f"Blank questions: {sorted(BLANK_QUESTIONS)}")
    print(f"Expected answers ({NUM_QUESTIONS - len(BLANK_QUESTIONS)} answered):")

    for q in range(1, NUM_QUESTIONS + 1):
        if q in BLANK_QUESTIONS:
            print(f"  Q{q}: (blank)")
        else:
            print(f"  Q{q}: {KNOWN_ANSWERS[q]}")

    return output_path


if __name__ == "__main__":
    generate_test_form()
