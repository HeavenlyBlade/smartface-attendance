# Manual Test Guide: Multi-Face Recognition

**System:** SmartFace Attendance System  
**Feature:** Multi-Face Detection & Recognition  
**Test Date:** _____________  
**Tester:** _____________  
**Version:** _____________

---

## Test Environment Setup

### Prerequisites
1. **Hardware Requirements:**
   - Webcam with minimum 720p resolution
   - Computer with stable performance (CPU: i5 or better recommended)
   - Good lighting conditions

2. **Software Setup:**
   - Navigate to: `C:\Users\Asus\Desktop\SmartFace`
   - Activate virtual environment if needed
   - Start Flask app: `python app.py`
   - Verify server starts successfully on port 5000

3. **Browser Setup:**
   - Open Chrome or Edge (recommended for best performance)
   - Navigate to: `http://localhost:5000/kiosk`
   - Open Developer Tools (F12)
   - Switch to **Console** tab (for performance logs)
   - Switch to **Network** tab (for API call monitoring)

4. **Test Data:**
   - Ensure at least 2-3 users are enrolled in the system
   - Have enrolled users available for testing
   - Clear test data if needed: Access database via admin panel or SQLite client

### Pre-Test Verification
- [ ] Flask server running without errors
- [ ] Kiosk page loads successfully
- [ ] Webcam permission granted
- [ ] Video feed displays in browser
- [ ] At least 2-3 enrolled users available
- [ ] Console shows no JavaScript errors
- [ ] Network tab shows successful `/recognize` API calls

---

## Test 1: Single Face Detection

### Objective
Verify that the system can detect and recognize a single face with optimal performance.

### Procedure
1. Position **one enrolled person** in front of the webcam
2. Stand at normal distance (approximately 1-2 meters)
3. Face the camera directly with good lighting
4. Observe the kiosk interface and console output
5. Stand still for 5 seconds
6. Record observations

### Expected Results
- ✅ **Green bounding box** appears around the face instantly
- ✅ **Name label** displays clearly above or below the box
- ✅ **Console output** shows:
  - `activeFaces.length = 1`
  - Recognition time: **< 200ms**
  - Face detection confidence (if logged)
- ✅ **Bounding box** follows head movements smoothly (60fps)
- ✅ **No flickering** or box disappearance
- ✅ **Attendance logged** after recognition

### Pass/Fail Criteria
- **PASS:** All expected results met, recognition time < 200ms
- **FAIL:** Box flickers, name incorrect, or recognition time > 500ms

### Test Data to Record

| Metric | Expected | Actual | Pass/Fail |
|--------|----------|--------|-----------|
| Recognition time | < 200ms | _____ | ☐ |
| Box appearance | Instant | _____ | ☐ |
| Name accuracy | 100% | _____ | ☐ |
| Frame rate | 60fps | _____ | ☐ |
| Attendance logged | Yes | _____ | ☐ |

### Screenshots Required
- [ ] Single face with bounding box and name label
- [ ] Console output showing timing
- [ ] Network tab showing API response time

### Notes
_Record any observations, issues, or anomalies:_

