"""
services/image_processing.py — Enhanced image processing with Pillow

Provides image enhancement functions for:
- Auto-brightness adjustment for low-light images
- Auto-rotation based on EXIF orientation
- Smart resizing for large images
- Thumbnail generation for profile pictures
"""

import io
import logging
from typing import Tuple, Optional

from PIL import Image, ImageEnhance, ImageOps, ImageStat

logger = logging.getLogger(__name__)


def auto_enhance_brightness(image: Image.Image, target_brightness: int = 128) -> Image.Image:
    """
    Auto-enhance brightness for low-light or overexposed images.
    
    Args:
        image: PIL Image object
        target_brightness: Target average brightness (0-255, default 128)
        
    Returns:
        Enhanced PIL Image
    """
    try:
        # Convert to grayscale to analyze brightness
        gray = ImageOps.grayscale(image)
        stat = ImageStat.Stat(gray)
        avg_brightness = stat.mean[0]
        
        logger.debug(f"Image brightness: {avg_brightness:.1f}/255")
        
        # Calculate enhancement factor
        if avg_brightness < 80:  # Dark image
            # Increase brightness
            factor = min(target_brightness / avg_brightness, 2.0)
            enhancer = ImageEnhance.Brightness(image)
            enhanced = enhancer.enhance(factor)
            logger.info(f"Enhanced dark image (brightness {avg_brightness:.1f} -> {avg_brightness * factor:.1f})")
            return enhanced
        
        elif avg_brightness > 180:  # Overexposed image
            # Decrease brightness
            factor = max(target_brightness / avg_brightness, 0.5)
            enhancer = ImageEnhance.Brightness(image)
            enhanced = enhancer.enhance(factor)
            logger.info(f"Reduced brightness of overexposed image ({avg_brightness:.1f} -> {avg_brightness * factor:.1f})")
            return enhanced
        
        # Brightness is acceptable
        logger.debug("Image brightness is acceptable, no enhancement needed")
        return image
        
    except Exception as e:
        logger.warning(f"Error enhancing brightness: {e}, returning original image")
        return image


def auto_rotate_exif(image: Image.Image) -> Image.Image:
    """
    Auto-rotate image based on EXIF orientation tag.
    
    Many smartphone cameras store orientation in EXIF metadata rather than
    actually rotating pixels. This function applies the rotation to the image data.
    
    Args:
        image: PIL Image object (may have EXIF orientation)
        
    Returns:
        Properly rotated PIL Image
    """
    try:
        # ImageOps.exif_transpose handles all EXIF rotation cases
        rotated = ImageOps.exif_transpose(image)
        
        if rotated is not image:
            logger.info("Applied EXIF rotation to image")
            return rotated
        else:
            logger.debug("No EXIF rotation needed")
            return image
            
    except Exception as e:
        logger.warning(f"Error applying EXIF rotation: {e}, returning original image")
        return image


def resize_for_recognition(
    image: Image.Image, 
    max_size: int = 1024
) -> Image.Image:
    """
    Resize large images to reduce processing time and memory usage.
    
    Maintains aspect ratio. Only resizes if image exceeds max_size in either dimension.
    
    Args:
        image: PIL Image object
        max_size: Maximum width or height in pixels (default 1024)
        
    Returns:
        Resized PIL Image (or original if already small enough)
    """
    try:
        width, height = image.size
        
        # Check if resizing needed
        if width <= max_size and height <= max_size:
            logger.debug(f"Image size {width}x{height} is within limit, no resize needed")
            return image
        
        # Calculate new dimensions maintaining aspect ratio
        if width > height:
            new_width = max_size
            new_height = int(height * (max_size / width))
        else:
            new_height = max_size
            new_width = int(width * (max_size / height))
        
        # Resize with high-quality Lanczos resampling
        resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        logger.info(f"Resized image from {width}x{height} to {new_width}x{new_height}")
        return resized
        
    except Exception as e:
        logger.warning(f"Error resizing image: {e}, returning original image")
        return image


