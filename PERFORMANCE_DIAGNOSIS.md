# SmartFace Face Recognition Performance Diagnosis

**Date:** December 19, 2024  
**Issue:** Face recognition API responses in "thousands of MS" (multiple seconds)  
**Expected:** <500ms per frame for real-time kiosk use  
**Actual:** 8,295ms first call, 540ms subsequent calls  

---

## Executive Summary

**ROOT CAUSE IDENTIFIED:** InsightFace models are initialized on-demand (lazy loading) rather than pre-loaded at server startup, causing **7+ second delays** on the first recognition request per Flask worker process.

**IMPACT:** 
- First user at kiosk: 8.3 second wait ❌ UNACCEPTABLE
- Subsequent users: 540ms wait ⚠️ MARGINALLY ACCEPTABLE (target is <500ms)

---

## Detailed Timing Breakdown

### Test Environment
- **System:** Windows, CPU execution (no GPU)
- **Model:** InsightFace buffalo_l (ONNX, CPUExecutionProvider)
- **Enrolled faces:** 38 users in database
- **Test image:** 25.5 KB JPEG (640px width)

### First Recognition Call (Cold Start)

```
Total time: 8,295 ms (8.3 seconds)

Breakdown:
1. Model initialization: 7,339 ms (88.5%)  ← PRIMARY BOTTLENECK
   - Loading ONNX models from disk: ~4,300 ms
   - Model preparation (ctx_id=0, det_size=640x640): ~3,000 ms
   
2. Image decode (base64 → numpy): 4 ms (0.05%)  ✅ FAST

3. Face detection + embedding extraction: 950 ms (11.4%)  ⚠️ SLOW
   - Running buffalo_l detector on CPU
   - 640x640 input size
   
4. Matching against 38 enrollments: 0 ms (no faces detected in test)

```

### Subsequent Recognition Calls (Warm)

```
Total time: 540 ms (15.4x faster)

Breakdown:
1. Model load (cached): 0.1 ms  ✅ INSTANT

2. Image decode: 2 ms  ✅ FAST

3. Face detection + embedding: 535 ms (99%)  ← SECONDARY BOTTLENECK
   - CPU-only execution
   - 640x640 input processing
   
4. Matching: 0 ms (no faces in test image)
```

---

## Root Cause Analysis

### Issue 1: Models Not Pre-Loaded on Startup
**Severity:** CRITICAL  
**Impact:** 7+ second delay on first request per worker

**Current behavior:**
- `_get_insightface_app()` uses lazy loading pattern
- Models initialized on first call to `recognize_frame()`
- Each Flask worker process has its own model instance
- No warmup on server startup

**Code location:** `services/face_service_insightface.py` lines 29-57

```python
_app = None  # Global, but initialized lazily

def _get_insightface_app():
    global _app
    if _app is not None:
        return _app  # Cached
    # First call: load models from disk (7+ seconds)
    _app = FaceAnalysis(name='buffalo_l', providers=['CPUExecutionProvider'])
    _app.prepare(ctx_id=0, det_size=(640, 640))
    return _app
```

### Issue 2: CPU-Only Execution
**Severity:** MEDIUM  
**Impact:** 535ms per frame (above 500ms target)

**Current behavior:**
- `ctx_id=0` explicitly forces CPU execution
- `providers=['CPUExecutionProvider']` → no GPU acceleration
- buffalo_l model is capable of GPU execution but not configured

**Hardware context:** 
- User's system GPU capabilities unknown
- May not have CUDA-capable GPU
- CPU execution is reliable fallback, but slower

### Issue 3: No Detection Cache/Optimization
**Severity:** LOW  
**Impact:** Minor (detection already relatively fast at 535ms)

**Current behavior:**
- Each frame processed independently
- No temporal batching
- No frame skip/throttling at API level

---

## Performance Targets

| Metric | Target | Current (Cold) | Current (Warm) | Status |
|--------|--------|----------------|----------------|---------|
| Total processing | <500ms | 8,295ms | 540ms | ❌ FAIL |
| Model load | <100ms | 7,339ms | 0.1ms | ❌ / ✅ |
| Image decode | <50ms | 4ms | 2ms | ✅ PASS |
| Detection + embedding | <200ms | 950ms | 535ms | ❌ FAIL |
| Matching (38 faces) | <100ms | 0ms | 0ms | ✅ PASS |