```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Test 2: Two Faces Simultaneous Detection

### Objective
Verify that the system can detect and recognize two faces **simultaneously** without cycling between them.

### Procedure
1. Position **two enrolled persons** side-by-side in front of the webcam
2. Both should be at similar distances from the camera
3. Ensure both faces are fully visible and well-lit
4. Stand still for 10 seconds
5. Observe if both bounding boxes appear **at the same time**
6. Check console for `activeFaces.length` value
7. Monitor for any flickering or cycling behavior

### Expected Results
- ✅ **Two green bounding boxes** appear simultaneously (not one-at-a-time)
- ✅ **Both names** displayed clearly and readable
- ✅ **Console output** shows:
  - `activeFaces.length = 2`
  - Recognition time: **< 300ms**
  - Both faces logged in `activeFaces` array
- ✅ **No cycling** between faces (both should stay visible)
- ✅ **No flickering** or disappearing boxes
- ✅ **Smooth tracking** if either person moves
- ✅ **Both attendances logged** (check cooldown period)

### Pass/Fail Criteria
- **PASS:** Both boxes visible simultaneously, recognition time < 300ms, no cycling
- **FAIL:** Boxes cycle between faces, only one visible at a time, or flickering occurs

### Test Data to Record

| Metric | Expected | Actual | Pass/Fail |
|--------|----------|--------|-----------|
| Recognition time | < 300ms | _____ | ☐ |
| Simultaneous boxes | 2 boxes | _____ | ☐ |
| Both names visible | Yes | _____ | ☐ |
| Cycling behavior | None | _____ | ☐ |
| Frame rate | 60fps | _____ | ☐ |
| Both attendances logged | Yes | _____ | ☐ |

### Critical Test: Verify No Cycling
**This is the most important test for multi-face functionality.**

**Observation checklist:**
- [ ] Both boxes appear within same frame
- [ ] Both boxes remain visible for entire 10-second period
- [ ] No alternating disappearance/reappearance
- [ ] No single box jumping between two positions
- [ ] Console shows consistent `activeFaces.length = 2`

### Screenshots Required
- [ ] Both faces with bounding boxes and labels visible simultaneously
- [ ] Console output showing `activeFaces.length = 2`
- [ ] Network tab showing API responses for both faces
- [ ] Attendance records showing both check-ins

### Notes
_Record any observations, especially cycling behavior:_

```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Test 3: Three Face Detection

### Objective
Verify that the system can handle three simultaneous faces while maintaining performance.

### Procedure
1. Position **three enrolled persons** in front of the webcam
2. Arrange in a triangle or line formation
3. Ensure all faces are visible and well-lit
4. Stand still for 15 seconds
5. Observe rendering performance and frame rate
6. Check console for performance metrics

### Expected Results
- ✅ **Three green bounding boxes** appear simultaneously
- ✅ **All three names** visible and readable (may overlap - check positioning)
- ✅ **Console output** shows:
  - `activeFaces.length = 3`
  - Recognition time: **< 500ms**
  - All three faces in `activeFaces` array
- ✅ **Frame rate remains smooth** (aim for 60fps, minimum 30fps acceptable)
- ✅ **No lag or stuttering** in video feed
- ✅ **All three attendances logged** correctly

### Pass/Fail Criteria
- **PASS:** All three boxes visible, recognition time < 500ms, frame rate ≥ 30fps
- **FAIL:** Frame rate drops below 30fps, boxes flicker excessively, or system becomes unresponsive

### Test Data to Record

| Metric | Expected | Actual | Pass/Fail |
|--------|----------|--------|-----------|
| Recognition time | < 500ms | _____ | ☐ |
| Simultaneous boxes | 3 boxes | _____ | ☐ |
| All names visible | Yes | _____ | ☐ |
| Frame rate | ≥ 30fps | _____ | ☐ |
| UI responsiveness | Smooth | _____ | ☐ |
| All attendances logged | Yes | _____ | ☐ |

### Performance Monitoring
**Monitor these console metrics:**
- API call frequency: Should be ~1 call per second
- Recognition processing time per face
- Canvas rendering time
- JavaScript execution time per frame

### Screenshots Required
- [ ] All three faces with bounding boxes visible
- [ ] Console output showing `activeFaces.length = 3`
- [ ] Performance metrics from console
- [ ] All three attendance records

### Stress Test Variation
Repeat the test with:
- [ ] Different camera angles
- [ ] People at varying distances
- [ ] Partial overlapping positions

### Notes
_Record performance observations and any degradation:_

