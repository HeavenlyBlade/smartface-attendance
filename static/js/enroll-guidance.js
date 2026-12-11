/**
 * static/js/enroll-guidance.js
 *
 * Real-time face positioning guidance overlay for enrollment camera.
 * Uses face-api.js tinyFaceDetector for lightweight face detection.
 * Draws an oval guide and provides positioning instructions.
 */

(function () {
  'use strict';

  /* -----------------------------------------------------------------------
     Configuration
  ----------------------------------------------------------------------- */
  var DETECTION_INTERVAL_MS = 150;  // Face detection every 150ms (~6-7fps)
  var OVAL_WIDTH_RATIO = 0.4;       // Oval width as ratio of canvas width (narrower for portrait)
  var OVAL_HEIGHT_RATIO = 0.6;      // Oval height as ratio of canvas height (taller than width)
  var SIZE_MIN_RATIO = 0.3;         // Face < 30% of oval = "Get closer" (lowered for less nagging)

  /* -----------------------------------------------------------------------
     DOM references
  ----------------------------------------------------------------------- */
  var video = document.getElementById('webcam-video');
  var canvas = document.getElementById('face-detect-canvas');
  var statusPill = document.getElementById('face-detect-status');
  var ctx = canvas ? canvas.getContext('2d') : null;

  /* -----------------------------------------------------------------------
     State
  ----------------------------------------------------------------------- */
  var modelsLoaded = false;
  var detectionLoop = null;
  var lastDetection = null;
  var isActive = false;

  /* -----------------------------------------------------------------------
     Load face-api.js models
  ----------------------------------------------------------------------- */
  function loadModels() {
    if (typeof faceapi === 'undefined') {
      console.warn('face-api.js not loaded - guidance overlay disabled');
      return Promise.reject('face-api.js not available');
    }

    // Load tinyFaceDetector model (smallest, fastest)
    var modelPath = '/static/models';  // Models should be in static/models folder
    return faceapi.nets.tinyFaceDetector.loadFromUri(modelPath)
      .then(function () {
        modelsLoaded = true;
        console.log('Face detection models loaded');
      })
      .catch(function (err) {
        console.error('Failed to load face detection models:', err);
        // Fallback: try CDN path
        return faceapi.nets.tinyFaceDetector.loadFromUri('https://cdn.jsdelivr.net/npm/@vladmandic/face-api@1.7.12/model')
          .then(function () {
            modelsLoaded = true;
            console.log('Face detection models loaded from CDN');
          });
      });
  }

  /* -----------------------------------------------------------------------
     Canvas sizing and mirroring
  ----------------------------------------------------------------------- */
  function syncCanvasSize() {
    if (!canvas || !video) return;
    var rect = video.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0) {
      canvas.width = Math.round(rect.width);
      canvas.height = Math.round(rect.height);
    }
  }

  /* -----------------------------------------------------------------------
     Draw oval guide
  ----------------------------------------------------------------------- */
  function drawOvalGuide() {
    if (!ctx || !canvas) return;

    var centerX = canvas.width / 2;
    var centerY = canvas.height / 2;
    var radiusX = (canvas.width * OVAL_WIDTH_RATIO) / 2;
    var radiusY = (canvas.height * OVAL_HEIGHT_RATIO) / 2;

    ctx.save();
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.5)';
    ctx.lineWidth = 3;
    ctx.setLineDash([10, 10]);  // Dashed line

    ctx.beginPath();
    ctx.ellipse(centerX, centerY, radiusX, radiusY, 0, 0, 2 * Math.PI);
    ctx.stroke();

    ctx.restore();
  }

  /* -----------------------------------------------------------------------
     Get current sample count from thumbnail strip
  ----------------------------------------------------------------------- */
  function getSampleCount() {
    var thumbnailStrip = document.getElementById('thumbnail-strip');
    if (!thumbnailStrip) return 0;
    return thumbnailStrip.querySelectorAll('.thumb-wrapper').length;
  }

  /* -----------------------------------------------------------------------
     Compute positioning instruction (angle-based, tied to sample count)
  ----------------------------------------------------------------------- */
  function computeInstruction(faceBox) {
    // Get current sample count
    var sampleCount = getSampleCount();

    // No face detected
    if (!faceBox) {
      return {
        text: 'Position your face in the oval',
        color: '#60a5fa'  // Blue
      };
    }

    // Calculate face size relative to oval
    var ovalRadiusX = (canvas.width * OVAL_WIDTH_RATIO) / 2;
    var ovalRadiusY = (canvas.height * OVAL_HEIGHT_RATIO) / 2;
    var faceWidth = faceBox.width;
    var faceHeight = faceBox.height;
    var faceArea = faceWidth * faceHeight;
    var ovalArea = Math.PI * ovalRadiusX * ovalRadiusY;
    var sizeRatio = Math.sqrt(faceArea / ovalArea);

    // If face is VERY far (< 30% of oval), tell user to get closer
    if (sizeRatio < SIZE_MIN_RATIO) {
      return {
        text: 'Get closer',
        color: '#fbbf24'  // Amber
      };
    }

    // Angle-based instructions tied to sample count
    switch (sampleCount) {
      case 0:
        return {
          text: 'Ready - capture first sample',
          color: '#4ade80'  // Green
        };
      case 1:
        return {
          text: 'Look to your right',
          color: '#60a5fa'  // Blue
        };
      case 2:
        return {
          text: 'Look to your left',
          color: '#60a5fa'  // Blue
        };
      case 3:
        return {
          text: 'Additional sample (optional)',
          color: '#a78bfa'  // Purple
        };
      case 4:
        return {
          text: 'One more if you want',
          color: '#a78bfa'  // Purple
        };
      case 5:
        return {
          text: 'All samples captured! Click Next Step',
          color: '#4ade80'  // Green
        };
      default:
        return {
          text: 'Ready to capture',
          color: '#4ade80'  // Green
        };
    }
  }

  /* -----------------------------------------------------------------------
     Draw instruction text
  ----------------------------------------------------------------------- */
  function drawInstruction(instruction) {
    if (!instruction || !ctx || !canvas) return;

    var centerX = canvas.width / 2;
    var topY = (canvas.height * (1 - OVAL_HEIGHT_RATIO) / 2) - 30;

    ctx.save();
    ctx.font = 'bold 18px Inter, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    var metrics = ctx.measureText(instruction.text);
    var padding = 16;
    var bgWidth = metrics.width + padding * 2;
    var bgHeight = 32;

    // Background
    ctx.fillStyle = 'rgba(0, 0, 0, 0.7)';
    if (ctx.roundRect) {
      ctx.beginPath();
      ctx.roundRect(centerX - bgWidth / 2, topY - bgHeight / 2, bgWidth, bgHeight, 8);
      ctx.fill();
    } else {
      ctx.fillRect(centerX - bgWidth / 2, topY - bgHeight / 2, bgWidth, bgHeight);
    }

    // Text
    ctx.fillStyle = instruction.color;
    ctx.fillText(instruction.text, centerX, topY);

    ctx.restore();
  }

  /* -----------------------------------------------------------------------
     Render loop (60fps via rAF)
  ----------------------------------------------------------------------- */
  function renderLoop() {
    if (!isActive) return;

    requestAnimationFrame(renderLoop);

    if (!ctx || !canvas || !video) return;

    // Sync canvas size
    syncCanvasSize();

    // Clear canvas
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // Draw oval guide
    drawOvalGuide();

    // Draw instruction if we have detection
    if (lastDetection) {
      var instruction = computeInstruction(lastDetection.box);
      if (instruction) {
        drawInstruction(instruction);
      }
    }
  }

  /* -----------------------------------------------------------------------
     Face detection loop (5-10fps)
  ----------------------------------------------------------------------- */
  function detectFace() {
    if (!isActive || !modelsLoaded || !video || video.readyState < 2) {
      return;
    }

    console.log('Detection attempt:', {
      modelsLoaded: modelsLoaded,
      videoReady: video.readyState >= 2,
      videoSize: video.videoWidth + 'x' + video.videoHeight
    });

    var options = new faceapi.TinyFaceDetectorOptions({
      inputSize: 224,       // Smaller = faster, 224 is good balance
      scoreThreshold: 0.3   // Lowered from 0.5 for better sensitivity
    });

    faceapi.detectSingleFace(video, options)
      .then(function (detection) {
        if (detection) {
          lastDetection = detection;

          // Update status pill
          if (statusPill) {
            statusPill.textContent = 'Face detected';
            statusPill.className = 'detected';
          }
        } else {
          lastDetection = null;

          // Update status pill
          if (statusPill) {
            statusPill.textContent = 'No face detected';
            statusPill.className = 'no-face';
          }
        }
      })
      .catch(function (err) {
        console.warn('Face detection error:', err);
        lastDetection = null;
      });
  }

  /* -----------------------------------------------------------------------
     Start/stop guidance
  ----------------------------------------------------------------------- */
  function startGuidance() {
    if (isActive) return;

    console.log('Starting face guidance overlay');
    isActive = true;

    // Start render loop
    renderLoop();

    // Start detection loop
    detectionLoop = setInterval(detectFace, DETECTION_INTERVAL_MS);
  }

  function stopGuidance() {
    if (!isActive) return;

    console.log('Stopping face guidance overlay');
    isActive = false;

    if (detectionLoop) {
      clearInterval(detectionLoop);
      detectionLoop = null;
    }

    lastDetection = null;

    // Clear canvas
    if (ctx && canvas) {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
    }

    // Reset status pill
    if (statusPill) {
      statusPill.textContent = 'Waiting for camera';
      statusPill.className = 'no-face';
    }
  }

  /* -----------------------------------------------------------------------
     Initialize when video is ready
  ----------------------------------------------------------------------- */
  function initWhenReady() {
    if (!video) {
      console.warn('Video element not found - guidance disabled');
      return;
    }

    // Wait for models to load
    loadModels()
      .then(function () {
        // Wait for video to be ready
        if (video.readyState >= 2) {
          startGuidance();
        } else {
          video.addEventListener('loadedmetadata', function () {
            startGuidance();
          }, { once: true });
        }
      })
      .catch(function (err) {
        console.error('Failed to initialize guidance:', err);
      });
  }

  /* -----------------------------------------------------------------------
     Auto-stop when leaving Step 1
  ----------------------------------------------------------------------- */
  // Watch for step changes via MutationObserver
  var step1 = document.getElementById('enroll-step-1');
  if (step1 && window.MutationObserver) {
    var observer = new MutationObserver(function (mutations) {
      mutations.forEach(function (mutation) {
        if (mutation.attributeName === 'style') {
          var isHidden = step1.style.display === 'none';
          if (isHidden && isActive) {
            stopGuidance();
          } else if (!isHidden && !isActive && modelsLoaded) {
            startGuidance();
          }
        }
      });
    });

    observer.observe(step1, { attributes: true, attributeFilter: ['style'] });
  }

  /* -----------------------------------------------------------------------
     Bootstrap
  ----------------------------------------------------------------------- */
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initWhenReady);
  } else {
    initWhenReady();
  }

  // Expose stop function for external use if needed
  window.stopEnrollGuidance = stopGuidance;

})();