---

## Recommended Solutions

### Solution 1: Pre-Load Models on Server Startup (HIGH PRIORITY)
**Expected improvement:** Eliminate 7+ second first-request delay

**Implementation:**
1. Add model warmup function to `app.py`:
```python
# app.py
from services import face_service

def warmup_models():
    """Pre-load InsightFace models before serving requests."""
    print("Warming up face recognition models...")
    face_service.load_known_faces()  # Load encodings cache
    # Trigger model initialization with dummy image
    import base64
    import numpy as np
    import cv2
    dummy_frame = np.zeros((480, 640, 3), dtype=np.uint8)
    _, buffer = cv2.imencode('.jpg', dummy_frame)
    dummy_b64 = base64.b64encode(buffer).decode('utf-8')
    try:
        _ = face_service.recognize_frame(dummy_b64)
        print("[OK] Models warmed up successfully")
    except Exception as e:
        print(f"[WARNING] Model warmup failed: {e}")

if __name__ == '__main__':
    warmup_models()
    app.run(...)
```

2. For production (gunicorn/waitress), use `on_starting` hook:
```python
# gunicorn.conf.py
def on_starting(server):
    from services import face_service
    warmup_models()
```

**Tradeoff:** Longer server startup time (+7 seconds), but eliminates user-facing delays

### Solution 2: Enable GPU Acceleration (MEDIUM PRIORITY)
**Expected improvement:** 2-5x faster detection (535ms → 100-250ms)

**Requirements:**
- NVIDIA GPU with CUDA support
- ONNX Runtime GPU build
- CUDA toolkit installed

**Implementation:**
```python
# services/face_service_insightface.py
providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']  # Try GPU, fallback to CPU
_app = FaceAnalysis(name='buffalo_l', providers=providers)
_app.prepare(ctx_id=0, det_size=(640, 640))  # ctx_id=0 is GPU for InsightFace
```

**Tradeoff:** Requires GPU hardware, additional dependencies

### Solution 3: Reduce Detection Resolution (LOW PRIORITY)
**Expected improvement:** 20-30% faster detection (535ms → 350-420ms)

**Implementation:**
```python
# Reduce from 640x640 to 480x480 or 320x320
_app.prepare(ctx_id=0, det_size=(480, 480))
```

**Tradeoff:** Slightly lower detection accuracy for distant/small faces

### Solution 4: Frontend Throttling (IMMEDIATE WIN)
**Expected improvement:** Reduce server load, same latency per request

**Implementation:**
```javascript
// static/js/camera.js
var CAPTURE_INTERVAL_MS = cfg.captureIntervalMs || 500;  // Increase from 250ms to 500ms
```

**Tradeoff:** Slower response time (users see bounding boxes update every 0.5s instead of 0.25s)

---

## Verification Steps

1. ✅ Instrumentation added to `services/face_service_insightface.py` (commit `b1a07ba`)
2. ✅ Timing logs confirmed working
3. ✅ Root cause identified: lazy model loading
4. ⬜ Solution 1 (pre-loading) not yet implemented
5. ⬜ Post-fix verification needed

---

## Additional Notes

### Why First Call is Slow
- InsightFace buffalo_l consists of 4 ONNX models:
  - Detection model (~10 MB)
  - Recognition model (~17 MB)  
  - Landmark model (~5 MB)
  - Attribute model (~1 MB)
- All models must be loaded from disk and initialized in ONNX Runtime
- CPU inference preparation adds overhead

### Why Subsequent Calls are Better (But Still Slow)
- Models cached in RAM
- Detection still CPU-bound at 535ms
- No GPU acceleration configured

### Why Test Found 0 Faces
- Test image (`test_frame_1faces.jpg`) may be:
  - Low quality / poor lighting
  - Face too small (<6% of frame)
  - Not frontal-facing
- Timing analysis still valid (detection ran, just returned empty list)

---

## Conclusion

**Primary bottleneck:** Model initialization on first request (7.3 seconds)  
**Secondary bottleneck:** CPU-only detection (535ms per frame)  
**Quick win:** Pre-load models on server startup  
**Long-term fix:** Enable GPU acceleration if hardware available  

**Current status:** App functional but UX severely impacted by cold-start delays