```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Test 4: Movement Tracking

### Objective
Verify that bounding boxes track face movements smoothly without lag.

### Procedure
1. Start with one enrolled person in frame
2. Perform the following movements slowly:
   - **Left to right** across the frame
   - **Forward and backward** (changing distance)
   - **Up and down** (varying height)
   - **Head rotation** (turn face left/right, up/down)
3. Repeat with two people moving simultaneously
4. Observe bounding box behavior during movement
5. Test box disappearance timing when leaving frame

### Expected Results
- ✅ **Bounding box follows face smoothly** at 60fps
- ✅ **No lag or stuttering** during movement
- ✅ **Box resizes correctly** when distance changes
- ✅ **Name label remains readable** during movement
- ✅ **Box disappears after 1 second** when person leaves frame
- ✅ **Box reappears immediately** when person re-enters frame
- ✅ **Multiple boxes track independently** when multiple people move

### Pass/Fail Criteria
- **PASS:** Smooth tracking at 60fps, 1s disappearance timeout works
- **FAIL:** Visible lag, jerky movement, or boxes persist after leaving frame

### Test Data to Record

| Movement Type | Tracking Quality | Lag Observed | Pass/Fail |
|---------------|------------------|--------------|-----------|
| Left-right pan | _____ | _____ | ☐ |
| Forward-back | _____ | _____ | ☐ |
| Up-down | _____ | _____ | ☐ |
| Head rotation | _____ | _____ | ☐ |
| Exit frame | _____ | _____ | ☐ |
| Re-enter frame | _____ | _____ | ☐ |

### Box Disappearance Test
1. Stand in frame until recognized
2. Quickly step out of frame
3. Use stopwatch or count seconds
4. Verify box disappears after exactly 1 second
5. **Expected:** Box fades or removes after 1s, not immediately

| Test Run | Disappearance Time | Pass/Fail |
|----------|-------------------|-----------|
| Run 1 | _____ seconds | ☐ |
| Run 2 | _____ seconds | ☐ |
| Run 3 | _____ seconds | ☐ |

### Screenshots/Video Required
- [ ] Screenshot showing smooth tracking during movement
- [ ] (Optional) Screen recording of tracking behavior

### Notes
_Record any tracking issues or latency:_

```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Test 5: Attendance Logging

### Objective
Verify that attendance records are created correctly for multiple simultaneous faces with proper cooldown/debounce.

### Procedure

#### Part A: Clear Previous Data
1. Access the database (use SQLite browser or admin panel)
2. Run query:
   ```sql
   DELETE FROM attendance WHERE date = date('now');
   ```
3. Verify deletion: `SELECT COUNT(*) FROM attendance WHERE date = date('now');` should return `0`

#### Part B: Simultaneous Check-In Test
1. Have **two enrolled users** stand at kiosk simultaneously
2. Wait for recognition (both boxes should appear)
3. Wait 5 seconds after recognition
4. Both users step away
5. Query database:
   ```sql
   SELECT user_id, full_name, time_in, date 
   FROM attendance 
   WHERE date = date('now') 
   ORDER BY time_in;
   ```

#### Part C: Cooldown/Debounce Test
1. Immediately have the same two users return to frame
2. Wait 10 seconds
3. Query database again
4. Verify no duplicate entries within cooldown period (should be 5 minutes based on requirements)

#### Part D: Staggered Entry Test
1. Clear today's attendance again
2. Person A stands in frame, gets recognized
3. Wait 10 seconds
4. Person A steps away
5. Person B stands in frame, gets recognized
6. Wait 10 seconds
7. Query database to verify both entries

### Expected Results

**Part B - Simultaneous:**
- ✅ **Two attendance records** created
- ✅ **Both have correct user_id and full_name**
- ✅ **time_in values** within same second (or max 2-second difference)
- ✅ **date = today's date**
- ✅ **time_out is NULL** (not set yet)
- ✅ **No duplicate entries**

**Part C - Cooldown:**
- ✅ **No new records created** (cooldown prevents duplicates)
- ✅ **Existing time_in remains unchanged**
- ✅ **System should show message** like "Already checked in" (verify UI feedback)

**Part D - Staggered:**
- ✅ **Two separate records** with different timestamps
- ✅ **time_in values** differ by ~10 seconds
- ✅ **Both entries complete and accurate**

### Pass/Fail Criteria
- **PASS:** All attendance records accurate, cooldown works, no duplicates
- **FAIL:** Missing records, duplicates within cooldown, incorrect timestamps

### Test Data to Record

**Part B Results:**
| User ID | Full Name | Time In | Date | Pass/Fail |
|---------|-----------|---------|------|-----------|
| _____ | _____ | _____ | _____ | ☐ |
| _____ | _____ | _____ | _____ | ☐ |

