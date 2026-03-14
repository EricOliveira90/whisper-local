"""
Generate the application icon (icon.ico) for Whisper Local.

Run: python create_icon.py
Output: icon.ico (multi-resolution Windows icon)
"""

from PIL import Image, ImageDraw


def create_mic_icon(size, fill_color=(40, 80, 160, 255)):
    """Create a microphone icon at the given size."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Scale factor relative to base size 256
    s = size / 256.0

    # Draw filled circle background
    margin = int(10 * s)
    draw.ellipse(
        [margin, margin, size - margin, size - margin],
        fill=fill_color,
        outline=(30, 60, 140, 255),
        width=max(1, int(4 * s)),
    )

    # Center point
    cx, cy = size // 2, size // 2
    mic_color = (255, 255, 255, 230)

    # Mic body (rounded rectangle / ellipse)
    mic_w = int(28 * s)
    mic_h = int(60 * s)
    mic_top = cy - int(40 * s)
    draw.ellipse(
        [cx - mic_w, mic_top, cx + mic_w, mic_top + mic_h],
        fill=mic_color,
    )

    # Mic body lower rectangle (to extend the mic shape)
    rect_top = mic_top + int(30 * s)
    rect_bottom = cy + int(8 * s)
    draw.rectangle(
        [cx - mic_w, rect_top, cx + mic_w, rect_bottom],
        fill=mic_color,
    )

    # Arc around mic (the holder)
    arc_w = int(40 * s)
    arc_top = cy - int(20 * s)
    arc_bottom = cy + int(20 * s)
    draw.arc(
        [cx - arc_w, arc_top, cx + arc_w, arc_bottom],
        start=0, end=180,
        fill=mic_color,
        width=max(1, int(6 * s)),
    )

    # Mic stand (vertical line)
    stand_top = cy + int(20 * s)
    stand_bottom = cy + int(45 * s)
    stand_width = max(1, int(5 * s))
    draw.line(
        [(cx, stand_top), (cx, stand_bottom)],
        fill=mic_color,
        width=stand_width,
    )

    # Mic base (horizontal line)
    base_w = int(25 * s)
    draw.line(
        [(cx - base_w, stand_bottom), (cx + base_w, stand_bottom)],
        fill=mic_color,
        width=stand_width,
    )

    return img


def main():
    # Generate icon at multiple resolutions for crisp display at all sizes
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = []

    for size in sizes:
        img = create_mic_icon(size)
        images.append(img)

    # Save as .ico with all resolutions
    # The first image is the "main" one, but all are embedded
    images[0].save(
        "icon.ico",
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=images[1:],
    )
    print(f"✓ Created icon.ico with {len(sizes)} resolutions: {sizes}")


if __name__ == "__main__":
    main()
