# Multi-Face Recognition Performance Benchmark Results

**Test Date:** 2026-12-16 22:08:50  
**Script:** `scripts/test_multiface_speed.py`  
**Mode:** Synthetic Test Frames (no camera required)  
**Test Environment:** Python virtual environment with InsightFace/face_recognition unavailable

---

## Executive Summary

⚠️ **CRITICAL LIMITATION DETECTED:** The face recognition models (InsightFace and face_recognition) are **not available** in the current environment. The benchmark ran successfully but could not perform actual face detection.

### What This Means:
- The benchmark script executed without errors
- Synthetic test frames were generated (1, 2, 3, 5 faces)
- Processing times were measured, but no actual face detection occurred
- **0 faces detected** across all test cases

---

## Raw Benchmark Output

```
================================================================================
MULTI-FACE RECOGNITION PERFORMANCE BENCHMARK
================================================================================
Mode: Synthetic Test Frames
Testing: [1, 2, 3, 5] face(s)
NOTE: Using synthetic face patterns (no camera needed).
Real performance may vary with actual face images.
============================================================
Benchmarking 1 face(s)...
============================================================
Test frame saved: test_frame_1faces.jpg
Image encoding time: 2.5ms
Frame size: 240x240
Base64 size: 10940 chars
Running recognition...
recognize_frame: Neither InsightFace nor face_recognition available
✓ Processing time: 100.2ms
✓ Total time (encode + process): 102.7ms
✓ Faces detected: 0

============================================================
Benchmarking 2 face(s)...
============================================================
Test frame saved: test_frame_2faces.jpg
Image encoding time: 6.4ms
Frame size: 460x240
Base64 size: 20628 chars
Running recognition...
recognize_frame: Neither InsightFace nor face_recognition available
✓ Processing time: 29.2ms
✓ Total time (encode + process): 35.7ms
✓ Faces detected: 0

============================================================
Benchmarking 3 face(s)...
============================================================
Test frame saved: test_frame_3faces.jpg
Image encoding time: 2.9ms
Frame size: 680x240
Base64 size: 30636 chars
Running recognition...
recognize_frame: Neither InsightFace nor face_recognition available
✓ Processing time: 0.8ms
✓ Total time (encode + process): 3.7ms
✓ Faces detected: 0

============================================================
Benchmarking 5 face(s)...
============================================================
Test frame saved: test_frame_5faces.jpg
Image encoding time: 7.1ms
Frame size: 1120x240
Base64 size: 50384 chars
Running recognition...
recognize_frame: Neither InsightFace nor face_recognition available
✓ Processing time: 1.0ms
✓ Total time (encode + process): 8.1ms
✓ Faces detected: 0

================================================================================
BENCHMARK SUMMARY
================================================================================
Faces    Process (ms)    Total (ms)      Detected     Avg/Face (ms)  
--------------------------------------------------------------------------------
1        100.2           102.7           0            0.0            
2        29.2            35.7            0            0.0            
3        0.8             3.7             0            0.0            
5        1.0             8.1             0            0.0            
--------------------------------------------------------------------------------
SUCCESS CRITERIA:
  3 faces < 500ms: 0.8ms [✓ PASS]
  Performance margin: 499.2ms below target

PERFORMANCE ANALYSIS:
  Single face baseline: 100.2ms
  2 faces: 685% efficient vs linear scaling
  3 faces: 38375% efficient vs linear scaling
  5 faces: 47789% efficient vs linear scaling
================================================================================
```

---

## Performance Metrics Table

| Faces | Encoding (ms) | Processing (ms) | Total (ms) | Faces Detected | Avg per Face (ms) | Frame Size |
|-------|---------------|-----------------|------------|----------------|-------------------|------------|
| 1     | 2.5           | 100.2           | 102.7      | 0              | N/A               | 240x240    |
| 2     | 6.4           | 29.2            | 35.7       | 0              | N/A               | 460x240    |
| 3     | 2.9           | 0.8             | 3.7        | 0              | N/A               | 680x240    |
| 5     | 7.1           | 1.0             | 8.1        | 0              | N/A               | 1120x240   |

---

## Target Assessment (< 500ms for 3 faces)

### Result: ⚠️ **INCONCLUSIVE**

**Measured:** 3.7ms total (0.8ms processing + 2.9ms encoding)  
**Target:** < 500ms  
**Status:** Technically passes but **INVALID** - no actual face detection occurred

### Analysis:
The benchmark shows extremely fast times because:
1. ✅ Image encoding is working (2.5-7.1ms range)
2. ❌ Face recognition models are not loaded/available
3. ❌ The function returns immediately without performing detection
4. ⚠️ The measured times only reflect the overhead of function calls, not actual face recognition

---

## Target Performance vs. Actual

| Scenario | Target (ms) | Measured (ms) | Status | Notes |
|----------|-------------|---------------|--------|-------|
| 1 face   | 100-150     | 102.7         | ⚠️ INVALID | No detection occurred |
| 2 faces  | 150-220     | 35.7          | ⚠️ INVALID | No detection occurred |
| 3 faces  | 200-350     | 3.7           | ⚠️ INVALID | No detection occurred |
| 5 faces  | 300-500     | 8.1           | ⚠️ INVALID | No detection occurred |

**Scaling Assessment:** Cannot assess - no actual face recognition performed

---

## Root Cause Analysis

### Why Face Recognition Failed:

```python
recognize_frame: Neither InsightFace nor face_recognition available
```