**Time difference between entries:** _____ seconds

**Part C Results:**
- [ ] No duplicate created after immediate re-entry
- [ ] Cooldown period: _____ minutes (expected: 5 minutes)
- [ ] UI shows "Already checked in" message: Yes / No

**Part D Results:**
| Entry | User | Time In | Time Difference | Pass/Fail |
|-------|------|---------|-----------------|-----------|
| First | _____ | _____ | N/A | ☐ |
| Second | _____ | _____ | _____ sec | ☐ |

### Database Queries to Run

```sql
-- View today's attendance
SELECT user_id, full_name, time_in, time_out, date 
FROM attendance 
WHERE date = date('now') 
ORDER BY time_in;

-- Check for duplicates within 30 seconds (old debounce period)
SELECT user_id, COUNT(*) as count
FROM attendance 
WHERE date = date('now')
GROUP BY user_id
HAVING count > 1;

-- Verify cooldown period (should show gap of 5 minutes between same user)
SELECT user_id, full_name, time_in, 
       LAG(time_in) OVER (PARTITION BY user_id ORDER BY time_in) as previous_time_in,
       (strftime('%s', time_in) - strftime('%s', LAG(time_in) OVER (PARTITION BY user_id ORDER BY time_in))) as seconds_diff
FROM attendance 
WHERE date = date('now');
```

### Screenshots Required
- [ ] Database query results showing simultaneous entries
- [ ] Console logs during attendance creation
- [ ] UI feedback for "already checked in" scenario

### Notes
_Record database state and any anomalies:_

```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Test 6: Browser Performance Analysis

### Objective
Deep dive into browser rendering performance to identify bottlenecks and ensure smooth operation.

### Procedure

#### Part A: Chrome DevTools Performance Profile
1. Open Chrome DevTools (F12)
2. Navigate to **Performance** tab
3. Click **Record** button (or Ctrl+E)
4. Perform the following for 15 seconds:
   - Have 2-3 people stand at kiosk
   - People should move slightly (not static)
   - Ensure faces are being recognized
5. Click **Stop** button
6. Wait for profile to process
7. Analyze the results

#### Part B: Console Performance Metrics
1. Switch to **Console** tab
2. Enable verbose logging if available
3. Run the kiosk for 30 seconds with 2-3 faces
4. Record console output for:
   - Recognition API call times
   - Frame processing times
   - Canvas rendering times
   - Any warning or error messages

#### Part C: Network Performance
1. Switch to **Network** tab
2. Filter by **XHR** or **Fetch** requests
3. Monitor `/recognize` endpoint calls
4. Record:
   - Request frequency
   - Response times
   - Payload sizes
   - Any failed requests

### Expected Results

**Performance Profile:**
- ✅ **Frame rate:** Consistently 60fps (green line in performance profile)
- ✅ **JavaScript execution:** < 16ms per frame (to maintain 60fps)
- ✅ **Canvas rendering:** Smooth, no jank (yellow bars should be short)
- ✅ **Main thread:** Not blocked for extended periods
- ✅ **Memory:** No continuous growth (no memory leaks)
- ✅ **GPU usage:** Reasonable (if monitored)

**Console Metrics:**
- ✅ Recognition time: < 300ms per face
- ✅ Frame processing: < 10ms
- ✅ Canvas drawing: < 5ms
- ✅ No continuous error messages

**Network Metrics:**
- ✅ `/recognize` called ~1 time per second
- ✅ Response time: < 200ms
- ✅ Payload size: Reasonable (base64 image ~100-500KB)
- ✅ No 500 errors or failed requests
- ✅ No request queuing or delays

### Pass/Fail Criteria
- **PASS:** Frame rate ≥ 55fps consistently, no memory leaks, API responses < 300ms
- **FAIL:** Frame rate drops below 30fps, memory continuously grows, or frequent API failures

### Test Data to Record

**Frame Rate Analysis:**
| Time Period | Min FPS | Avg FPS | Max FPS | Pass/Fail |
|-------------|---------|---------|---------|-----------|
| 0-5 seconds | _____ | _____ | _____ | ☐ |
| 5-10 seconds | _____ | _____ | _____ | ☐ |
| 10-15 seconds | _____ | _____ | _____ | ☐ |

**JavaScript Execution:**
| Metric | Expected | Actual | Pass/Fail |
|--------|----------|--------|-----------|
| Avg execution time per frame | < 16ms | _____ | ☐ |
| Max execution time | < 50ms | _____ | ☐ |
| Long tasks (>50ms) count | 0 | _____ | ☐ |

**Memory Usage:**
| Time | Heap Size | Pass/Fail |
|------|-----------|-----------|
| Start | _____ MB | ☐ |
| After 1 min | _____ MB | ☐ |
| After 2 min | _____ MB | ☐ |
| After 5 min | _____ MB | ☐ |

**Growth rate:** _____ MB/minute (should be ~0 after initial load)

**Network Performance:**
| Metric | Expected | Actual | Pass/Fail |
|--------|----------|--------|-----------|
| Request frequency | ~1 req/sec | _____ | ☐ |
| Avg response time | < 200ms | _____ | ☐ |
| Max response time | < 500ms | _____ | ☐ |
| Failed requests | 0 | _____ | ☐ |

### Performance Profile Analysis Checklist
- [ ] No red bars (long tasks) in flame chart
- [ ] Green FPS line stays at top (60fps)
- [ ] No yellow triangles (warnings)
- [ ] Memory graph is relatively flat (no continuous growth)
- [ ] Main thread not blocked for >100ms at any point
- [ ] Rendering events are brief and regular

### Screenshots Required
- [ ] Performance profile overview (15-second recording)
- [ ] Flame chart showing JavaScript execution
- [ ] Memory timeline graph
- [ ] Network waterfall showing API calls
- [ ] Console output with timing logs

### Identify Bottlenecks
_If performance is poor, identify the slowest components:_

**Potential bottlenecks:**
- [ ] Video capture frame rate
- [ ] Canvas drawing operations
- [ ] API call latency
- [ ] Face recognition processing
- [ ] JavaScript event handling
- [ ] DOM manipulation
- [ ] Other: _____________

### Notes
_Record detailed performance observations:_

```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Test 7: Edge Cases and Stress Testing

