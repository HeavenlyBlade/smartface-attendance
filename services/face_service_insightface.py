"""
services/face_service_insightface.py -- InsightFace backend for SmartFace

InsightFace ArcFace model provides:
- 99.8% accuracy on LFW benchmark (vs dlib's 99.38%)
- 512-dimensional embeddings (vs dlib's 128-dim)
- 3-5x faster CPU inference
- Cosine similarity matching (threshold 0.35, higher = more similar)

Models auto-download to ~/.insightface/models/ (~150MB on first run)
"""

import base64
import logging
from typing import Optional

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# InsightFace initialization
# ---------------------------------------------------------------------------

_app = None
_init_error = None

def _get_insightface_app():
    """Lazy-load InsightFace model (downloads on first run)."""
    global _app, _init_error
    if _app is not None:
        return _app
    if _init_error is not None:
        raise RuntimeError(f"InsightFace initialization failed: {_init_error}")
    
    try:
        from insightface.app import FaceAnalysis
        
        logger.info("Initializing InsightFace buffalo_l model...")
        _app = FaceAnalysis(name='buffalo_l', providers=['CPUExecutionProvider'])
        _app.prepare(ctx_id=0, det_size=(640, 640))
        logger.info("InsightFace initialized successfully")
        return _app
    except Exception as exc:
        _init_error = str(exc)
        logger.error("InsightFace initialization failed: %s", exc)
        raise RuntimeError(f"Failed to initialize InsightFace: {exc}") from exc


# ---------------------------------------------------------------------------
# Similarity computation
# ---------------------------------------------------------------------------

def compute_cosine_similarity(query: np.ndarray, candidate: np.ndarray) -> float:
    """
    Compute cosine similarity between two embeddings.
    Returns value in [0, 1] where 1 = identical, 0 = orthogonal.
    """
    # Normalize to unit vectors
    query_norm = query / (np.linalg.norm(query) + 1e-10)
    candidate_norm = candidate / (np.linalg.norm(candidate) + 1e-10)
    
    # Dot product of normalized vectors = cosine similarity
    similarity = float(np.dot(query_norm, candidate_norm))
    
    # Clamp to [0, 1] range (numerical errors can push slightly outside)
    return max(0.0, min(1.0, similarity))


# ---------------------------------------------------------------------------
# Enrollment encoding
# ---------------------------------------------------------------------------

def encode_samples_insightface(image_list: list) -> list:
    """
    Encode face samples using InsightFace ArcFace model.
    
    Args:
        image_list: List of JPEG image bytes
        
    Returns:
        List of 512-dim numpy arrays (one per sample)
        
    Raises:
        ValueError: If image is invalid, no face detected, or encoding fails
        RuntimeError: If InsightFace initialization fails
    """
    app = _get_insightface_app()
    results = []
    
    for idx, img_bytes in enumerate(image_list, start=1):
        # Decode JPEG bytes to numpy array
        np_arr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError(f"Sample {idx}: could not decode image")
        
        # Preprocessing: CLAHE for contrast enhancement
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l, a, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l = clahe.apply(l)
        frame = cv2.cvtColor(cv2.merge([l, a, b_ch]), cv2.COLOR_LAB2BGR)
        
        # Preprocessing: unsharp mask for slight sharpening
        blurred = cv2.GaussianBlur(frame, (0, 0), 3)
        frame = cv2.addWeighted(frame, 1.5, blurred, -0.5, 0)
        
        # Quality check 1: blur detection
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
        if blur_score < 30:
            raise ValueError(
                f"Sample {idx}: image too blurry (score={blur_score:.0f}) "
                f"-- hold still and ensure good lighting"
            )
        
        # InsightFace detection & encoding (expects BGR input)
        faces = app.get(frame)
        
        if not faces:
            raise ValueError(f"Sample {idx}: no face detected -- face the camera directly")
        
        if len(faces) > 1:
            raise ValueError(
                f"Sample {idx}: multiple faces detected ({len(faces)}) "
                f"-- ensure only one person is visible"
            )
        
        face = faces[0]
        
        # Quality check 2: face size (bbox area should be >= 6% of frame)
        bbox = face.bbox.astype(int)
        x1, y1, x2, y2 = bbox
        face_area = (x2 - x1) * (y2 - y1)
        frame_area = frame.shape[0] * frame.shape[1]
        face_pct = face_area / frame_area
        
        if face_pct < 0.06:
            raise ValueError(
                f"Sample {idx}: face too small ({face_pct*100:.1f}%) "
                f"-- move closer to the camera"
            )
        
        # Extract 512-dim embedding
        embedding = face.normed_embedding
        if embedding is None or embedding.shape[0] != 512:
            raise ValueError(f"Sample {idx}: could not compute face encoding")
        
        results.append(embedding)
    
    return results


