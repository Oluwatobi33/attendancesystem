
document.addEventListener('DOMContentLoaded', function() {
    // Time and calendar functions
    function updateTime() {
        const now = new Date();
        const hours = now.getHours();
        const mins = now.getMinutes().toString().padStart(2, '0');
        const ampm = hours >= 12 ? 'PM' : 'AM';
        const displayHours = hours % 12 || 12;
        document.getElementById('time').textContent = `${displayHours}:${mins} ${ampm}`;
    }
    
    function generateCalendar() {
        const calendarBody = document.getElementById('calendar-body');
        const date = new Date(2025, 4); // May 2025
        const firstDay = new Date(date.getFullYear(), date.getMonth(), 1).getDay();
        const lastDate = new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate();
      
        let day = 1;
        for (let i = 0; i < 6; i++) {
            const row = document.createElement("tr");
            for (let j = 0; j < 7; j++) {
                const cell = document.createElement("td");
                if ((i === 0 && j < firstDay) || day > lastDate) {
                    cell.textContent = "";
                } else {
                    cell.textContent = day;
                    if (day === new Date().getDate() && date.getMonth() === new Date().getMonth()) {
                        cell.classList.add("today");
                    }
                    day++;
                }
                row.appendChild(cell);
            }
            calendarBody.appendChild(row);
        }
    }

    // Update greeting based on time of day
    function updateGreeting() {
        const hour = new Date().getHours();
        let greeting = 'Good Day';
        
        if (hour < 12) greeting = 'Good Morning';
        else if (hour < 18) greeting = 'Good Afternoon';
        else greeting = 'Good Evening';
        
        document.getElementById('greeting').textContent = greeting;
    }

    // Initialize everything
    updateTime();
    setInterval(updateTime, 60000);
    generateCalendar();
    updateGreeting();

    // Barcode scanning functionality
    const barcodeInput = document.getElementById('barcode-input');
    const attendanceResult = document.getElementById('attendance-result');
    
    if (barcodeInput) {
        barcodeInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                const barcode = barcodeInput.value.trim();
                if (barcode) {
                    processBarcode(barcode);
                    barcodeInput.value = '';
                }
            }
        });
    }

    async function processBarcode(barcode) {
        const eventElement = document.querySelector('.session-info');
        const eventId = eventElement ? eventElement.dataset.eventId : null;
        
        if (!eventId) {
            alert('No active event found. Please create an event first.');
            return;
        }

        try {
            const response = await fetch(`/scan_attendance/${eventId}/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken'),
                },
                body: JSON.stringify({ barcode: barcode })
            });
            
            const data = await response.json();
            
            if (data.success) {
                // Update UI with student info
                document.getElementById('student-name').textContent = data.name;
                document.getElementById('student-dept').textContent = data.department;
                document.getElementById('student-faculty').textContent = data.faculty;
                
                const photoElem = document.getElementById('student-photo');
                photoElem.src = data.photo_url || '{% static "images/default_profile.png" %}';
                
                // Show result section
                attendanceResult.style.display = 'block';
            } else {
                alert('Error: ' + data.error);
            }
        } catch (error) {
            console.error('Error:', error);
            alert('An error occurred while processing attendance');
        }
    }

    // Next student button
    const nextStudentBtn = document.getElementById('next-student');
    if (nextStudentBtn) {
        nextStudentBtn.addEventListener('click', function() {
            attendanceResult.style.display = 'none';
            if (barcodeInput) {
                barcodeInput.focus();
            }
        });
    }

    // Helper function to get CSRF token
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
});