### Objective
Test the system's robustness under challenging conditions and edge cases.

### Test 7A: Partially Occluded Faces

**Procedure:**
1. Person A stands in frame, fully visible
2. Person B stands partially behind Person A (face 50% visible)
3. Observe recognition behavior
4. Try different occlusion levels: 25%, 50%, 75%

**Expected:**
- ✅ Fully visible face recognized correctly
- ✅ Partially occluded face (25-50%) may be recognized
- ⚠️ Heavily occluded face (>50%) may not be recognized (acceptable)
- ✅ No false positives or misidentification

| Occlusion Level | Recognized | Correct Name | Pass/Fail |
|-----------------|------------|--------------|-----------|
| 0% (full face) | _____ | _____ | ☐ |
| 25% occluded | _____ | _____ | ☐ |
| 50% occluded | _____ | _____ | ☐ |
| 75% occluded | _____ | _____ | ☐ |

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Test 7B: Face at Frame Edge

**Procedure:**
1. Stand with face partially out of frame (edge detection)
2. Test all four edges: left, right, top, bottom
3. Slowly move into frame
4. Observe when recognition starts

**Expected:**
- ✅ Recognition starts when >50% of face is visible
- ✅ No false detections for partial faces
- ✅ Smooth transition as face enters frame

| Edge Position | Recognition Triggers | Accurate | Pass/Fail |
|---------------|---------------------|----------|-----------|
| Left edge | _____ | _____ | ☐ |
| Right edge | _____ | _____ | ☐ |
| Top edge | _____ | _____ | ☐ |
| Bottom edge | _____ | _____ | ☐ |

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Test 7C: Different Distances

**Procedure:**
1. Person A stands close to camera (~0.5m)
2. Person B stands far from camera (~3m)
3. Both should be in frame simultaneously
4. Observe if both are recognized

