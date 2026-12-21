/**
 * static/js/camera.js  -- SmartFace Kiosk
 * High-speed, responsive recognition loop + smooth rAF bounding box overlay
 */
(function () {
  'use strict';

  var cfg = window.KIOSK_CONFIG || {};
  var BRIGHTNESS_THRESHOLD = cfg.brightnessThreshold !== undefined ? cfg.brightnessThreshold : 50;
  var RECOGNIZE_URL        = cfg.recognizeUrl    || '/api/recognize';
  var CAPTURE_QUALITY      = cfg.captureQuality  || 0.72;
  var CAPTURE_INTERVAL_MS  = cfg.captureIntervalMs || 250;
  var TARGET_WIDTH         = 640;
  
  // Performance monitoring
  var perfHistory = [];
  var PERF_HISTORY_SIZE = 10;
  var lastPerfWarningTime = 0;

  /* DOM */
  var video             = document.getElementById('kiosk-video');
  var overlayCanvas     = document.getElementById('overlay-canvas');
  var cameraErrorPanel  = document.getElementById('camera-error-panel');
  var brightnessWarning = document.getElementById('brightness-warning');
  var faceStatus        = document.getElementById('face-status');
  var kioskLastName     = document.getElementById('kiosk-last-name');
  var kioskIdleText     = document.getElementById('kiosk-idle-text');
  var successAudio      = document.getElementById('success-audio');
  var failAudio         = document.getElementById('fail-audio');
  var overlayCtx        = overlayCanvas ? overlayCanvas.getContext('2d') : null;

  /* Capture state */
  var processing             = false;
  var audioPlaying           = false;
  var captureTimeout         = null;
  var currentAbortController = null;
  var isStopped              = false;

  /* Audio debounce state */
  var lastSuccessAudioTime = 0;
  var lastSuccessAudioUid  = null;
  var lastFailAudioTime    = 0;

  /* Bounding box state -- updated by server, drawn every rAF frame */
  var activeFaces = [];  // Array of {box, label, color, userId, timestamp}
  var BOX_TIMEOUT_MS = 1000;  // Reduce to 1s (box fades if no update)

  /* -----------------------------------------------------------------------
     Canvas helpers
  ----------------------------------------------------------------------- */
  function syncCanvasSize() {
    if (!overlayCanvas || !video) return;
    var rect = video.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      if (overlayCanvas.width  !== Math.round(rect.width))  overlayCanvas.width  = Math.round(rect.width);
      if (overlayCanvas.height !== Math.round(rect.height)) overlayCanvas.height = Math.round(rect.height);
    }
  }

  /* -----------------------------------------------------------------------
     drawBox -- clear canvas and redraw all bounding boxes + labels every rAF frame
  ----------------------------------------------------------------------- */
  function drawBox() {
    requestAnimationFrame(drawBox);
    if (!overlayCtx || !overlayCanvas || !video) return;

    syncCanvasSize();
    overlayCtx.clearRect(0, 0, overlayCanvas.width, overlayCanvas.height);

    var now = Date.now();

    // Draw all active faces
    activeFaces.forEach(function(faceData) {
      if ((now - faceData.timestamp) >= BOX_TIMEOUT_MS) return;

      var fw = faceData.box.frameW || video.videoWidth || 640;
      var fh = faceData.box.frameH || video.videoHeight || 480;
      var scaleX = overlayCanvas.width  / fw;
      var scaleY = overlayCanvas.height / fh;

      var pad = 12;
      /* Mirror x to match CSS scaleX(-1) on video */
      var rawL = faceData.box.left  * scaleX;
      var rawR = faceData.box.right * scaleX;
      var x    = overlayCanvas.width - rawR - pad;
      var y    = faceData.box.top * scaleY - pad;
      var w    = (rawR - rawL) + pad * 2;
      var h    = (faceData.box.bottom - faceData.box.top) * scaleY + pad * 2;

      /* Smooth rounded box stroke */
      overlayCtx.save();
      overlayCtx.strokeStyle = faceData.color;
      overlayCtx.lineWidth   = 3;
      overlayCtx.shadowColor = faceData.color;
      overlayCtx.shadowBlur  = 8;

      if (overlayCtx.roundRect) {
        overlayCtx.beginPath();
        overlayCtx.roundRect(x, y, w, h, 8);
        overlayCtx.stroke();
      } else {
        overlayCtx.strokeRect(x, y, w, h);
      }
      overlayCtx.restore();

      /* Label -- drawn in unmirrored coords for crystal clarity */
      if (faceData.label) {
        overlayCtx.save();
        overlayCtx.font         = 'bold 16px Inter, system-ui, -apple-system, sans-serif';
        overlayCtx.textBaseline = 'middle';
        overlayCtx.textAlign    = 'left';

        var lx = Math.max(x, 4);
        var ly = Math.max(y - 18, 16);
        var tm = overlayCtx.measureText(faceData.label);
        var bgW = tm.width + 16;
        var bgH = 26;

        overlayCtx.fillStyle = 'rgba(15, 23, 42, 0.85)';
        overlayCtx.strokeStyle = faceData.color;
        overlayCtx.lineWidth = 1.5;

        if (overlayCtx.roundRect) {
          overlayCtx.beginPath();
          overlayCtx.roundRect(lx, ly - bgH / 2, bgW, bgH, 6);
          overlayCtx.fill();
          overlayCtx.stroke();
        } else {
          overlayCtx.fillRect(lx, ly - bgH / 2, bgW, bgH);
          overlayCtx.strokeRect(lx, ly - bgH / 2, bgW, bgH);
        }

        overlayCtx.fillStyle = '#ffffff';
        overlayCtx.fillText(faceData.label, lx + 8, ly);
        overlayCtx.restore();
      }
    });
  }

  /* -----------------------------------------------------------------------
     Brightness check
  ----------------------------------------------------------------------- */
  function computeMeanBrightness(pixels) {
    var sum = 0, len = pixels.length;
    for (var i = 0; i < len; i += 4) {
      sum += (pixels[i] * 0.299 + pixels[i + 1] * 0.587 + pixels[i + 2] * 0.114);
    }
    return sum / (len / 4);
  }

  /* -----------------------------------------------------------------------
     Status bar
  ----------------------------------------------------------------------- */
  function updateStatusBar(faces) {
    if (!faces || !faces.length) {
      if (kioskIdleText) kioskIdleText.style.display = '';
      if (kioskLastName) kioskLastName.style.display = 'none';
      return;
    }
    var display = null;
    for (var i = 0; i < faces.length; i++) {
      if (faces[i].user_id !== null && faces[i].user_id !== undefined) {
        display = faces[i]; break;
      }
    }
    if (!display) display = faces[0];
    if (kioskLastName) {
      var isKnown = (display.user_id !== null && display.user_id !== undefined);
      kioskLastName.textContent = display.full_name || 'Unknown';
      if (isKnown) {
        kioskLastName.classList.remove('unknown');
      } else {
        kioskLastName.classList.add('unknown');
      }
      kioskLastName.style.display = '';
    }
    if (kioskIdleText) kioskIdleText.style.display = 'none';
  }

  function updateFaceStatus(faces) {
    if (!faceStatus) return;
    faceStatus.style.display = (!faces || !faces.length) ? '' : 'none';
    // Reset to default text when shown again (in case it was modified)
    if ((!faces || !faces.length) && faceStatus.textContent !== 'No face detected') {
      faceStatus.textContent = 'No face detected';
    }
  }

  /* -----------------------------------------------------------------------
     Quality warning display (OpenCV quality checks)
  ----------------------------------------------------------------------- */
  var qualityWarningTimeout = null;
  
  function displayQualityWarning(issue) {
    if (!faceStatus) return;
    
    // Display quality issue in the face status area
    faceStatus.textContent = issue;
    faceStatus.style.display = '';
    faceStatus.style.color = '#fbbf24'; // Amber color for warnings
    
    // Auto-hide after 2 seconds
    if (qualityWarningTimeout) clearTimeout(qualityWarningTimeout);
    qualityWarningTimeout = setTimeout(hideQualityWarning, 2000);
  }
  
  function hideQualityWarning() {
    if (!faceStatus) return;
    faceStatus.textContent = 'No face detected';
    faceStatus.style.color = ''; // Reset to default color
    if (qualityWarningTimeout) {
      clearTimeout(qualityWarningTimeout);
      qualityWarningTimeout = null;
    }
  }

  /* -----------------------------------------------------------------------
     Audio cues with smart debouncing
  ----------------------------------------------------------------------- */
  function triggerAudioCue(faces) {
    if (!faces || !faces.length || audioPlaying) return;
    var now = Date.now();
    var matchedUser = null;
    var hasUnknown = false;

    faces.forEach(function(f) {
      if (f.user_id !== null && f.user_id !== undefined) {
        matchedUser = f;
      } else {
        hasUnknown = true;
      }
    });

    if (matchedUser) {
      // Debounce match sound per user to 4 seconds
      if (lastSuccessAudioUid === matchedUser.user_id && (now - lastSuccessAudioTime) < 4000) {
        return;
      }
      playAudio(successAudio);
      lastSuccessAudioTime = now;
      lastSuccessAudioUid  = matchedUser.user_id;
    } else if (hasUnknown) {
      // Debounce fail tone to 3.5 seconds
      if ((now - lastFailAudioTime) < 3500) {
        return;
      }
      playAudio(failAudio);
      lastFailAudioTime = now;
    }
  }

  function playAudio(target) {
    if (!target) return;
    audioPlaying = true;
    try {
      target.currentTime = 0;
      var p = target.play();
      function reset() { audioPlaying = false; }
      if (p && typeof p.then === 'function') {
        p.then(function() {
          target.addEventListener('ended', reset, { once: true });
        }).catch(reset);
      } else {
        target.addEventListener('ended', reset, { once: true });
      }
    } catch (e) {
      audioPlaying = false;
    }
  }

  /* -----------------------------------------------------------------------
     Capture loop -- fast self-scheduling with payload downscaling
  ----------------------------------------------------------------------- */
  function scheduleNextTick(delayMs) {
    if (isStopped) return;
    if (captureTimeout !== null) clearTimeout(captureTimeout);
    captureTimeout = setTimeout(captureTick, delayMs || CAPTURE_INTERVAL_MS);
  }

  function captureTick() {
    if (document.visibilityState === 'hidden' || isStopped) return;
    if (processing) return;
    if (!video || video.readyState < 2) {
      scheduleNextTick(150);
      return;
    }

    processing = true;
    var tickStart = performance.now();

    if (currentAbortController) {
      try { currentAbortController.abort(); } catch (e) {}
    }
    currentAbortController = new AbortController();
    var signal = currentAbortController.signal;

    // Capture at optimal processing width (640px)
    var vw = video.videoWidth || 640;
    var vh = video.videoHeight || 480;
    var scale = Math.min(1.0, TARGET_WIDTH / vw);
    var capW = Math.round(vw * scale);
    var capH = Math.round(vh * scale);

    var cap = document.createElement('canvas');
    cap.width  = capW;
    cap.height = capH;
    var ctx = cap.getContext('2d');
    ctx.drawImage(video, 0, 0, capW, capH);

    // Fast brightness check
    var imgData = ctx.getImageData(0, 0, capW, capH);
    var mean = computeMeanBrightness(imgData.data);
    if (brightnessWarning) {
      brightnessWarning.style.display = mean < BRIGHTNESS_THRESHOLD ? 'flex' : 'none';
    }

    var b64 = cap.toDataURL('image/jpeg', CAPTURE_QUALITY).split(',')[1];
    var scannerId = window.SMARTFACE_SCANNER_ID || localStorage.getItem('smartface_scanner_id') || 'Main Kiosk';

    var fetchStart = performance.now();

    fetch(RECOGNIZE_URL, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ 
        image: b64, 
        scanner_id: scannerId,
        mode: window.KIOSK_MODE || 'check_in'
      }),
      signal:  signal
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
      var fetchEnd = performance.now();
      var roundTrip = fetchEnd - fetchStart;
      var totalTime = fetchEnd - tickStart;
      
      // Track performance history
      perfHistory.push(roundTrip);
      if (perfHistory.length > PERF_HISTORY_SIZE) perfHistory.shift();
      
      // Calculate average roundtrip time
      var avgTime = perfHistory.reduce(function(a,b){return a+b;}, 0) / perfHistory.length;
      
      // Warn if recognition is consistently slow (avg > 800ms)
      if (avgTime > 800 && (Date.now() - lastPerfWarningTime) > 30000) {
        console.warn('SmartFace: Face detection averaging ' + avgTime.toFixed(0) + 'ms (expected <500ms). Check server load.');
        lastPerfWarningTime = Date.now();
      }
      
      // Update face status text with performance hint on slow detection
      if (roundTrip > 1000) {
        if (kioskIdleText) {
          kioskIdleText.textContent = 'Waiting for face… (server slow: ' + roundTrip.toFixed(0) + 'ms)';
        }
      }
      
      var faces = (data && Array.isArray(data.faces)) ? data.faces : [];
      
      // Handle quality issues (soft warnings)
      if (data.quality_issues && Array.isArray(data.quality_issues) && data.quality_issues.length > 0) {
        displayQualityWarning(data.quality_issues[0]); // Show first issue
      } else {
        hideQualityWarning();
      }
      
      // Reset idle text to default when face is detected
      if (kioskIdleText && faces && faces.length > 0) {
        kioskIdleText.textContent = 'Waiting for face…';
      }

      // Update active faces array
      var now = Date.now();
      
      // Clear old faces (older than BOX_TIMEOUT_MS)
      activeFaces = activeFaces.filter(function(f) {
        return (now - f.timestamp) < BOX_TIMEOUT_MS;
      });

      // Add/update all detected faces
      faces.forEach(function(face) {
        var bb = face.bounding_box;
        var isKnown = (face.user_id !== null && face.user_id !== undefined);
        var isVerifying = !isKnown && face.full_name && face.full_name.indexOf('Verifying') !== -1;

        var label;
        var color;
        
        // Add mode indicator to label
        var modeText = (window.KIOSK_MODE === 'check_out' ? 'Check Out' : 'Check In');
        
        if (isKnown) {
          color = '#22c55e'; // Emerald
          label = face.full_name + ' (' + modeText + ')';
        } else if (isVerifying) {
          color = '#38bdf8'; // Sky blue
          label = face.full_name;
        } else {
          color = '#ef4444'; // Red
          label = 'Unknown';
        }

        var faceData = {
          box: {
            top: bb.top,
            right: bb.right,
            bottom: bb.bottom,
            left: bb.left,
            frameW: capW,
            frameH: capH
          },
          label: label,
          color: color,
          userId: face.user_id,
          timestamp: now
        };

        // Update existing or add new
        var existing = activeFaces.find(function(f) {
          return f.userId === face.user_id;
        });
        if (existing) {
          Object.assign(existing, faceData);
        } else {
          activeFaces.push(faceData);
        }
      });

      updateFaceStatus(faces);
      updateStatusBar(faces);
      triggerAudioCue(faces);

      // Refresh student list after successful attendance
      if (faces && faces.length > 0 && window.refreshStudentList) {
        window.refreshStudentList();
      }

      processing = false;
      scheduleNextTick(CAPTURE_INTERVAL_MS);
    })
    .catch(function(err) {
      if (err && err.name === 'AbortError') return;
      processing = false;
      updateFaceStatus([]);
      scheduleNextTick(CAPTURE_INTERVAL_MS);
    });
  }

  function startCaptureLoop() {
    isStopped = false;
    scheduleNextTick(100);
  }

  function stopCaptureLoop() {
    isStopped = true;
    if (captureTimeout !== null) {
      clearTimeout(captureTimeout);
      captureTimeout = null;
    }
    if (currentAbortController) {
      try { currentAbortController.abort(); } catch (e) {}
    }
    processing = false;
  }

  document.addEventListener('visibilitychange', function() {
    if (document.visibilityState === 'hidden') stopCaptureLoop();
    else startCaptureLoop();
  });

  /* -----------------------------------------------------------------------
     Camera init
  ----------------------------------------------------------------------- */
  function showCameraError() {
    if (cameraErrorPanel) cameraErrorPanel.style.display = 'flex';
    if (video) video.style.display = 'none';
    if (overlayCanvas) overlayCanvas.style.display = 'none';
  }

  function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showCameraError(); return;
    }
    navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        facingMode: 'user'
      }
    })
      .then(function(stream) {
        video.srcObject = stream;
        video.onloadedmetadata = function() {
          video.play();
          syncCanvasSize();
          startCaptureLoop();
          drawBox();  // start rAF drawing loop
        };
      })
      .catch(function() { showCameraError(); });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', startCamera);
  } else {
    startCamera();
  }
})();
