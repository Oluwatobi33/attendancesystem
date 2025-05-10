// document.addEventListener('DOMContentLoaded', function() {
//     // ======================
//     // Utility Functions
//     // ======================
//     function getCookie(name) {
//         let cookieValue = null;
//         if (document.cookie && document.cookie !== '') {
//             const cookies = document.cookie.split(';');
//             for (let i = 0; i < cookies.length; i++) {
//                 const cookie = cookies[i].trim();
//                 if (cookie.substring(0, name.length + 1) === (name + '=')) {
//                     cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
//                     break;
//                 }
//             }
//         }
//         return cookieValue;
//     }

//     // ======================
//     // Time and Date Functions
//     // ======================
//     function updateTime() {
//         const now = new Date();
//         const hours = now.getHours();
//         const mins = now.getMinutes().toString().padStart(2, '0');
//         const ampm = hours >= 12 ? 'PM' : 'AM';
//         const displayHours = hours % 12 || 12;
//         const timeElement = document.getElementById('time');
//         if (timeElement) {
//             timeElement.textContent = `${displayHours}:${mins} ${ampm}`;
//         }
//     }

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

//     function generateCalendar() {
//         const calendarBody = document.getElementById('calendar-body');
//         const monthHeader = document.getElementById('current-month');
//         if (!calendarBody || !monthHeader) return;

//         const now = new Date();
//         const monthNames = ["January", "February", "March", "April", "May", "June",
//                           "July", "August", "September", "October", "November", "December"];
        
//         // Update month header
//         monthHeader.textContent = `${monthNames[now.getMonth()]}, ${now.getFullYear()}`;

//         const firstDay = new Date(now.getFullYear(), now.getMonth(), 1).getDay();
//         const lastDate = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate();

//         calendarBody.innerHTML = ''; // Clear existing calendar

//         let day = 1;
//         for (let i = 0; i < 6; i++) {
//             const row = document.createElement("tr");
//             let rowHasDays = false;
            
//             for (let j = 0; j < 7; j++) {
//                 const cell = document.createElement("td");
//                 if ((i === 0 && j < firstDay) || day > lastDate) {
//                     cell.textContent = "";
//                 } else {
//                     cell.textContent = day;
//                     if (day === now.getDate()) {
//                         cell.classList.add("today");
//                     }
//                     day++;
//                     rowHasDays = true;
//                 }
//                 row.appendChild(cell);
//             }
            
//             // Only add row if it has days or we're still in the first week
//             if (rowHasDays || i === 0) {
//                 calendarBody.appendChild(row);
//             } else {
//                 break; // Stop adding empty rows
//             }
//         }
//     }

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

    // Process the scanned ID number
    async function processIDNumber(idNumber) {
        const eventElement = document.querySelector('.session-info');
        if (!eventElement || !eventElement.dataset.eventId) {
            alert('No active event found. Please create an event first.');
            return;
        }

        const eventId = eventElement.dataset.eventId;

        try {
            // 1. Verify the student exists
            const scanResponse = await fetch('/scan-barcode/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': getCookie('csrftoken'),
                },
                body: `id_no=${encodeURIComponent(idNumber)}`
            });

            if (!scanResponse.ok) {
                throw new Error('Network response was not ok');
            }

            const scanData = await scanResponse.json();
            
            if (!scanData.success) {
                throw new Error(scanData.message || 'Student not found');
            }

            // 2. Record attendance
            const attendanceResponse = await fetch('/record-attendance/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-CSRFToken': getCookie('csrftoken'),
                },
                body: new URLSearchParams({
                    event_id: eventId,
                    user_id: scanData.user_id,
                    id_no: scanData.id_no,
                    barcode_id: scanData.barcode_id || ''
                })
            });

            if (!attendanceResponse.ok) {
                throw new Error('Failed to record attendance');
            }

            const attendanceData = await attendanceResponse.json();
            
            if (!attendanceData.success) {
                throw new Error(attendanceData.message || 'Attendance recording failed');
            }

            // 3. Display student information
            studentName.textContent = `${scanData.firstname} ${scanData.lastname}`;
            studentDept.textContent = scanData.department;
            studentFaculty.textContent = scanData.faculty;
            studentPhoto.src = scanData.profile_pic || '/static/images/default_profile.png';
            
            attendanceResult.style.display = 'block';
            barcodeInput.value = ''; // Clear input field

        } catch (error) {
            console.error('Error:', error);
            alert(`Error: ${error.message}`);
        }
    }

    // Event Listeners
    barcodeInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            const idNumber = barcodeInput.value.trim();
            if (idNumber) {
                processIDNumber(idNumber);
            }
        }
    });

    nextStudentBtn.addEventListener('click', function() {
        attendanceResult.style.display = 'none';
        barcodeInput.focus();
    });
});