def generate_thumbnail(
    image: Image.Image, 
    size: Tuple[int, int] = (150, 150)
) -> Image.Image:
    """
    Generate square thumbnail for profile pictures.
    
    Crops to square (centered) and resizes to target size.
    
    Args:
        image: PIL Image object
        size: Thumbnail size (width, height) tuple (default 150x150)
        
    Returns:
        Thumbnail PIL Image
    """
    try:
        width, height = image.size
        
        # Crop to square (centered)
        if width > height:
            # Landscape - crop width
            left = (width - height) // 2
            right = left + height
            top = 0
            bottom = height
        else:
            # Portrait or square - crop height
            left = 0
            right = width
            top = (height - width) // 2
            bottom = top + width
        
        square = image.crop((left, top, right, bottom))
        
        # Resize to thumbnail size
        thumbnail = square.resize(size, Image.Resampling.LANCZOS)
        
        logger.debug(f"Generated {size[0]}x{size[1]} thumbnail from {width}x{height} image")
        return thumbnail
        
    except Exception as e:
        logger.warning(f"Error generating thumbnail: {e}, returning resized original")
        # Fallback: just resize without cropping
        try:
            return image.resize(size, Image.Resampling.LANCZOS)
        except:
            return image


def process_enrollment_image(
    image_data: bytes,
    auto_enhance: bool = True,
    auto_rotate: bool = True,
    max_size: int = 1024
) -> Tuple[bytes, Optional[bytes]]:
    """
    Process enrollment image with all enhancements.
    
    Pipeline:
    1. Load image from bytes
    2. Auto-rotate based on EXIF (if enabled)
    3. Resize if too large (if max_size > 0)
    4. Auto-enhance brightness (if enabled)
    5. Generate thumbnail (150x150)
    
    Args:
        image_data: Original image bytes
        auto_enhance: Enable brightness enhancement
        auto_rotate: Enable EXIF rotation
        max_size: Maximum dimension for recognition (0 to disable)
        
    Returns:
        Tuple of (processed_image_bytes, thumbnail_bytes)
    """
    try:
        # Load image
        image = Image.open(io.BytesIO(image_data))
        logger.info(f"Processing enrollment image: {image.size} {image.format}")
        
        # Step 1: Auto-rotate
        if auto_rotate:
            image = auto_rotate_exif(image)
        
        # Step 2: Resize if needed
        if max_size > 0:
            image = resize_for_recognition(image, max_size=max_size)
        
        # Step 3: Auto-enhance brightness
        if auto_enhance:
            image = auto_enhance_brightness(image)
        
        # Convert to RGB if needed (handle RGBA, grayscale, etc.)
        if image.mode not in ('RGB', 'L'):
            logger.debug(f"Converting image from {image.mode} to RGB")
            if image.mode == 'RGBA':
                # Create white background for transparency
                background = Image.new('RGB', image.size, (255, 255, 255))
                background.paste(image, mask=image.split()[3])  # 3 is the alpha channel
                image = background
            else:
                image = image.convert('RGB')
        
        # Save processed image to bytes
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG', quality=95)
        processed_bytes = buffer.getvalue()
        
        # Generate thumbnail
        thumbnail = generate_thumbnail(image, size=(150, 150))
        thumb_buffer = io.BytesIO()
        thumbnail.save(thumb_buffer, format='JPEG', quality=85)
        thumbnail_bytes = thumb_buffer.getvalue()
        
        logger.info(
            f"Enrollment image processed: {len(image_data)} bytes -> "
            f"{len(processed_bytes)} bytes (thumbnail: {len(thumbnail_bytes)} bytes)"
        )
        
        return processed_bytes, thumbnail_bytes
        
    except Exception as e:
        logger.error(f"Error processing enrollment image: {e}", exc_info=True)
        # Return original image and None for thumbnail on error
        return image_data, None


def enhance_kiosk_frame(frame_data: bytes) -> bytes:
    """
    Quick enhancement for kiosk camera frames (brightness only).
    
    Args:
        frame_data: JPEG frame bytes from camera
        
    Returns:
        Enhanced frame bytes
    """
    try:
        image = Image.open(io.BytesIO(frame_data))
        
        # Quick brightness check and enhancement
        gray = ImageOps.grayscale(image)
        stat = ImageStat.Stat(gray)
        avg_brightness = stat.mean[0]
        
        if avg_brightness < 70:
            # Dark frame - enhance brightness
            factor = min(110 / avg_brightness, 1.8)
            enhancer = ImageEnhance.Brightness(image)
            image = enhancer.enhance(factor)
        
        # Save back to bytes
        buffer = io.BytesIO()
        image.save(buffer, format='JPEG', quality=90)
        return buffer.getvalue()
        
    except Exception as e:
        logger.debug(f"Error enhancing kiosk frame: {e}")
        return frame_data  # Return original on error