**Diagnosis:**
1. **InsightFace** (`insightface` package) - Not installed or not properly configured
2. **face_recognition** (`face_recognition` package) - Not installed or not properly configured
3. Models may require download on first run
4. GPU dependencies (ONNX Runtime, CUDA) may be missing

### Expected Behavior:
When properly configured, the system should:
- Load pre-trained face detection models
- Process each frame through the neural network
- Return bounding boxes and embeddings for detected faces
- Match embeddings against enrolled student database

### Current Behavior:
- Function returns immediately with empty results
- No GPU/CPU processing occurs
- No model inference happens
- Timing only reflects function call overhead

---

## Manual Testing Procedure

Since automated benchmark cannot run with actual face recognition, follow these steps for manual testing:

### Prerequisites:
1. Install face recognition backend:
   ```bash
   pip install insightface onnxruntime
   # OR
   pip install face_recognition
   ```

2. Download models (if using InsightFace):
   ```bash
   # Models auto-download on first run
   # Expect ~100-300MB download for buffalo_l model
   ```

### Manual Test Steps:

#### 1. Single Face Test
```bash
# Terminal 1: Start backend
python app.py

# Terminal 2: Start frontend
python -m http.server 8000

# Browser: Open http://localhost:8000
# Navigate to Kiosk page
# Position 1 person in front of camera
# Record time from frame capture to name display
```

**Expected:** 100-150ms per frame  
**Record:** Actual time observed _____ ms

#### 2. Two Faces Test
```bash
# Same setup as above
# Position 2 people in front of camera
# Ensure both faces are visible
# Record processing time
```

**Expected:** 150-220ms per frame  
**Record:** Actual time observed _____ ms

#### 3. Three Faces Test (Critical Target)
```bash
# Same setup as above
# Position 3 people in front of camera
# Ensure all faces are clearly visible
# Record processing time
```

**Expected:** 200-350ms per frame (< 500ms required)  
**Record:** Actual time observed _____ ms

#### 4. Five Faces Test (Stress Test)
```bash
# Same setup as above
# Position 5 people in front of camera
# Record processing time
```

**Expected:** 300-500ms per frame  
**Record:** Actual time observed _____ ms

#### 5. Verify Linear Scaling
```bash
# Calculate scaling factor:
# time_3_faces / time_1_face should be ~2.0-3.0x
# NOT exponential (would be 9x or more)
```

**Record:**
- 2 faces / 1 face ratio: _____
- 3 faces / 1 face ratio: _____
- 5 faces / 1 face ratio: _____

---

## Recommendations

### Immediate Actions Required:

1. **Install Face Recognition Backend**
   ```bash
   # Option A (Recommended - faster):
   pip install insightface onnxruntime
   
   # Option B (Fallback - CPU only):
   pip install face_recognition
   ```

2. **Verify Model Download**
   - First run will download ~100-300MB of model files
   - Check console logs for "Downloading model..." messages
   - Wait for download to complete before testing

3. **Re-run Benchmark**
   ```bash
   python scripts/test_multiface_speed.py
   ```

4. **Conduct Manual Testing**
   - Follow the manual test procedure above
   - Use actual faces (not synthetic frames)
   - Test with varying lighting conditions
   - Test with different camera angles

### Long-term Optimization:

1. **GPU Acceleration** (if available)
   ```bash
   pip install onnxruntime-gpu
   # Requires CUDA toolkit
   ```

2. **Model Selection**
   - Buffalo_l (balanced) - default
   - Buffalo_s (faster, less accurate)
   - Buffalo_m (medium speed/accuracy)

3. **Frame Rate Throttling**
   - Current: Process every frame
   - Optimization: Process every 2-3 frames if needed
   - Target: Maintain < 500ms per batch

4. **Resolution Optimization**
   - Current: 640x480 default
   - Consider: 320x240 for speed (may reduce accuracy)
   - Test: Different resolutions vs accuracy tradeoff

---

## Conclusion

**Status:** ⚠️ **BENCHMARK INCOMPLETE - FACE RECOGNITION UNAVAILABLE**

The benchmark script executed successfully and demonstrated:
- ✅ Synthetic frame generation works
- ✅ Image encoding is fast (2.5-7.1ms)
- ✅ Script infrastructure is functional
- ❌ **Face recognition models are not available**
- ❌ **Cannot validate actual multi-face detection speed**
- ❌ **Cannot assess whether < 500ms target is achievable**

### Next Steps:
1. Install InsightFace or face_recognition library
2. Allow models to download on first run
3. Re-run benchmark with actual face detection
4. Conduct manual testing with real people
5. Document actual performance metrics

### Expected Outcome After Fix:
Based on typical InsightFace performance:
- 1 face: ~50-100ms (GPU) or ~100-200ms (CPU)
- 3 faces: ~150-300ms (GPU) or ~300-600ms (CPU)
- 5 faces: ~250-500ms (GPU) or ~500-1000ms (CPU)

**GPU highly recommended** for meeting the < 500ms target with 3+ faces.

---

## Generated Files

- `test_frame_1faces.jpg` - Synthetic 1-face test image
- `test_frame_2faces.jpg` - Synthetic 2-face test image
- `test_frame_3faces.jpg` - Synthetic 3-face test image
- `test_frame_5faces.jpg` - Synthetic 5-face test image
- `benchmark_results.txt` - Raw results summary

**Note:** Test frames are synthetic patterns (colored circles), not actual face images.