**Expected:**
- ✅ Close face recognized (but may be too large)
- ✅ Far face recognized (if features are visible)
- ⚠️ Very far faces (>4m) may not be recognized (acceptable)
- ✅ System handles mixed distances gracefully

| Distance | Face Size in Frame | Recognized | Pass/Fail |
|----------|-------------------|------------|-----------|
| 0.5m (very close) | _____ | _____ | ☐ |
| 1.0m (normal) | _____ | _____ | ☐ |
| 2.0m (far) | _____ | _____ | ☐ |
| 3.0m (very far) | _____ | _____ | ☐ |

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Test 7D: Rapid Movement

**Procedure:**
1. Person makes quick movements: jumping, ducking, spinning
2. Observe if bounding box keeps up
3. Check for box jitter or lag

**Expected:**
- ✅ Box attempts to track rapid movements
- ⚠️ May lag slightly during very fast movement (acceptable)
- ✅ No crashes or errors
- ✅ Box recovers when movement stops

**Observations:**
```
_____________________________________________________________
_____________________________________________________________
```

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Test 7E: Low Light Conditions

**Procedure:**
1. Dim the room lights (simulate evening/night conditions)
2. Test with 1-2 people
3. Observe recognition accuracy and speed

**Expected:**
- ⚠️ Recognition may be slower or less accurate (acceptable)
- ✅ System should still attempt detection
- ✅ No crashes or freezing
- 📋 Document minimum light level for acceptable performance

**Light Level:** _____ lux (if measurable) or _____ (description: very dark, dim, moderate)

| Light Level | Recognized | Speed | Accuracy | Pass/Fail |
|-------------|------------|-------|----------|-----------|
| Bright | _____ | _____ | _____ | ☐ |
| Moderate | _____ | _____ | _____ | ☐ |
| Dim | _____ | _____ | _____ | ☐ |
| Very dark | _____ | _____ | _____ | ☐ |

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Test 7F: Accessories and Variations

**Procedure:**
Test recognition with:
1. Person wearing **glasses** (if not enrolled with glasses)
2. Person wearing **hat or cap**
3. Person with **different hairstyle**
4. Person with **facial hair** (if not enrolled with beard)
5. Person wearing **face mask** (partial coverage)

**Expected:**
- ✅ Minor variations (glasses, hat) should still be recognized
- ⚠️ Major variations (mask covering nose/mouth) may fail (acceptable)
- ✅ No false positives

| Variation | Recognized | Correct Name | Pass/Fail |
|-----------|------------|--------------|-----------|
| Glasses | _____ | _____ | ☐ |
| Hat/cap | _____ | _____ | ☐ |
| Different hair | _____ | _____ | ☐ |
| Facial hair | _____ | _____ | ☐ |
| Face mask | _____ | _____ | ☐ |

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Test 7G: Stress Test - Maximum Faces

**Procedure:**
1. Gather as many enrolled people as possible (aim for 4-5+)
2. All stand in frame simultaneously
3. Observe system behavior and performance

**Expected:**
- ⚠️ System may slow down with >3 faces (monitor frame rate)
- ✅ No crashes or errors
- ✅ Attempts to recognize all faces (may not be simultaneous)
- 📋 Document maximum number of faces handled gracefully

**Results:**
- Number of people tested: _____
- Faces recognized simultaneously: _____
- Frame rate during test: _____ fps
- Recognition time: _____ ms
- System behavior: _____________

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Test 7H: Unknown Faces

**Procedure:**
1. Have a **non-enrolled person** stand in front of kiosk
2. Observe system behavior
3. Check if any false positive recognition occurs

**Expected:**
- ✅ Face detected (box appears) but **no name label** or shows "Unknown"
- ✅ No false match to enrolled user
- ✅ No attendance record created
- ✅ System handles gracefully

**Results:**
- Box appears: Yes / No
- Label shows: _____________
- False positive: Yes / No
- Attendance created: Yes / No

**Pass/Fail:** ☐ PASS ☐ FAIL

---

### Edge Cases Summary

