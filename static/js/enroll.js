/**
 * static/js/enroll.js
 *
 * Webcam capture and form submission handler for the enrollment page.
 *
 * Reads configuration from window.ENROLL_CONFIG (injected by enroll.html):
 *   minSamples     {number}  Minimum face samples required (default 3)
 *   maxSamples     {number}  Maximum face samples allowed  (default 5)
 *   captureQuality {number}  JPEG quality 0-1             (default 0.85)
 *   apiUrl         {string}  Enrollment POST endpoint      (default '/api/enroll')
 *
 * Requirement coverage: 3.1, 3.2, 3.3, 3.9
 */

(function () {
  'use strict';

  /* -----------------------------------------------------------------------
     Configuration (with safe defaults if ENROLL_CONFIG is absent)
  ----------------------------------------------------------------------- */
  var cfg = window.ENROLL_CONFIG || {};
  var MIN_SAMPLES     = cfg.minSamples     || 3;
  var MAX_SAMPLES     = cfg.maxSamples     || 5;
  var JPEG_QUALITY    = cfg.captureQuality || 0.85;
  var API_URL         = cfg.apiUrl         || '/api/enroll';
  var MAX_FRAME_BYTES = 5 * 1024 * 1024;   // 5 MB cap per sample (Req 3.2)

  /* -----------------------------------------------------------------------
     DOM references
  ----------------------------------------------------------------------- */
  var video          = document.getElementById('webcam-video');
  var initLabel      = document.getElementById('webcam-initialising');
  var errorPanel     = document.getElementById('camera-error-panel');
  var retryCamBtn    = document.getElementById('retry-camera-btn');
  var captureBtn     = document.getElementById('capture-btn');
  var clearBtn       = document.getElementById('clear-samples-btn');
  var submitBtn      = document.getElementById('submit-btn');
  var nextStepBtn    = document.getElementById('next-step-btn');
  var backStepBtn    = document.getElementById('back-step-btn');
  var step1          = document.getElementById('enroll-step-1');
  var step2          = document.getElementById('enroll-step-2');
  var step2Preview   = document.getElementById('step2-preview');
  var thumbStrip     = document.getElementById('thumbnail-strip');
  var capturedData   = document.getElementById('captured-data');
  var sampleCounter  = document.getElementById('sample-counter');
  var consentBox     = document.getElementById('consent-checkbox');
  var reqConsent     = document.getElementById('req-consent');
  var reqSamples     = document.getElementById('req-samples');
  var enrollForm     = document.getElementById('enroll-form');

  /* -----------------------------------------------------------------------
     State
  ----------------------------------------------------------------------- */
  /** @type {string[]} Array of base64 JPEG data-URLs (one per captured sample) */
  var capturedSamples = [];

  /** @type {MediaStream|null} Active webcam stream */
  var activeStream = null;

  /* -----------------------------------------------------------------------
     Camera initialisation
  ----------------------------------------------------------------------- */

  /**
   * Request camera access and wire up the video element.
   * Called on page load and again when the user clicks "Retry Camera".
   * 
   * BROWSER BEHAVIOR NOTE (Issue #2):
   * Camera permissions are granted per-origin (localhost:5000), BUT different
   * pages may request permissions separately if:
   * - Different camera constraints are used (resolution, facingMode, etc.)
   * - getUserMedia is called with different parameters
   * - The browser's permission cache has expired
   * 
   * This is EXPECTED browser security behavior. Even if permission was granted
   * on the kiosk page, the enrollment page may request it again because:
   * 1. Kiosk uses {width: 1280, height: 720, facingMode: 'user'}
   * 2. Enroll uses {video: true} (default constraints)
   * 
   * To minimize re-prompting, both pages should use identical constraints.
   * However, some re-prompting is unavoidable due to browser security policies.
   */
  function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showCameraError();
      return;
    }

    // Show the "requesting..." label while the permission prompt is open
    if (initLabel) initLabel.style.display = '';
    if (errorPanel) errorPanel.style.display = 'none';
    if (video) video.style.display = '';

    // Use same constraints as kiosk to minimize permission re-prompts
    navigator.mediaDevices
      .getUserMedia({
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          facingMode: 'user'
        }
      })
      .then(function (stream) {
        activeStream = stream;
        video.srcObject = stream;
        video.onloadedmetadata = function () {
          video.play();
          // Start landmark loop once video is live
          // Hide initialising label once stream is live
          if (initLabel) initLabel.style.display = 'none';
          // Enable capture controls unless the sample cap is already reached
          // (Req 3.9 ?Eonly enabled when camera is available)
          var alreadyAtMax = capturedSamples.length >= MAX_SAMPLES;
          captureBtn.disabled = alreadyAtMax;
          captureBtn.setAttribute('aria-disabled', alreadyAtMax ? 'true' : 'false');
        };
      })
      .catch(function () {
        showCameraError();
      });
  }

  /**
   * Display the camera error panel and disable capture controls.
   * Requirements 3.9: camera unavailable - error panel shown, capture disabled.
   */
  function showCameraError() {
    if (initLabel) initLabel.style.display = 'none';
    if (video)     video.style.display = 'none';
    if (errorPanel) errorPanel.style.display = '';
    captureBtn.disabled = true;
    captureBtn.setAttribute('aria-disabled', 'true');
  }

  /* -----------------------------------------------------------------------
     computeBlurScore -- client-side Laplacian variance blur detection.
     Matches the server-side check in face_service.py so the user gets
     immediate feedback before the sample is accepted.
     Returns a variance score: higher = sharper. Threshold is 30.
  ----------------------------------------------------------------------- */
  function computeBlurScore(ctx, w, h) {
    var imageData = ctx.getImageData(0, 0, w, h);
    var data = imageData.data;
    var gray = new Float32Array(w * h);

    // Convert to grayscale
    for (var i = 0; i < w * h; i++) {
      gray[i] = 0.299 * data[i*4] + 0.587 * data[i*4+1] + 0.114 * data[i*4+2];
    }

    // Apply Laplacian kernel [0,1,0 / 1,-4,1 / 0,1,0] and compute variance
    var lap = new Float32Array(w * h);
    for (var y = 1; y < h - 1; y++) {
      for (var x = 1; x < w - 1; x++) {
        var idx = y * w + x;
        lap[idx] = gray[(y-1)*w+x] + gray[(y+1)*w+x] +
                   gray[y*w+(x-1)] + gray[y*w+(x+1)] -
                   4 * gray[idx];
      }
    }

    // Compute variance of Laplacian
    var sum = 0, sumSq = 0, n = w * h;
    for (var k = 0; k < n; k++) { sum += lap[k]; }
    var mean = sum / n;
    for (var k = 0; k < n; k++) { sumSq += (lap[k] - mean) * (lap[k] - mean); }
    return sumSq / n;
  }

  /* -----------------------------------------------------------------------
     Sample capture
  ----------------------------------------------------------------------- */

  /**
   * Capture one JPEG frame from the live video stream.
   *
   * Steps:
   *  1. Draw current video frame onto a hidden canvas.
   *  2. Export as JPEG blob (quality = JPEG_QUALITY).
   *  3. Guard: reject if blob exceeds 5 MB (Req 3.2).
   *  4. Convert to data-URL, store in capturedSamples[], add thumbnail.
   *  5. Update UI state.
   */
  function captureFrame() {
    if (capturedSamples.length >= MAX_SAMPLES) return;

    // Create an off-screen canvas at the video's natural resolution
    var canvas = document.createElement('canvas');
    canvas.width  = video.videoWidth  || 640;
    canvas.height = video.videoHeight || 480;
    var ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    // ---- Client-side blur check (Laplacian variance on grayscale) ----
    var blurScore = computeBlurScore(ctx, canvas.width, canvas.height);
    var BLUR_THRESHOLD = 30;
    if (blurScore < BLUR_THRESHOLD) {
      showToast(
        'Sample looks blurry (score ' + blurScore.toFixed(0) + '). ' +
        'Hold still and ensure good lighting, then try again.',
        'error'
      );
      // Flash the capture button red briefly to signal the rejection
      captureBtn.classList.add('blur-rejected');
      setTimeout(function() { captureBtn.classList.remove('blur-rejected'); }, 800);
      return;
    }

    // Export as JPEG data-URL
    var dataUrl = canvas.toDataURL('image/jpeg', JPEG_QUALITY);

    // Estimate byte size: base64 encodes ~4/3 bytes, subtract the header
    var base64Data = dataUrl.split(',')[1] || '';
    var approxBytes = Math.ceil(base64Data.length * 0.75);
    if (approxBytes > MAX_FRAME_BYTES) {
      showToast('Captured frame exceeds 5 MB. Please try again.', 'error');
      return;
    }

    // Store and display
    capturedSamples.push(dataUrl);
    addThumbnail(dataUrl, capturedSamples.length);
    updateUI();
  }

  /* -----------------------------------------------------------------------
     Thumbnail management
  ----------------------------------------------------------------------- */

  /**
   * Inject a thumbnail card for the newly captured sample.
   * @param {string} dataUrl  JPEG data-URL
   * @param {number} index    1-based sample number
   */
  function addThumbnail(dataUrl, index) {
    // Remove one placeholder slot if any remain
    var placeholder = thumbStrip.querySelector('.thumb-placeholder');
    if (placeholder) thumbStrip.removeChild(placeholder);

    var wrapper = document.createElement('div');
    wrapper.className = 'thumb-wrapper';
    wrapper.setAttribute('role', 'listitem');
    // Store index as a data attribute so the remove handler can find the sample
    wrapper.dataset.sampleIndex = String(index - 1); // 0-based array index

    var img = document.createElement('img');
    img.src = dataUrl;
    img.alt = 'Face sample ' + index;

    var badge = document.createElement('span');
    badge.className = 'thumb-badge';
    badge.textContent = index;

    var removeBtn = document.createElement('button');
    removeBtn.className = 'thumb-remove';
    removeBtn.type = 'button';
    removeBtn.setAttribute('aria-label', 'Remove sample ' + index);
    removeBtn.textContent = 'x';
    removeBtn.addEventListener('click', function () {
      removeSample(wrapper);
    });

    wrapper.appendChild(img);
    wrapper.appendChild(badge);
    wrapper.appendChild(removeBtn);
    thumbStrip.appendChild(wrapper);
  }

  /**
   * Remove a sample from the array and its thumbnail from the strip.
   * Re-numbers all remaining badges to stay sequential.
   * @param {HTMLElement} wrapper  The .thumb-wrapper element to remove
   */
  function removeSample(wrapper) {
    var arrayIndex = parseInt(wrapper.dataset.sampleIndex, 10);
    capturedSamples.splice(arrayIndex, 1);
    thumbStrip.removeChild(wrapper);

    // Re-index remaining thumbnails
    var remaining = thumbStrip.querySelectorAll('.thumb-wrapper');
    remaining.forEach(function (el, i) {
      el.dataset.sampleIndex = String(i);
      var badge = el.querySelector('.thumb-badge');
      if (badge) badge.textContent = String(i + 1);
      var btn = el.querySelector('.thumb-remove');
      if (btn) btn.setAttribute('aria-label', 'Remove sample ' + (i + 1));
    });

    // Restore a placeholder if we now have fewer than MAX_SAMPLES
    if (capturedSamples.length < MAX_SAMPLES) {
      var ph = document.createElement('div');
      ph.className = 'thumb-placeholder';
      ph.setAttribute('aria-hidden', 'true');
      ph.textContent = '+';
      // Insert before the first real thumb so placeholders stay on the right
      var firstThumb = thumbStrip.querySelector('.thumb-wrapper');
      if (firstThumb) {
        thumbStrip.insertBefore(ph, firstThumb);
      } else {
        thumbStrip.appendChild(ph);
      }
    }

    updateUI();
  }

  /**
   * Remove every sample and reset the thumbnail strip to its initial state.
   */
  function clearAllSamples() {
    capturedSamples = [];

    // Clear the strip entirely
    while (thumbStrip.firstChild) {
      thumbStrip.removeChild(thumbStrip.firstChild);
    }

    // Restore the three initial placeholder slots
    for (var i = 0; i < MIN_SAMPLES; i++) {
      var ph = document.createElement('div');
      ph.className = 'thumb-placeholder';
      ph.setAttribute('aria-hidden', 'true');
      ph.textContent = '+';
      thumbStrip.appendChild(ph);
    }

    updateUI();
  }

  /* -----------------------------------------------------------------------
     UI state management
  ----------------------------------------------------------------------- */

  /**
   * Synchronise all dynamic UI elements with the current capturedSamples[]
   * length and consent checkbox state.
   *
   * Controls updated:
   *  - #sample-counter text
   *  - #capture-btn disabled state (cap at MAX_SAMPLES)
   *  - #clear-samples-btn visibility
   *  - #req-consent badge class / text
   *  - #req-samples badge class / text
   *  - #submit-btn disabled state (enabled only when consent + MIN_SAMPLES met)
   */
  function updateUI() {
    var count       = capturedSamples.length;
    var hasConsent  = consentBox && consentBox.checked;
    var hasEnough   = count >= MIN_SAMPLES;
    var atMax       = count >= MAX_SAMPLES;
    var canSubmit   = hasConsent && hasEnough;

    // Sample counter badge
    if (sampleCounter) {
      sampleCounter.textContent = count + ' / ' + MAX_SAMPLES + ' samples';
      sampleCounter.className = atMax ? 'ready' : '';
    }

    // Capture button:
    //   - If camera hasn't started (button is currently disabled due to camera
    //     unavailability), leave it alone ?Edon't enable it here.
    //   - If camera IS running, control it purely by the sample cap.
    var cameraRunning = (activeStream !== null);
    if (cameraRunning) {
      captureBtn.disabled = atMax;
      captureBtn.setAttribute('aria-disabled', atMax ? 'true' : 'false');
    }

    // "Clear All" button ?Eshow only when there is at least one sample
    if (clearBtn) {
      clearBtn.style.display = count > 0 ? '' : 'none';
    }

    // Consent badge
    if (reqConsent) {
      if (hasConsent) {
        reqConsent.className = 'requirement requirement-ok';
        reqConsent.textContent = 'Consent OK';
      } else {
        reqConsent.className = 'requirement requirement-pending';
        reqConsent.textContent = 'Consent OK';
      }
    }

    // Samples badge
    if (reqSamples) {
      if (hasEnough) {
        reqSamples.className = 'requirement requirement-ok';
        reqSamples.textContent = count + ' / ' + MIN_SAMPLES + ' samples OK';
      } else {
        reqSamples.className = 'requirement requirement-pending';
        reqSamples.textContent = count + ' / ' + MIN_SAMPLES + ' samples OK';
      }
    }

    // Submit button
    submitBtn.disabled = !canSubmit;
    submitBtn.setAttribute('aria-disabled', canSubmit ? 'false' : 'true');

    // Next step button ?Eenabled once MIN_SAMPLES captured
    if (nextStepBtn) {
      nextStepBtn.disabled = !hasEnough;
      nextStepBtn.setAttribute('aria-disabled', hasEnough ? 'false' : 'true');
    }
  }

  /* -----------------------------------------------------------------------
     Form submission
  ----------------------------------------------------------------------- */

  /**
   * Intercept the enrollment form submit event.
   *
   * Validates:
   *  - Consent given (Req 3.3)
   *  - At least MIN_SAMPLES captured
   *  - All required text fields are non-empty (HTML5 validation)
   *
   * Serialises as JSON:
   *  {full_name, email, id_number, department, role, consent_given: 1,
   *   schedule_ids: [id1, id2, ...], samples: [base64DataUrl, ...]}
   *
   * Posts to API_URL (POST /api/enroll).
   */
  function handleSubmit(evt) {
    evt.preventDefault();

    // ---- Client-side guards ----
    if (!consentBox || !consentBox.checked) {
      showFieldError('consent-checkbox',
        'You must provide consent under RA 10173 before enrolling.');
      return;
    }

    if (capturedSamples.length < MIN_SAMPLES) {
      showToast(
        'Please capture at least ' + MIN_SAMPLES + ' face samples before submitting.',
        'error'
      );
      return;
    }

    // HTML5 validation (covers required / minlength / maxlength / type="email")
    if (!enrollForm.checkValidity()) {
      enrollForm.reportValidity();
      return;
    }

    // ---- Check if InsightFace model is downloaded (first-time setup) ----
    checkModelStatusAndEnroll();
  }

  /**
   * Check if InsightFace model exists, show download modal if needed, then enroll.
   */
  function checkModelStatusAndEnroll() {
    submitBtn.disabled = true;
    submitBtn.textContent = 'Checking...';

    fetch('/api/model-status', {
      method: 'GET',
      headers: { 'Content-Type': 'application/json' }
    })
      .then(function(response) {
        return response.json();
      })
      .then(function(data) {
        if (data.downloaded === false) {
          // Show download modal before enrollment
          showModelDownloadModal();
        }
        // Proceed with enrollment (modal will stay visible during download)
        performEnrollment();
      })
      .catch(function(err) {
        // Fallback: proceed with enrollment even if check fails
        logger.warning('Model status check failed, proceeding anyway:', err);
        performEnrollment();
      });
  }

  /**
   * Show the model download progress modal.
   */
  function showModelDownloadModal() {
    var modal = document.getElementById('model-download-modal');
    if (modal) {
      modal.style.display = 'flex';
      // Simulate progress bar (actual download is on backend, we can't track real progress)
      simulateDownloadProgress();
    }
  }

  /**
   * Hide the model download progress modal.
   */
  function hideModelDownloadModal() {
    var modal = document.getElementById('model-download-modal');
    if (modal) modal.style.display = 'none';
  }

  /**
   * Simulate download progress bar (60s timeout with smooth animation).
   */
  function simulateDownloadProgress() {
    var progressBar = document.getElementById('download-progress-bar');
    if (!progressBar) return;
    
    var progress = 0;
    var interval = setInterval(function() {
      progress += 1.67; // Reach 100% in 60 steps (60s)
      if (progress > 95) progress = 95; // Cap at 95% until actual completion
      progressBar.style.width = progress + '%';
    }, 1000);
    
    // Store interval ID so we can clear it on completion
    window._downloadProgressInterval = interval;
  }

  /**
   * Complete the progress bar animation and hide modal.
   */
  function completeDownloadProgress() {
    var progressBar = document.getElementById('download-progress-bar');
    if (progressBar) progressBar.style.width = '100%';
    
    if (window._downloadProgressInterval) {
      clearInterval(window._downloadProgressInterval);
      window._downloadProgressInterval = null;
    }
    
    // Hide modal after brief delay
    setTimeout(function() {
      hideModelDownloadModal();
    }, 800);
  }

  /**
   * Perform the actual enrollment API call.
   */
  function performEnrollment() {

  /**
   * Perform the actual enrollment API call.
   */
  function performEnrollment() {
    // ---- Build payload ----
    var fullName   = document.getElementById('full-name').value.trim();
    var email      = document.getElementById('email').value.trim();
    var idNumber   = document.getElementById('id-number').value.trim();
    var department = document.getElementById('department').value.trim();
    var role       = document.getElementById('role').value;
    
    // Collect all checked schedule IDs
    var scheduleIds = [];
    document.querySelectorAll('.schedule-checkbox:checked').forEach(function(cb) {
      scheduleIds.push(parseInt(cb.value));
    });

    // Strip the data-URL prefix — send only the raw base64 content
    var samplesBase64 = capturedSamples.map(function (url) {
      return url.split(',')[1] || url;
    });

    var payload = {
      full_name:     fullName,
      email:         email,
      id_number:     idNumber,
      department:    department,
      role:          role,
      schedule_ids:  scheduleIds,  // Changed from schedule_id to schedule_ids array
      consent_given: 1,
      samples:       samplesBase64
    };

    // ---- Submit ----
    submitBtn.disabled = true;
    submitBtn.textContent = 'Enrolling...';
    showLoading('Enrolling user... this may take a few seconds.');

    fetch(API_URL, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(payload)
    })
      .then(function (response) {
        return response.json().then(function (data) {
          return { ok: response.ok, status: response.status, data: data };
        });
      })
      .then(function (result) {
        // Complete download progress if modal was shown
        completeDownloadProgress();
        
        if (result.ok) {
          handleEnrollSuccess(result.data);
        } else {
          handleEnrollError(result.data, result.status);
        }
      })
      .catch(function (err) {
        // Complete download progress on error too
        completeDownloadProgress();
        
        // Network / parse error
        hideLoading();
        showToast('Network error: ' + (err.message || 'Could not reach server.'), 'error');
        resetSubmitButton();
      });
  }

  /**
   * Handle a successful enrollment response (HTTP 200/201).
   * @param {Object} data  Parsed JSON response body
   */
  function handleEnrollSuccess(data) {
    var name = data.full_name || 'User';
    hideLoading();
    showToast(name + ' enrolled successfully!', 'success');

    // Reset form, samples, and return to Step 1 for the next enrollment
    enrollForm.reset();
    clearAllSamples();
    resetSubmitButton();
    goToStep1();
    updateUI();
  }

  /**
   * Handle an enrollment error response (HTTP 4xx/5xx).
   * Surfaces specific field errors from the API where possible.
   * @param {Object} data    Parsed JSON error body
   * @param {number} status  HTTP status code
   */
  function handleEnrollError(data, status) {
    var message = (data && data.error) ? data.error : 'Enrollment failed (HTTP ' + status + ').';
    hideLoading();
    // Surface field-level errors if the API provides them
    if (data && data.field) {
      showFieldError(data.field, message);
    } else {
      showToast(message, 'error');
    }

    resetSubmitButton();
  }

  /**
   * Restore the submit button to its pre-submit label and correct disabled state.
   */
  function resetSubmitButton() {
    submitBtn.textContent = 'Enroll User';
    updateUI();  // let updateUI decide the disabled state
  }

  /* -----------------------------------------------------------------------
     Validation helpers
  ----------------------------------------------------------------------- */

  /**
   * Mark a specific form field as invalid and display an error message.
   * @param {string} fieldId    ID of the input element
   * @param {string} message    Error text
   */
  function showFieldError(fieldId, message) {
    var field = document.getElementById(fieldId);
    var errorEl = document.getElementById(fieldId + '-error');
    if (field) {
      field.classList.add('is-invalid');
      field.addEventListener('input', function clearErr() {
        field.classList.remove('is-invalid');
        if (errorEl) errorEl.textContent = '';
        field.removeEventListener('input', clearErr);
      }, { once: true });
    }
    if (errorEl) {
      errorEl.textContent = message;
    } else {
      // Fallback: show a toast if no dedicated error element exists
      showToast(message, 'error');
    }
  }

  /* -----------------------------------------------------------------------
     Toast helper
     Uses the global showToast() defined in base.html when available;
     falls back to a simple alert so enroll.js works standalone in tests.
  ----------------------------------------------------------------------- */
  function showToast(message, type) {
    if (typeof window.showToast === 'function') {
      window.showToast(message, type);
    } else {
      // Minimal fallback ?Eshould never reach this in production
      alert('[' + (type || 'info').toUpperCase() + '] ' + message);
    }
  }

  /* -----------------------------------------------------------------------
     Event wiring
  ----------------------------------------------------------------------- */

  // Capture button
  captureBtn.addEventListener('click', function () {
    if (!captureBtn.disabled) captureFrame();
  });

  // Clear-all button
  if (clearBtn) {
    clearBtn.addEventListener('click', function () {
      clearAllSamples();
    });
  }

  // Retry camera button
  if (retryCamBtn) {
    retryCamBtn.addEventListener('click', function () {
      // Stop any existing stream before retrying
      if (activeStream) {
        activeStream.getTracks().forEach(function (t) { t.stop(); });
        activeStream = null;
      }
      startCamera();
    });
  }

  // Consent checkbox ?Ere-evaluate submit eligibility on every change
  if (consentBox) {
    consentBox.addEventListener('change', updateUI);
  }

  // Form submit handler
  if (enrollForm) {
    enrollForm.addEventListener('submit', handleSubmit);
  }

  /* -----------------------------------------------------------------------
     Wizard step navigation
  ----------------------------------------------------------------------- */

  // Step indicators
  var stepInd1 = document.getElementById('step-ind-1');
  var stepInd2 = document.getElementById('step-ind-2');

  function goToStep1() {
    if (step1) step1.style.display = '';
    if (step2) step2.style.display = 'none';
    if (stepInd1) stepInd1.classList.add('active');
    if (stepInd2) stepInd2.classList.remove('active');
    // Restart camera when returning to Step 1
    if (!activeStream) startCamera();
  }

  function goToStep2() {
    if (step1) step1.style.display = 'none';
    if (step2) step2.style.display = '';
    if (stepInd1) stepInd1.classList.remove('active');
    if (stepInd2) stepInd2.classList.add('active');
    // Stop camera to free CPU for encoding
    if (activeStream) {
      activeStream.getTracks().forEach(function (t) { t.stop(); });
      activeStream = null;
      if (video) video.srcObject = null;
    }
    if (step2Preview) {
      while (step2Preview.firstChild) {
        step2Preview.removeChild(step2Preview.firstChild);
      }
      capturedSamples.forEach(function (dataUrl, i) {
        var img = document.createElement('img');
        img.src = dataUrl;
        img.alt = 'Face sample ' + (i + 1);
        step2Preview.appendChild(img);
      });
    }
  }

  if (nextStepBtn) {
    nextStepBtn.addEventListener('click', function () {
      if (capturedSamples.length >= MIN_SAMPLES) goToStep2();
    });
  }

  if (backStepBtn) {
    backStepBtn.addEventListener('click', function () {
      goToStep1();
    });
  }

  /* -----------------------------------------------------------------------
     Bootstrap
  ----------------------------------------------------------------------- */

  // Initialise UI badges (all pending, no samples, no consent)
  updateUI();

  // Live blur meter -- updates every 500ms so user can see sharpness in real time
  var blurIndicator = document.getElementById('blur-indicator');
  setInterval(function() {
    if (!video || video.readyState < 2 || !blurIndicator) return;
    var c = document.createElement('canvas');
    c.width = 160; c.height = 120;  // small sample for speed
    var cx = c.getContext('2d');
    cx.drawImage(video, 0, 0, c.width, c.height);
    var score = computeBlurScore(cx, c.width, c.height);
    if (score >= 30) {
      blurIndicator.textContent = 'Sharpness: Good (' + score.toFixed(0) + ')';
      blurIndicator.style.color = 'var(--color-success, #22c55e)';
    } else if (score >= 15) {
      blurIndicator.textContent = 'Sharpness: Fair (' + score.toFixed(0) + ') -- hold still';
      blurIndicator.style.color = '#f59e0b';
    } else {
      blurIndicator.textContent = 'Sharpness: Poor (' + score.toFixed(0) + ') -- hold still';
      blurIndicator.style.color = '#ef4444';
    }
  }, 500);

  // Start the webcam stream
  startCamera();

  /* -----------------------------------------------------------------------
     Exit guard -- warn when leaving the page while on Step 2
  ----------------------------------------------------------------------- */
  var onStep2 = false;
  var pendingNavUrl = null;

  // Track which step is active
  var _origGoToStep2 = goToStep2;
  goToStep2 = function() { onStep2 = true;  _origGoToStep2(); };
  var _origGoToStep1 = goToStep1;
  goToStep1 = function() { onStep2 = false; _origGoToStep1(); };

  // Browser close / refresh / address bar navigation
  window.addEventListener('beforeunload', function(e) {
    if (!onStep2) return;
    e.preventDefault();
    e.returnValue = '';
  });

  // Intercept navbar and all internal link clicks when on Step 2
  document.addEventListener('click', function(e) {
    if (!onStep2) return;
    var link = e.target.closest('a[href]');
    if (!link) return;
    var href = link.getAttribute('href');
    if (!href || href === '#' || href.startsWith('javascript')) return;
    // Allow the "Schedule Maker" link (opens new tab)
    if (link.target === '_blank') return;
    e.preventDefault();
    pendingNavUrl = link.href;
    showExitConfirm();
  }, true);

  function showExitConfirm() {
    var modal = document.getElementById('enroll-exit-modal');
    if (modal) modal.style.display = 'flex';
  }

  function hideExitConfirm() {
    var modal = document.getElementById('enroll-exit-modal');
    if (modal) modal.style.display = 'none';
    pendingNavUrl = null;
  }

  // Wire up the confirm modal buttons (added to enroll.html)
  var exitConfirmBtn = document.getElementById('enroll-exit-confirm');
  var exitCancelBtn  = document.getElementById('enroll-exit-cancel');

  if (exitConfirmBtn) {
    exitConfirmBtn.addEventListener('click', function() {
      onStep2 = false;
      hideExitConfirm();
      if (pendingNavUrl) {
        window.location.href = pendingNavUrl;
      }
    });
  }

  if (exitCancelBtn) {
    exitCancelBtn.addEventListener('click', function() {
      hideExitConfirm();
    });
  }

})();
