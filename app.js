// ALPR Application JavaScript

class ALPRApp {
    constructor() {
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.setupFileUpload();
        this.setupNavigation();
    }

    setupEventListeners() {
        // Form submissions
        const forms = document.querySelectorAll('form');
        forms.forEach(form => {
            form.addEventListener('submit', this.handleFormSubmit.bind(this));
        });

        // File upload
        const fileInput = document.getElementById('imageFile');
        if (fileInput) {
            fileInput.addEventListener('change', this.handleFileSelect.bind(this));
        }

        // Drag and drop
        const uploadArea = document.querySelector('.upload-area');
        if (uploadArea) {
            uploadArea.addEventListener('dragover', this.handleDragOver.bind(this));
            uploadArea.addEventListener('dragleave', this.handleDragLeave.bind(this));
            uploadArea.addEventListener('drop', this.handleDrop.bind(this));
        }
    }

    setupFileUpload() {
        const uploadArea = document.querySelector('.upload-area');
        const fileInput = document.getElementById('imageFile');

        if (uploadArea && fileInput) {
            uploadArea.addEventListener('click', () => {
                fileInput.click();
            });
        }
    }

    setupNavigation() {
        // Navigation active state
        const currentPath = window.location.pathname;
        const navLinks = document.querySelectorAll('nav a');
        
        navLinks.forEach(link => {
            if (link.getAttribute('href') === currentPath) {
                link.classList.add('active');
            }
        });
    }

    handleFormSubmit(event) {
        const form = event.target;
        
        if (form.id === 'uploadForm') {
            event.preventDefault();
            this.handleImageUpload(form);
        }
    }

    handleFileSelect(event) {
        const file = event.target.files[0];
        if (file) {
            this.displaySelectedFile(file);
        }
    }

    handleDragOver(event) {
        event.preventDefault();
        event.currentTarget.classList.add('dragover');
    }

    handleDragLeave(event) {
        event.currentTarget.classList.remove('dragover');
    }

    handleDrop(event) {
        event.preventDefault();
        event.currentTarget.classList.remove('dragover');
        
        const files = event.dataTransfer.files;
        if (files.length > 0) {
            const fileInput = document.getElementById('imageFile');
            if (fileInput) {
                fileInput.files = files;
                this.displaySelectedFile(files[0]);
            }
        }
    }

    displaySelectedFile(file) {
        const fileName = document.getElementById('fileName');
        const fileSize = document.getElementById('fileSize');
        
        if (fileName) {
            fileName.textContent = file.name;
        }
        
        if (fileSize) {
            const sizeInMB = (file.size / (1024 * 1024)).toFixed(2);
            fileSize.textContent = `Size: ${sizeInMB} MB`;
        }

        // Display image preview
        const preview = document.getElementById('imagePreview');
        if (preview) {
            const reader = new FileReader();
            reader.onload = (e) => {
                preview.src = e.target.result;
                preview.style.display = 'block';
            };
            reader.readAsDataURL(file);
        }
    }

    async handleImageUpload(form) {
        const formData = new FormData(form);
        const loading = document.querySelector('.loading');
        const results = document.getElementById('results');
        
        // Show loading
        if (loading) {
            loading.style.display = 'block';
        }
        
        if (results) {
            results.innerHTML = '';
        }

        try {
            const response = await fetch('/api/upload', {
                method: 'POST',
                body: formData
            });

            const result = await response.json();

            if (response.ok) {
                this.displayResults(result);
            } else {
                this.displayError(result.error || 'Upload failed');
            }
        } catch (error) {
            this.displayError('Network error: ' + error.message);
        } finally {
            // Hide loading
            if (loading) {
                loading.style.display = 'none';
            }
        }
    }

    displayResults(result) {
        const results = document.getElementById('results');
        if (!results) return;

        const successClass = result.success ? 'alert-success' : 'alert-error';
        const statusText = result.success ? 'Detection Successful' : 'Detection Failed';

        const html = `
            <div class="alert ${successClass}">
                <h4>${statusText}</h4>
                <div class="plate-number">${result.plate_number}</div>
                <div class="confidence">Confidence: ${(result.confidence * 100).toFixed(1)}%</div>
                <div class="method">Method: ${result.method}</div>
                <div class="processing-time">Processing Time: ${result.processing_time.toFixed(2)}s</div>
            </div>
        `;

        results.innerHTML = html;
    }

    displayError(message) {
        const results = document.getElementById('results');
        if (!results) return;

        const html = `
            <div class="alert alert-error">
                <h4>Error</h4>
                <p>${message}</p>
            </div>
        `;

        results.innerHTML = html;
    }

    async loadHistory() {
        try {
            const response = await fetch('/api/history');
            const history = await response.json();

            this.displayHistory(history);
        } catch (error) {
            console.error('Error loading history:', error);
        }
    }

    displayHistory(history) {
        const historyContainer = document.getElementById('historyContainer');
        if (!historyContainer) return;

        if (history.length === 0) {
            historyContainer.innerHTML = '<p>No detection history available.</p>';
            return;
        }

        const html = `
            <table class="table">
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>Image</th>
                        <th>Plate Number</th>
                        <th>Confidence</th>
                        <th>Date</th>
                    </tr>
                </thead>
                <tbody>
                    ${history.map(item => `
                        <tr>
                            <td>${item.id}</td>
                            <td>
                                <img src="/uploads/${item.image_filename}" 
                                     alt="License Plate" 
                                     style="width: 100px; height: auto; border-radius: 5px;">
                            </td>
                            <td><strong>${item.detected_plate}</strong></td>
                            <td>${(item.confidence * 100).toFixed(1)}%</td>
                            <td>${new Date(item.created_at).toLocaleString()}</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;

        historyContainer.innerHTML = html;
    }

    showAlert(message, type = 'info') {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type}`;
        alertDiv.textContent = message;

        const container = document.querySelector('.container');
        if (container) {
            container.insertBefore(alertDiv, container.firstChild);

            // Auto-remove after 5 seconds
            setTimeout(() => {
                if (alertDiv.parentNode) {
                    alertDiv.parentNode.removeChild(alertDiv);
                }
            }, 5000);
        }
    }
}

// Initialize app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.alprApp = new ALPRApp();
    
    // Load history if on history page
    if (window.location.pathname === '/history') {
        window.alprApp.loadHistory();
    }
});

// Utility functions
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

function validateImageFile(file) {
    const allowedTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif'];
    const maxSize = 16 * 1024 * 1024; // 16MB

    if (!allowedTypes.includes(file.type)) {
        return 'Please select a valid image file (JPEG, PNG, GIF)';
    }

    if (file.size > maxSize) {
        return 'File size must be less than 16MB';
    }

    return null;
}