| Test Case | Result | Critical Issues | Pass/Fail |
|-----------|--------|-----------------|-----------|
| 7A: Occlusion | _____ | _____ | ☐ |
| 7B: Frame edge | _____ | _____ | ☐ |
| 7C: Distance | _____ | _____ | ☐ |
| 7D: Rapid movement | _____ | _____ | ☐ |
| 7E: Low light | _____ | _____ | ☐ |
| 7F: Accessories | _____ | _____ | ☐ |
| 7G: Max faces | _____ | _____ | ☐ |
| 7H: Unknown | _____ | _____ | ☐ |

**Overall Edge Case Testing:** ☐ PASS ☐ FAIL

### Notes
_Document any critical edge cases that cause failures:_

```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Test Results Summary

### Overall Test Results

| Test Section | Status | Critical Issues | Recommendation |
|-------------|--------|-----------------|----------------|
| Test 1: Single Face | ☐ PASS ☐ FAIL | _____ | _____ |
| Test 2: Two Faces | ☐ PASS ☐ FAIL | _____ | _____ |
| Test 3: Three Faces | ☐ PASS ☐ FAIL | _____ | _____ |
| Test 4: Movement | ☐ PASS ☐ FAIL | _____ | _____ |
| Test 5: Attendance | ☐ PASS ☐ FAIL | _____ | _____ |
| Test 6: Performance | ☐ PASS ☐ FAIL | _____ | _____ |
| Test 7: Edge Cases | ☐ PASS ☐ FAIL | _____ | _____ |

### Key Performance Metrics

| Metric | Target | Achieved | Status |
|--------|--------|----------|--------|
| Single face recognition time | < 200ms | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |
| Two faces recognition time | < 300ms | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |
| Three faces recognition time | < 500ms | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |
| Frame rate (1 face) | 60fps | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |
| Frame rate (2 faces) | 60fps | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |
| Frame rate (3 faces) | ≥30fps | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |
| Attendance logging accuracy | 100% | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |
| Cooldown period enforcement | 5 min | _____ | ☐ ✅ ☐ ⚠️ ☐ ❌ |

**Legend:** ✅ Met target | ⚠️ Below target but acceptable | ❌ Failed

### Critical Issues Found

**Priority 1 (Blocking - Must Fix):**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

**Priority 2 (High - Should Fix):**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

**Priority 3 (Medium - Nice to Fix):**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

**Priority 4 (Low - Future Enhancement):**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

### Screenshots and Recordings

**Collected Evidence:**
- [ ] Single face detection screenshot
- [ ] Two simultaneous faces screenshot (critical test)
- [ ] Three simultaneous faces screenshot
- [ ] Performance profile recording
- [ ] Console logs screenshot
- [ ] Network tab screenshot
- [ ] Database query results
- [ ] Edge case examples (at least 3)
- [ ] (Optional) Video recording of multi-face tracking

**Evidence Location:** _____________________________________________

### Recommendations

**Immediate Actions Required:**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

**Performance Optimizations:**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

**Feature Enhancements:**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

**Code Quality Improvements:**
```
1. _____________________________________________________________
2. _____________________________________________________________
3. _____________________________________________________________
```

### System Readiness Assessment

**Is the multi-face recognition system ready for production?**

☐ **YES** - All tests passed, performance meets targets, no critical issues

☐ **YES with minor fixes** - Passes all critical tests, minor issues documented and acceptable

☐ **NO - needs fixes** - Critical issues found that must be resolved before production

☐ **NO - major rework needed** - Fundamental issues requiring significant changes

**Justification:**
```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

### Additional Notes

**Testing Environment Details:**
- **Date:** _____________
- **Time:** _____________
- **Tester:** _____________
- **Browser:** _____________
- **OS:** _____________
- **Camera model:** _____________
- **Lighting conditions:** _____________
- **Number of enrolled users available:** _____
- **Flask server version:** _____________
- **Any special configuration:** _____________

**Observations and Comments:**
```
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
_____________________________________________________________
```

---

## Appendix A: Quick Reference Commands

### Database Queries

