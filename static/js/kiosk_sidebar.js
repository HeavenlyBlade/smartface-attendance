/**
 * static/js/kiosk_sidebar.js -- SmartFace Kiosk Sidebar
 * Mode toggle, clock, and student list functionality
 */
(function () {
  'use strict';

  // ========================================================================
  // KIOSK MODE STATE (Check In / Check Out)
  // ========================================================================
  window.KIOSK_MODE = 'check_in';  // Default mode

  // Update visual mode indicator
  function updateModeIndicator() {
    var indicator = document.getElementById('kiosk-mode-indicator');
    var modeText = document.getElementById('kiosk-mode-text');
    
    if (window.KIOSK_MODE === 'check_out') {
      if (indicator) indicator.className = 'check-out';
      if (modeText) modeText.textContent = 'Check Out';
    } else {
      if (indicator) indicator.className = '';
      if (modeText) modeText.textContent = 'Check In';
    }
  }

  // Keyboard toggle for kiosk mode (press 'T' or 't')
  document.addEventListener('keydown', function(e) {
    if (e.key === 't' || e.key === 'T') {
      window.KIOSK_MODE = (window.KIOSK_MODE === 'check_in' ? 'check_out' : 'check_in');
      updateModeIndicator();
      console.log('SmartFace: Kiosk mode toggled to', window.KIOSK_MODE);
    }
  });

  // ========================================================================
  // CLOCK UPDATE
  // ========================================================================
  function updateClock() {
    var now = new Date();
    var days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    var months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    
    var dateStr = days[now.getDay()] + ', ' + months[now.getMonth()] + ' ' + now.getDate() + ', ' + now.getFullYear();
    var hours = now.getHours();
    var minutes = now.getMinutes();
    var seconds = now.getSeconds();
    var ampm = hours >= 12 ? 'PM' : 'AM';
    hours = hours % 12 || 12;
    var timeStr = hours + ':' + String(minutes).padStart(2, '0') + ':' + String(seconds).padStart(2, '0') + ' ' + ampm;
    
    var dateEl = document.getElementById('kiosk-clock-date');
    var timeEl = document.getElementById('kiosk-clock-time');
    if (dateEl) dateEl.textContent = dateStr;
    if (timeEl) timeEl.textContent = timeStr;
  }

  // Update clock every second
  setInterval(updateClock, 1000);
  updateClock();

  // ========================================================================
  // SCHEDULE SELECTOR & STUDENT LIST
  // ========================================================================
  var currentScheduleId = null;

  window.onScheduleChange = function() {
    var select = document.getElementById('kiosk-schedule-select');
    currentScheduleId = select.value ? parseInt(select.value) : null;
    
    if (currentScheduleId) {
      fetchStudentList(currentScheduleId);
    } else {
      var list = document.getElementById('kiosk-students-list');
      if (list) {
        list.innerHTML = '<div style="text-align: center; color: #94a3b8; padding: 2rem;">Select a class to view students</div>';
      }
    }
  };

  // Auto-load student list when schedule selector is pre-selected
  document.addEventListener('DOMContentLoaded', function() {
    setTimeout(function() {
      var select = document.getElementById('kiosk-schedule-select');
      if (select && select.value) {
        window.onScheduleChange();
      }
    }, 500);  // Small delay to ensure page is fully loaded
  });

  function fetchStudentList(scheduleId) {
    if (!scheduleId) return;
    
    console.log('[SmartFace] Fetching students for schedule_id=' + scheduleId);
    
    fetch('/api/kiosk/students?schedule_id=' + scheduleId)
      .then(function(res) { return res.json(); })
      .then(function(data) {
        renderStudentList(data.students || []);
      })
      .catch(function(err) {
        console.error('Failed to fetch student list:', err);
        var list = document.getElementById('kiosk-students-list');
        if (list) {
          list.innerHTML = '<div style="text-align: center; color: #e57373; padding: 2rem;">Failed to load students</div>';
        }
      });
  }

  function renderStudentList(students) {
    var list = document.getElementById('kiosk-students-list');
    if (!list) return;
    
    if (students.length === 0) {
      list.innerHTML = '<div style="text-align: center; color: #94a3b8; padding: 2rem;">No students enrolled</div>';
      return;
    }
    
    var html = '';
    students.forEach(function(student) {
      var statusClass = student.status || 'absent';
      var statusLabel = statusClass.charAt(0).toUpperCase() + statusClass.slice(1);
      
      html += '<div class="kiosk-student-card" data-user-id="' + student.user_id + '">';
      html += '  <div class="kiosk-student-name">' + escapeHtml(student.full_name) + '</div>';
      html += '  <div class="kiosk-student-id">' + escapeHtml(student.id_number) + '</div>';
      html += '  <span class="kiosk-student-status ' + statusClass + '">' + statusLabel + '</span>';
      
      if (student.time_in && (statusClass === 'present' || statusClass === 'late')) {
        html += '  <div class="kiosk-student-time">Time In: ' + student.time_in + '</div>';
      }
      
      html += '</div>';
    });
    
    list.innerHTML = html;
  }

  function escapeHtml(text) {
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  // Listen to WebSocket for real-time updates
  window.addEventListener('load', function() {
    if (window.socket) {
      window.socket.on('new_attendance', function(data) {
        console.log('New attendance:', data);
        
        // Refresh student list if we have a schedule selected
        if (currentScheduleId) {
          fetchStudentList(currentScheduleId);
        }
      });
    }
  });

  // Expose refresh function for camera.js to call after attendance log
  window.refreshStudentList = function() {
    if (currentScheduleId) {
      fetchStudentList(currentScheduleId);
    }
  };
})();
