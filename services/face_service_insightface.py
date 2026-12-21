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
        import time
        from insightface.app import FaceAnalysis
        
        t_init_start = time.monotonic()
        logger.info("⚙️  Initializing InsightFace buffalo_l model...")
        _app = FaceAnalysis(name='buffalo_l', providers=['CPUExecutionProvider'])
        _app.prepare(ctx_id=0, det_size=(320, 320))  # Reduced for 2-3x speedup
        t_init = (time.monotonic() - t_init_start) * 1000
        
        logger.info(
            "✓ InsightFace initialized | providers=%s | ctx_id=0 (CPU) | init_time=%.1fms",
            _app.providers if hasattr(_app, 'providers') else ['CPUExecutionProvider'],
            t_init
        )
        
        # Check for GPU availability
        if 'CPUExecutionProvider' in (_app.providers if hasattr(_app, 'providers') else []):
            if 'CUDAExecutionProvider' not in (_app.providers if hasattr(_app, 'providers') else []):
                logger.warning(
                    "⚠️  InsightFace running on CPU (no GPU detected). "
                    "For production deployment, consider using GPU acceleration (CUDA/ROCm) "
                    "to improve recognition speed."
                )
        
        return _app
    except Exception as exc:
        _init_error = str(exc)
        logger.error("❌ InsightFace initialization failed: %s", exc)
        raise RuntimeError(f"Failed to initialize InsightFace: {exc}") from exc


def prewarm_model():
    """
    Pre-warm InsightFace model at app startup.
    
    Initializes the model and runs a dummy inference to ensure:
    1. Model weights are loaded into memory
    2. ONNX runtime is initialized
    3. First recognition request doesn't pay the initialization cost
    
    Should be called once during Flask app startup in create_app().
    """
    try:
        logger.info("🔥 Pre-warming InsightFace model...")
        import time
        t_start = time.monotonic()
        
        # Initialize model (downloads weights if needed)
        app = _get_insightface_app()
        
        # Create a dummy 320x320 black image for warm-up inference
        dummy_frame = np.zeros((320, 320, 3), dtype=np.uint8)
        
        # Run dummy inference to warm up ONNX runtime
        _ = app.get(dummy_frame)
        
        t_total = (time.monotonic() - t_start) * 1000
        logger.info("✓ InsightFace model pre-warmed successfully (%.1fms)", t_total)
        
    except Exception as exc:
        logger.error("❌ Model pre-warming failed: %s", exc)
        # Non-fatal - model will lazy-load on first request
        raise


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
        
        # Quality check 1: blur detection on raw decoded frame
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        blur_score = cv2.Laplacian(gray, cv2.CV_64F).var()
        if blur_score < 30:
            raise ValueError(
                f"Sample {idx}: image too blurry (score={blur_score:.0f}) "
                f"-- hold still and ensure good lighting"
            )

        # InsightFace detection & encoding (expects raw BGR input)
        faces = app.get(frame)
        faces = [f for f in faces if getattr(f, "det_score", 1.0) >= 0.6]

        if not faces:
            raise ValueError(f"Sample {idx}: no face detected -- face the camera directly")

        frame_area = frame.shape[0] * frame.shape[1]
        if len(faces) > 1:
            # Ignore tiny background detections/artifacts (< 2% of frame) when checking for multiple faces
            prominent_faces = [
                f for f in faces
                if ((int(f.bbox[2]) - int(f.bbox[0])) * (int(f.bbox[3]) - int(f.bbox[1]))) / frame_area >= 0.02
            ]
            if len(prominent_faces) > 1:
                raise ValueError(
                    f"Sample {idx}: multiple faces detected ({len(prominent_faces)}) "
                    f"-- ensure only one person is visible"
                )
            if prominent_faces:
                faces = prominent_faces

        face = max(
            faces,
            key=lambda f: (int(f.bbox[2]) - int(f.bbox[0])) * (int(f.bbox[3]) - int(f.bbox[1])),
        )

        # Quality check 2: face size (bbox area should be >= 6% of frame)
        bbox = face.bbox.astype(int)
        x1, y1, x2, y2 = bbox
        face_area = (x2 - x1) * (y2 - y1)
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
    Recognize faces in a frame using InsightFace with optional OpenCV pre-detection.
    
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
    import time
    t_start = time.monotonic()
    
    # Step 0: Get InsightFace model (cached after first call)
    t0 = time.monotonic()
    app = _get_insightface_app()
    t_model_load = (time.monotonic() - t0) * 1000
    
    # Step 1: Decode base64 JPEG to numpy array
    t1 = time.monotonic()
    try:
        img_data = base64.b64decode(image_b64)
    except Exception as exc:
        raise ValueError(f"Invalid base64 payload: {exc}") from exc
    
    np_arr = np.frombuffer(img_data, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Could not decode image")
    t_decode = (time.monotonic() - t1) * 1000
    
    # Step 1.5: OpenCV pre-detection (optional early rejection)
    t_prefilter_start = time.monotonic()
    from config import USE_OPENCV_PREFILTER
    if USE_OPENCV_PREFILTER:
        from services.image_quality import opencv_fast_face_check
        has_face = opencv_fast_face_check(frame)
        t_prefilter = (time.monotonic() - t_prefilter_start) * 1000
        
        if not has_face:
            t_total = (time.monotonic() - t_start) * 1000
            logger.info(
                "⏱️  TIMING (OpenCV rejected): model_load=%.1fms | decode=%.1fms | opencv_prefilter=%.1fms | TOTAL=%.1fms (InsightFace skipped)",
                t_model_load, t_decode, t_prefilter, t_total
            )
            return []
    else:
        t_prefilter = 0.0
    
    # Step 2: Detect faces and extract embeddings (InsightFace expects BGR)
    t2 = time.monotonic()
    faces = app.get(frame)
    t_detection = (time.monotonic() - t2) * 1000
    
    if not faces:
        t_total = (time.monotonic() - t_start) * 1000
        logger.info(
            "⏱️  TIMING (no faces): model_load=%.1fms | decode=%.1fms | opencv_prefilter=%.1fms | detection=%.1fms | TOTAL=%.1fms",
            t_model_load, t_decode, t_prefilter, t_detection, t_total
        )
        return []
    
    results = []
    t_matching_total = 0.0
    
    for face in faces:
        # Extract embedding (already computed by app.get())
        query_embedding = face.normed_embedding
        if query_embedding is None or query_embedding.shape[0] != 512:
            logger.warning("Face detected but embedding extraction failed")
            continue
        
        # Match against enrolled faces using cosine similarity
        t3 = time.monotonic()
        best_uid = None
        best_name = "Unknown"
        best_similarity = 0.0
        
        for user_id, (candidate_embedding, full_name) in enrolled_embeddings.items():
            similarity = compute_cosine_similarity(query_embedding, candidate_embedding)
            if similarity > best_similarity:
                best_similarity = similarity
                best_uid = user_id
                best_name = full_name
        
        t_matching = (time.monotonic() - t3) * 1000
        t_matching_total += t_matching
        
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
    
    t_total = (time.monotonic() - t_start) * 1000
    
    logger.info(
        "⏱️  TIMING: model_load=%.1fms | decode=%.1fms | opencv_prefilter=%.1fms | detection+embedding=%.1fms | "
        "matching=%.1fms (n=%d enrollments, %d faces) | TOTAL=%.1fms",
        t_model_load, t_decode, t_prefilter, t_detection, t_matching_total,
        len(enrolled_embeddings), len(results), t_total
    )
    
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