# ---------------------------------------------------------------------------
# Recognition pipeline
# ---------------------------------------------------------------------------

def recognize_frame_insightface(image_b64: str, enrolled_embeddings: dict) -> list:
    """
    Recognize faces in a frame using InsightFace.
    
    Args:
        image_b64: Base64-encoded JPEG image
        enrolled_embeddings: Dict mapping user_id -> (embedding, full_name)
                            where embedding is 512-dim numpy array
        
    Returns:
        List of face matches with structure:
        {
            "user_id": int or None,
            "full_name": str,
            "confidence": float or None,
            "bounding_box": {"top": int, "right": int, "bottom": int, "left": int}
        }
        
    Raises:
        ValueError: If image decode fails
        RuntimeError: If InsightFace initialization fails
    """
    app = _get_insightface_app()
    
    # Step 1: Decode base64 JPEG to numpy array
    try:
        img_data = base64.b64decode(image_b64)
    except Exception as exc:
        raise ValueError(f"Invalid base64 payload: {exc}") from exc
    
    np_arr = np.frombuffer(img_data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Could not decode image")
    
    # Step 2: Detect faces and extract embeddings (InsightFace expects BGR)
    faces = app.get(frame)
    
    if not faces:
        return []
    
    results = []
    for face in faces:
        # Extract embedding
        query_embedding = face.normed_embedding
        if query_embedding is None or query_embedding.shape[0] != 512:
            logger.warning("Face detected but embedding extraction failed")
            continue
        
        # Match against enrolled faces using cosine similarity
        best_uid = None
        best_name = "Unknown"
        best_similarity = 0.0
        
        for user_id, (candidate_embedding, full_name) in enrolled_embeddings.items():
            similarity = compute_cosine_similarity(query_embedding, candidate_embedding)
            if similarity > best_similarity:
                best_similarity = similarity
                best_uid = user_id
                best_name = full_name
        
        # Apply threshold (0.35 for cosine similarity)
        from config import INSIGHTFACE_THRESHOLD
        if best_similarity >= INSIGHTFACE_THRESHOLD:
            user_id = best_uid
            full_name = best_name
            confidence = round(best_similarity * 100, 2)
        else:
            user_id = None
            full_name = "Unknown"
            confidence = None
        
        # Convert bbox to compatible format (top, right, bottom, left)
        bbox = face.bbox.astype(int)
        x1, y1, x2, y2 = bbox
        
        face_dict = {
            "user_id": user_id,
            "full_name": full_name,
            "confidence": confidence,
            "bounding_box": {
                "top": int(y1),
                "right": int(x2),
                "bottom": int(y2),
                "left": int(x1)
            }
        }
        results.append(face_dict)
    
    return results


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------

def serialize_insightface_encoding(enc: np.ndarray) -> bytes:
    """Serialize 512-dim InsightFace embedding to bytes (float32 format)."""
    return enc.astype(np.float32).tobytes()


def deserialize_insightface_encoding(blob: bytes) -> np.ndarray:
    """Deserialize bytes to 512-dim InsightFace embedding."""
    return np.frombuffer(blob, dtype=np.float32)
