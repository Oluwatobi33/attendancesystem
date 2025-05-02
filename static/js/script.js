// script.js
document.addEventListener('DOMContentLoaded', function() {
    // Time and calendar functions
    function updateTime() {
        const now = new Date();
        const hours = now.getHours();
        const mins = now.getMinutes().toString().padStart(2, '0');
        const ampm = hours >= 12 ? 'PM' : 'AM';
        const displayHours = hours % 12 || 12;
        const timeElement = document.getElementById('time');
        if (timeElement) {
            timeElement.textContent = `${displayHours}:${mins} ${ampm}`;
        }
    }
    
    function generateCalendar() {
        const calendarBody = document.getElementById('calendar-body');
        if (!calendarBody) return;
        
        const date = new Date(2025, 4);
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
                    if (day === 2) cell.classList.add("selected");
                    day++;
                }
                row.appendChild(cell);
            }
            calendarBody.appendChild(row);
        }
    }

    // Initialize time and calendar
    updateTime();
    setInterval(updateTime, 60000);
    generateCalendar();

    // Update greeting
    function updateGreeting() {
        const greetingElement = document.getElementById('greeting');
        if (!greetingElement) return;
        
        const hour = new Date().getHours();
        let greeting = 'Good Day';
        
        if (hour < 12) greeting = 'Good Morning';
        else if (hour < 18) greeting = 'Good Afternoon';
        else greeting = 'Good Evening';
        
        greetingElement.textContent = greeting;
    }
    updateGreeting();

    // Barcode scanning functionality
    let barcodeBuffer = '';
    let barcodeTimer;
    
    function processBarcode(barcode) {
        const eventElement = document.querySelector('.event-info');
        if (!eventElement) {
            console.error('No event info found');
            return;
        }
        
        const eventId = eventElement.dataset.eventId;
        if (!eventId) {
            console.error('No event ID found');
            return;
        }
        
        fetch(`/scan_attendance/${eventId}/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            body: JSON.stringify({ barcode: barcode })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                const resultElement = document.getElementById('attendance-result');
                if (resultElement) {
                    document.getElementById('student-name').textContent = data.name;
                    document.getElementById('student-dept').textContent = data.department;
                    document.getElementById('student-faculty').textContent = data.faculty;
                    
                    const photoElement = document.getElementById('student-photo');
                    if (photoElement) {
                        photoElement.src = data.photo_url || '/static/images/default_profile.png';
                    }
                    
                    resultElement.style.display = 'block';
                }
            } else {
                alert('Error: ' + data.error);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('An error occurred while processing attendance');
        });
    }

    document.addEventListener('keypress', function(e) {
        if (e.target.tagName !== 'INPUT') {
            barcodeBuffer += e.key;
            clearTimeout(barcodeTimer);
            barcodeTimer = setTimeout(() => {
                if (barcodeBuffer.length >= 6) {
                    processBarcode(barcodeBuffer);
                }
                barcodeBuffer = '';
            }, 200);
        }
    });

    const nextStudentBtn = document.getElementById('next-student');
    if (nextStudentBtn) {
        nextStudentBtn.addEventListener('click', function() {
            const resultElement = document.getElementById('attendance-result');
            if (resultElement) {
                resultElement.style.display = 'none';
            }
        });
    }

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