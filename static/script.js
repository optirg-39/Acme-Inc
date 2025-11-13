// Get DOM elements
const uploadArea = document.getElementById('uploadArea');
const fileInput = document.getElementById('fileInput');
const fileName = document.getElementById('fileName');
const uploadBtn = document.getElementById('uploadBtn');
const progressContainer = document.getElementById('progressContainer');
const progressBar = document.getElementById('progressBar');
const statusText = document.getElementById('statusText');
const percentText = document.getElementById('percentText');
const statusMessage = document.getElementById('statusMessage');

let selectedFile = null;
let eventSource = null;

// Click to upload
uploadArea.addEventListener('click', () => {
    fileInput.click();
});

// Drag and drop handlers
uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.classList.add('drag-over');
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.classList.remove('drag-over');
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.classList.remove('drag-over');
    
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFileSelect(files[0]);
    }
});

// File input change
fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
        handleFileSelect(e.target.files[0]);
    }
});

function handleFileSelect(file) {
    if (!file.name.endsWith('.csv')) {
        showError('Please select a CSV file');
        return;
    }

    selectedFile = file;
    fileName.textContent = `📄 ${file.name} (${formatFileSize(file.size)})`;
    fileName.style.display = 'block';
    uploadBtn.style.display = 'block';
    statusMessage.style.display = 'none';
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' bytes';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(2) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
}

// Upload button click
uploadBtn.addEventListener('click', async () => {
    if (!selectedFile) return;

    uploadBtn.disabled = true;
    uploadBtn.textContent = 'Uploading...';
    progressContainer.style.display = 'block';
    statusMessage.style.display = 'none';

    try {
        const formData = new FormData();
        formData.append('file', selectedFile);

        const response = await fetch('/post/upload', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Upload failed');
        }

        const data = await response.json();
        const taskId = data.task_id;

        // Start listening to progress via SSE
        startProgressMonitoring(taskId);

    } catch (error) {
        showError('Upload failed: ' + error.message);
        resetUploadButton();
    }
});

function startProgressMonitoring(taskId) {
    // Close existing connection if any
    if (eventSource) {
        eventSource.close();
    }

    eventSource = new EventSource(`/progress/stream/${taskId}`);

    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        updateProgress(data);
    };

    eventSource.onerror = (error) => {
        console.error('SSE Error:', error);
        eventSource.close();
        
        // Fallback to polling if SSE fails
        pollProgress(taskId);
    };
}

async function pollProgress(taskId) {
    const pollInterval = setInterval(async () => {
        try {
            const response = await fetch(`/progress/${taskId}`);
            const data = await response.json();
            
            updateProgress(data);

            if (data.status === 'Completed' || data.status === 'Failed') {
                clearInterval(pollInterval);
            }
        } catch (error) {
            console.error('Polling error:', error);
            clearInterval(pollInterval);
            showError('Failed to fetch progress');
        }
    }, 1000);
}

function updateProgress(data) {
    const percent = Math.round(data.percent || 0);
    
    progressBar.style.width = percent + '%';
    progressBar.textContent = percent + '%';
    statusText.textContent = data.status || 'Processing...';
    percentText.textContent = percent + '%';

    if (data.status === 'Completed') {
        showSuccess(`Import completed successfully! Processed all records.`);
        if (eventSource) eventSource.close();
        resetAfterCompletion();
    } else if (data.status === 'Failed') {
        showError('Import failed: ' + (data.detail || 'Unknown error'));
        if (eventSource) eventSource.close();
        resetUploadButton();
    }
}

function showSuccess(message) {
    statusMessage.className = 'status-message status-success';
    statusMessage.innerHTML = `✅ ${message}`;
    statusMessage.style.display = 'block';
}

function showError(message, detail = '') {
    statusMessage.className = 'status-message status-error';
    statusMessage.innerHTML = `
        ❌ ${message}
        ${detail ? `<div class="error-details">${detail}</div>` : ''}
        <button class="retry-btn" onclick="retryUpload()">Retry Upload</button>
    `;
    statusMessage.style.display = 'block';
}

function retryUpload() {
    statusMessage.style.display = 'none';
    progressContainer.style.display = 'none';
    progressBar.style.width = '0%';
    progressBar.textContent = '0%';
    resetUploadButton();
}

function resetUploadButton() {
    uploadBtn.disabled = false;
    uploadBtn.textContent = 'Upload File';
    uploadBtn.style.display = 'block';
}

function resetAfterCompletion() {
    setTimeout(() => {
        selectedFile = null;
        fileInput.value = '';
        fileName.style.display = 'none';
        uploadBtn.style.display = 'none';
        progressContainer.style.display = 'none';
        uploadBtn.disabled = false;
        uploadBtn.textContent = 'Upload File';
    }, 3000);
}

// Make retryUpload globally available
window.retryUpload = retryUpload;