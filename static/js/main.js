// Main JavaScript for AI Placement System

// Auto-dismiss alerts after 5 seconds
document.addEventListener('DOMContentLoaded', function () {
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        }, 5000);
    });
});

// Animate progress bars on page load
window.addEventListener('load', function () {
    const progressBars = document.querySelectorAll('.progress-bar');
    progressBars.forEach(bar => {
        const width = bar.style.width;
        bar.style.width = '0%';
        setTimeout(() => {
            bar.style.width = width;
        }, 100);
    });
});

// Animate score circle
const scoreCircle = document.querySelector('.score-circle');
if (scoreCircle) {
    const scoreValue = scoreCircle.querySelector('.score-value');
    const targetScore = parseInt(scoreValue.textContent);
    let currentScore = 0;

    const interval = setInterval(() => {
        if (currentScore < targetScore) {
            currentScore++;
            scoreValue.textContent = currentScore;
        } else {
            clearInterval(interval);
        }
    }, 20);
}

// Form validation (don't prevent submission)
const forms = document.querySelectorAll('form');
forms.forEach(form => {
    form.addEventListener('submit', function (e) {
        if (!form.checkValidity()) {
            e.preventDefault();
            e.stopPropagation();
            form.classList.add('was-validated');
        }
    });
});

// Smooth scroll
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth',
                block: 'start'
            });
        }
    });
});

// Toast notifications
function showToast(message, type = 'info') {
    const toastContainer = document.createElement('div');
    toastContainer.className = 'position-fixed top-0 end-0 p-3';
    toastContainer.style.zIndex = '9999';

    const toast = document.createElement('div');
    toast.className = `toast align-items-center text-white bg-${type} border-0`;
    toast.setAttribute('role', 'alert');
    toast.innerHTML = `
        <div class="d-flex">
            <div class="toast-body">${message}</div>
            <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
        </div>
    `;

    toastContainer.appendChild(toast);
    document.body.appendChild(toastContainer);

    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();

    toast.addEventListener('hidden.bs.toast', () => {
        toastContainer.remove();
    });
}

// File size validation
const fileInputs = document.querySelectorAll('input[type="file"]');
fileInputs.forEach(input => {
    input.addEventListener('change', function () {
        const file = this.files[0];
        if (file) {
            const maxSize = 16 * 1024 * 1024; // 16MB
            if (file.size > maxSize) {
                showToast('File size must be less than 16MB', 'danger');
                this.value = '';
            }
        }
    });
});

// Loading state for buttons (except auth and upload forms)
const submitButtons = document.querySelectorAll('button[type="submit"]');
submitButtons.forEach(button => {
    const form = button.closest('form');
    // Skip auth forms and upload form
    if (form && (form.id === 'registerForm' || form.id === 'uploadForm' || form.action.includes('/login') || form.action.includes('/register') || form.action.includes('/upload'))) {
        return; // Don't add loading state to these forms
    }

    button.addEventListener('click', function () {
        if (form && form.checkValidity()) {
            this.disabled = true;
            const originalText = this.innerHTML;
            this.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Processing...';

            setTimeout(() => {
                this.disabled = false;
                this.innerHTML = originalText;
            }, 3000);
        }
    });
});
