from PIL import Image, ImageFilter, ImageDraw, ImageFont, ImageEnhance
from io import BytesIO
from requests import request
from sklearn.cluster import KMeans
import numpy as np
from matplotlib import colors as mcolors
from base64 import b64encode, b64decode
import os
from functools import lru_cache

def get_image_from_url(url: str) -> Image:
    """Download image from URL"""
    response = request("GET", url)
    return Image.open(BytesIO(response.content))


# Helper to load the Mitr font from disk or from a base64 text file if the
# binary is not present. This avoids failing when the repo stores the font
# as base64 (e.g. `Mitr-Bold.ttf.b64.txt`). The result is cached to avoid
# repeated decoding.
@lru_cache(maxsize=8)
def _load_truetype_font(size: int, font_path: str = "Mitr-Bold.ttf", b64_path: str = "Mitr-Bold.ttf.b64.txt"):
    try:
        # Prefer an actual .ttf file on disk
        if os.path.exists(font_path):
            return ImageFont.truetype(font_path, size, encoding="unic")

        # Otherwise, try to read a base64 text file and load from bytes
        if os.path.exists(b64_path):
            with open(b64_path, "r") as f:
                b64 = f.read()
            data = b64decode(b64)
            return ImageFont.truetype(BytesIO(data), size)
    except Exception:
        # If anything goes wrong, fall back to the default PIL bitmap font
        pass

    return ImageFont.load_default()


def extract_colors(image, num_colors=5):
    """Extract dominant colors from an image"""
    # Resize image to speed up processing
    img = image.resize((150, 150))
    img_array = np.array(img)
    
    # Reshape the array to be a list of pixels
    pixels = img_array.reshape(-1, 3)
    
    # Cluster colors
    kmeans = KMeans(n_clusters=num_colors, random_state=42, n_init=10)
    kmeans.fit(pixels)
    
    # Get RGB values of cluster centers and their labels
    colors = kmeans.cluster_centers_
    labels = kmeans.labels_
    
    # Count the frequency of each cluster
    unique_labels, counts = np.unique(labels, return_counts=True)
    
    # Sort colors by dominance (frequency)
    sorted_indices = np.argsort(counts)[::-1]  # Sort in descending order
    
    # Convert to hex values in order of dominance
    hex_colors = []
    for idx in sorted_indices:
        color = colors[idx]
        hex_color = mcolors.rgb2hex(color.astype(int) / 255.0)
        hex_colors.append(hex_color)
    
    return hex_colors

def is_light_color(hex_color: str) -> bool:
    """Determine if a color is light or dark for text contrast"""
    r, g, b = mcolors.hex2color(hex_color)
    r, g, b = int(r * 255), int(g * 255), int(b * 255)
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return luminance > 0.6

def create_album_composition(title: str, img: Image, colors: list) -> Image:

    # Normalize img size
    img = img.resize((1000, 1000), Image.LANCZOS)

    # Normalize title
    title = title.strip().upper()

    # Get original dimensions
    width, height = img.size
    
    # Create background (blurred original image)
    background = img.copy()
    background = background.filter(ImageFilter.GaussianBlur(radius=50))
    
    # Darken the blurred background
    enhancer = ImageEnhance.Brightness(background)
    background = enhancer.enhance(0.7)  # Darken by 30%
    
    # Create new image with the same size as the original
    composition = Image.new('RGB', (width, height))
    
    # Paste the darkened blurred background
    composition.paste(background, (0, 0))

    # Create smaller version of original (68% of original size)
    small_size = int(width * 0.68)
    small_img = img.copy().resize((small_size, small_size))
    
    # Create a mask for rounded corners
    mask = Image.new('L', (small_size, small_size), 0)
    draw = ImageDraw.Draw(mask)
    
    # Draw a rounded rectangle on the mask
    draw.rounded_rectangle([(0, 0), (small_size, small_size)], radius=25, fill=255)
    
    # Calculate position to center the smaller image
    small_x = (width - small_size) // 2
    small_y = (height - small_size) // 2 - 50  # Slightly above center

    # Paste the smaller image with the mask
    composition.paste(small_img, (small_x, small_y), mask)
    
    # Add text above the smaller image
    draw = ImageDraw.Draw(composition)
    font = _load_truetype_font(60)
    # font = ImageFont.load_default()
    
    # Calculate text position
    text_width = draw.textlength(title, font=font)
    text_x = (width - text_width) // 2
    text_y = small_y - 100
    
    # Draw text
    draw.text((text_x, text_y), title, fill=(255, 255, 255), font=font)
    
    # Add 5 colored squares with rounded corners below the small image
    square_size = 140
    space_between = 25
    total_width = 5 * square_size + 4 * space_between
    start_x = (width - total_width) // 2
    squares_y = small_y + small_size + 30
    
    # Font for square labels
    number_font = _load_truetype_font(20)
    hex_font = _load_truetype_font(16)

    for i, color in enumerate(colors):
        square_x = start_x + i * (square_size + space_between)
        draw.rounded_rectangle(
            [(square_x, squares_y), (square_x + square_size, squares_y + square_size)],
            radius=20,
            fill=color
        )
        
        # Add number in top left
        number_text = str(i + 1)
        draw.text((square_x + 10, squares_y + 10), number_text, 
                 fill='white' if not is_light_color(color) else 'black', font=number_font)
        
        # Add hex code in bottom right
        hex_text = color.upper()
        hex_width = draw.textlength(hex_text, font=hex_font)
        draw.text((square_x + square_size - hex_width - 10, squares_y + square_size - 30), 
                 hex_text, fill='white' if not is_light_color(color) else 'black', font=hex_font)
    
    return composition

def convert_img_to_base64(img: Image, format="WEBP") -> str:
    """Convert a PIL Image to a base64 string"""
    buffered = BytesIO()
    img.save(buffered, format=format)
    img_str = b64encode(buffered.getvalue()).decode("utf-8")
    return img_str