**View today's attendance:**
```sql
SELECT user_id, full_name, time_in, time_out, date 
FROM attendance 
WHERE date = date('now') 
ORDER BY time_in;
```

**Clear today's attendance:**
```sql
DELETE FROM attendance WHERE date = date('now');
```

**Check for duplicate entries:**
```sql
SELECT user_id, full_name, COUNT(*) as count
FROM attendance 
WHERE date = date('now')
GROUP BY user_id
HAVING count > 1;
```

**View all enrolled users:**
```sql
SELECT id, full_name, email FROM users ORDER BY full_name;
```

### Console Commands

**Clear console:**
```javascript
console.clear()
```

**Manual performance measurement:**
```javascript
// Start timing
console.time('recognition');
// ... recognition happens ...
console.timeEnd('recognition');
```

**Check activeFaces array:**
```javascript
console.log('Active faces:', activeFaces);
console.log('Count:', activeFaces.length);
```

### Browser DevTools Shortcuts

- **Open DevTools:** `F12` or `Ctrl+Shift+I`
- **Console tab:** `Ctrl+Shift+J`
- **Performance tab:** `Ctrl+Shift+E` then click Record
- **Network tab:** `Ctrl+Shift+E`
- **Clear console:** `Ctrl+L`
- **Reload page:** `F5` or `Ctrl+R`
- **Hard reload:** `Ctrl+Shift+R`

---

## Appendix B: Troubleshooting

### Common Issues and Solutions

**Issue: Webcam not working**
- Check browser permissions (camera access)
- Verify no other app is using webcam
- Reload page and grant permission
- Try different browser (Chrome recommended)

**Issue: No bounding boxes appear**
- Check console for JavaScript errors
- Verify Flask server is running
- Check Network tab for failed API calls
- Verify enrolled users exist in database
- Check camera feed is displaying

**Issue: Boxes flicker or cycle between faces**
- **This is the key issue being tested**
- Document exact behavior in Test 2
- Check console for `activeFaces.length` value
- Verify API response includes all detected faces
- May indicate frontend rendering issue

**Issue: Slow recognition (>1 second delay)**
- Check CPU usage on server
- Verify model is loaded (first run may download)
- Check network latency in Network tab
- Consider reducing image quality/size sent to API
- Check if multiple API calls are queued

**Issue: Attendance not logging**
- Verify user is enrolled
- Check cooldown period hasn't been triggered
- Examine console for API errors
- Check database connection
- Verify attendance endpoint is working

**Issue: Browser freezes or becomes unresponsive**
- Too many faces in frame (>5)
- Check Performance tab for bottlenecks
- May need to optimize canvas rendering
- Check for memory leaks
- Try reducing frame rate or image quality

---

## Appendix C: Test Execution Checklist

**Before Testing:**
- [ ] Flask server running
- [ ] Database accessible
- [ ] At least 2-3 enrolled users available
- [ ] Good lighting setup
- [ ] Camera positioned correctly
- [ ] Browser DevTools open
- [ ] Screen recording software ready (optional)
- [ ] Stopwatch or timer ready
- [ ] This test guide printed or on second screen

**During Testing:**
- [ ] Record all metrics accurately
- [ ] Take screenshots at each step
- [ ] Note any unexpected behavior immediately
- [ ] Keep console logs visible
- [ ] Monitor performance continuously
- [ ] Test each scenario 2-3 times for consistency

**After Testing:**
- [ ] Save all screenshots to organized folder
- [ ] Export performance profiles
- [ ] Save database query results
- [ ] Complete all summary sections
- [ ] Review notes for clarity
- [ ] Compile evidence package
- [ ] Submit test report to development team

---

## Document Version History

| Version | Date | Tester | Changes |
|---------|------|--------|---------|
| 1.0 | _____ | _____ | Initial test guide created |
| _____ | _____ | _____ | _____ |
| _____ | _____ | _____ | _____ |

---

**END OF MANUAL TEST GUIDE**

*This guide is designed to comprehensively test the multi-face recognition system. Follow each test methodically and record all observations. The most critical test is Test 2 (simultaneous two-face detection) - this verifies that the cycling issue has been resolved.*
