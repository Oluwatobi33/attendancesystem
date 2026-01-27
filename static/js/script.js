document.addEventListener("DOMContentLoaded", function () {
  // Main Application Controller
  const AttendanceApp = {
    // Initialize all components
    init: function() {
      this.initTimeAndDate();
      this.initBarcodeScanner();
      this.setupEventListeners();
    },

    // [Previous time/date functions remain the same...]

//     function updateGreeting() {
//         const hour = new Date().getHours();
//         let greeting = 'Good Day';
//         if (hour < 12) greeting = 'Good Morning';
//         else if (hour < 18) greeting = 'Good Afternoon';
//         else greeting = 'Good Evening';

//         const greetingElement = document.getElementById('greeting');
//         if (greetingElement) {
//             greetingElement.textContent = greeting;
//         }
//     }

    function generateCalendar() {
        const calendarBody = document.getElementById('calendar-body');
        const monthHeader = document.getElementById('current-month');
        if (!calendarBody || !monthHeader) return;

        const now = new Date();
        const monthNames = ["January", "February", "March", "April", "May", "June",
                          "July", "August", "September", "October", "November", "December"];
        
        // Update month header
        monthHeader.textContent = `${monthNames[now.getMonth()]}, ${now.getFullYear()}`;

        const firstDay = new Date(now.getFullYear(), now.getMonth(), 1).getDay();
        const lastDate = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();

        calendarBody.innerHTML = ''; // Clear existing calendar

        let day = 1;
        for (let i = 0; i < 6; i++) {
            const row = document.createElement("tr");
            let rowHasDays = false;
            
            for (let j = 0; j < 7; j++) {
                const cell = document.createElement("td");
                if ((i === 0 && j < firstDay) || day > lastDate) {
                    cell.textContent = "";
                } else {
                    cell.textContent = day;
                    if (day === now.getDate()) {
                        cell.classList.add("today");
                    }
                    day++;
                    rowHasDays = true;
                }
                row.appendChild(cell);
            }
            
            // Only add row if it has days or we're still in the first week
            if (rowHasDays || i === 0) {
                calendarBody.appendChild(row);
            } else {
                break; // Stop adding empty rows
            }
        }
    }

//     // Initialize time and date functions
//     updateTime();
//     setInterval(updateTime, 60000);
//     updateGreeting();
//     generateCalendar();

//     // ======================
//     // Barcode Scanning Logic
//     // ======================
//     const barcodeInput = document.getElementById('barcode-input');
//     const attendanceResult = document.getElementById('attendance-result');
//     const nextStudentBtn = document.getElementById('next-student');

//     if (!barcodeInput || !attendanceResult || !nextStudentBtn) {
//         console.error('Required elements not found in DOM');
//         return;
//     }

//     async function processBarcode(barcode) {
//         const eventElement = document.querySelector('.session-info');
//         if (!eventElement || !eventElement.dataset.eventId) {
//             alert('No active event found. Please create an event first.');
//             return;
//         }

//         const eventId = eventElement.dataset.eventId;

//         try {
//             // 1. Scan the barcode/ID number
//             const scanResponse = await fetch('/scan-barcode/', {
//                 method: 'POST',
//                 headers: {
//                     'Content-Type': 'application/x-www-form-urlencoded',
//                     'X-CSRFToken': getCookie('csrftoken'),
//                 },
//                 body: `id_no=${encodeURIComponent(barcode)}`
//             });

//             if (!scanResponse.ok) {
//                 throw new Error('Network response was not ok');
//             }

//             const scanData = await scanResponse.json();
            
//             if (!scanData.success) {
//                 throw new Error(scanData.message || 'Invalid ID number');
//             }

//             // 2. Record attendance
//             const attendanceResponse = await fetch('/record-attendance/', {
//                 method: 'POST',
//                 headers: {
//                     'Content-Type': 'application/x-www-form-urlencoded',
//                     'X-CSRFToken': getCookie('csrftoken'),
//                 },
//                 body: new URLSearchParams({
//                     event_id: eventId,
//                     user_id: scanData.user_id,
//                     id_no: scanData.id_no,
//                     barcode_id: scanData.barcode_id || ''
//                 })
//             });

//             if (!attendanceResponse.ok) {
//                 throw new Error('Attendance recording failed');
//             }

//             const attendanceData = await attendanceResponse.json();
            
//             if (!attendanceData.success) {
//                 throw new Error(attendanceData.message || 'Attendance recording failed');
//             }

//             // 3. Update UI with student info
//             document.getElementById('student-name').textContent = 
//                 `${scanData.firstname} ${scanData.lastname}`;
//             document.getElementById('student-dept').textContent = scanData.department;
//             document.getElementById('student-faculty').textContent = scanData.faculty;

//             const photoElem = document.getElementById('student-photo');
//             if (photoElem) {
//                 photoElem.src = scanData.profile_pic || '{% static "images/default_profile.png" %}';
//             }

//             attendanceResult.style.display = 'block';
//             barcodeInput.value = ''; // Clear input after successful scan

//         } catch (error) {
//             console.error('Error:', error);
//             alert(`Error: ${error.message}`);
//         }
//     }

//     // Event Listeners
//     barcodeInput.addEventListener('keypress', function(e) {
//         if (e.key === 'Enter') {
//             const barcode = barcodeInput.value.trim();
//             if (barcode) {
//                 processBarcode(barcode);
//             }
//         }
//     });

//     nextStudentBtn.addEventListener('click', function() {
//         attendanceResult.style.display = 'none';
//         barcodeInput.focus();
//     });
// });


document.addEventListener('DOMContentLoaded', function() {
    // Utility function to get CSRF token
    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }

    // DOM Elements
    const barcodeInput = document.getElementById('barcode-input');
    const attendanceResult = document.getElementById('attendance-result');
    const nextStudentBtn = document.getElementById('next-student');
    const studentName = document.getElementById('student-name');
    const studentDept = document.getElementById('student-dept');
    const studentFaculty = document.getElementById('student-faculty');
    const studentPhoto = document.getElementById('student-photo');

    if (!barcodeInput || !attendanceResult || !nextStudentBtn) {
        console.error('Required elements not found');
        return;
      }

      this.barcodeInput.addEventListener('keypress', this.handleBarcodeScan.bind(this));
    },

    handleBarcodeScan: async function(e) {
      if (e.key === 'Enter') {
        const barcode = this.barcodeInput.value.trim();
        if (!barcode) return;
        
        const eventId = document.getElementById('event-id')?.value;
        if (!eventId) {
          this.showError("No event selected");
          return;
        }

        try {
          // Show loading state
          this.showLoading();

          // 1. First call scan_barcode endpoint to get student data
          const scanData = await this.fetchStudentData(barcode, eventId);
          
          if (!scanData.success) {
            throw new Error(scanData.message || 'No student record found');
          }

          // Display student info immediately while processing attendance
          this.displayStudentInfo(scanData);

          // 2. Then call record_attendance endpoint
          const attendanceData = await this.recordAttendance(eventId, scanData);
          
          // Update with attendance result
          this.updateAttendanceResult(scanData, attendanceData);
          
        } catch (error) {
          console.error("Error:", error);
          this.showError(error.message);
        }
      }
    },

    fetchStudentData: async function(barcode, eventId) {
      console.log("Calling scan_barcode endpoint...");
      const response = await fetch('/scan-barcode/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          'X-CSRFToken': this.getCSRFToken(),
        },
        body: new URLSearchParams({
          id_no: barcode,
          event_id: eventId
        })
      });
      
      if (!response.ok) {
        throw new Error('Network response was not ok');
      }
      
      const data = await response.json();
      console.log("Scan response:", data);
      
      if (!data.success) {
        throw new Error(data.message || 'Failed to fetch student data');
      }
      
      return data;
    },

    recordAttendance: async function(eventId, studentData) {
      console.log("Calling record_attendance endpoint...");
      const response = await fetch('/record-attendance/', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-www-form-urlencoded',
          'X-CSRFToken': this.getCSRFToken(),
        },
        body: new URLSearchParams({
          event_id: eventId,
          user_id: studentData.user_id,
          id_no: studentData.id_no,
          barcode_id: studentData.barcode_id || ''
        })
      });
      
      if (!response.ok) {
        throw new Error('Network response was not ok');
      }
      
      const data = await response.json();
      console.log("Attendance response:", data);
      
      if (!data.success) {
        throw new Error(data.message || 'Failed to record attendance');
      }
      
      return data;
    },

    // Display Functions
    showLoading: function() {
      this.resultDiv.innerHTML = `
        <div class="alert alert-info">
          <i class="fas fa-spinner fa-spin"></i> Processing barcode...
        </div>
      `;
      this.resultDiv.style.display = 'block';
    },

    displayStudentInfo: function(studentData) {
      this.resultDiv.innerHTML = `
        <div class="student-info">
          <img src="${studentData.profile_pic || '/static/images/default_profile.png'}" 
               class="profile-pic" alt="Student Photo">
          <h3>${studentData.firstname} ${studentData.lastname}</h3>
          <div class="student-details">
            <p><span class="detail-label">ID:</span> ${studentData.id_no}</p>
            <p><span class="detail-label">Department:</span> ${studentData.department}</p>
            <p><span class="detail-label">Faculty:</span> ${studentData.faculty}</p>
          </div>
          <div class="processing-status">
            <i class="fas fa-spinner fa-spin"></i> Recording attendance...
          </div>
        </div>
      `;
      this.resultDiv.style.display = 'block';
    },

    updateAttendanceResult: function(studentData, attendanceData) {
      const statusClass = attendanceData.success ? 'success' : 'danger';
      const statusIcon = attendanceData.success ? 'check-circle' : 'times-circle';
      
      this.resultDiv.innerHTML = `
        <div class="alert alert-${statusClass}">
          <i class="fas fa-${statusIcon}"></i> ${attendanceData.message}
          ${attendanceData.action ? `<br><small>Action: ${attendanceData.action.replace('_', ' ')}</small>` : ''}
        </div>
        <div class="student-info">
          <img src="${studentData.profile_pic || '/static/images/default_profile.png'}" 
               class="profile-pic" alt="Student Photo">
          <h3>${studentData.firstname} ${studentData.lastname}</h3>
          <div class="student-details">
            <p><span class="detail-label">ID:</span> ${studentData.id_no}</p>
            <p><span class="detail-label">Department:</span> ${studentData.department}</p>
            <p><span class="detail-label">Faculty:</span> ${studentData.faculty}</p>
          </div>
          <button id="next-btn" class="btn btn-primary">
            <i class="fas fa-user-plus"></i> Next Student
          </button>
        </div>
      `;
      
      document.getElementById('next-btn').addEventListener('click', () => {
        this.resetScanner();
      });
    },

    showError: function(message) {
      this.resultDiv.innerHTML = `
        <div class="alert alert-danger">
          <i class="fas fa-exclamation-circle"></i> ${message}
        </div>
        <button id="retry-btn" class="btn btn-primary">
          <i class="fas fa-redo"></i> Try Again
        </button>
      `;
      
      document.getElementById('retry-btn').addEventListener('click', () => {
        this.resetScanner();
      });
    },

    resetScanner: function() {
      this.resultDiv.style.display = 'none';
      this.barcodeInput.value = '';
      this.barcodeInput.focus();
    },

    // [Utility functions and other methods remain the same...]
  };

  // Initialize the application
  AttendanceApp.init();
});