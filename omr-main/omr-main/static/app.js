/**
 * OMR Scanner — YKS Frontend Application
 * Supports multi-section results (Türkçe, Sosyal, Matematik, Fen)
 */

// ===== DOM Elements =====
const uploadZone = document.getElementById('uploadZone');
const fileInput = document.getElementById('fileInput');
const filePreview = document.getElementById('filePreview');
const fileName = document.getElementById('fileName');
const fileSize = document.getElementById('fileSize');
const removeFile = document.getElementById('removeFile');
const scanBtn = document.getElementById('scanBtn');
const uploadSection = document.getElementById('uploadSection');
const loadingSection = document.getElementById('loadingSection');
const resultsSection = document.getElementById('resultsSection');
const errorSection = document.getElementById('errorSection');
const errorMessage = document.getElementById('errorMessage');
const retryBtn = document.getElementById('retryBtn');
const newScanBtn = document.getElementById('newScanBtn');
const copyJsonBtn = document.getElementById('copyJsonBtn');
const downloadJsonBtn = document.getElementById('downloadJsonBtn');
const toggleJson = document.getElementById('toggleJson');
const jsonOutput = document.getElementById('jsonOutput');
const sectionTabs = document.getElementById('sectionTabs');
const sectionContent = document.getElementById('sectionContent');

// Stats
const statTotal = document.getElementById('statTotal');
const statAnswered = document.getElementById('statAnswered');
const statBlank = document.getElementById('statBlank');
const statMultiple = document.getElementById('statMultiple');

// ===== State =====
let selectedFile = null;
let lastResult = null;

// ===== File Upload =====
uploadZone.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) handleFileSelect(e.target.files[0]);
});

uploadZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadZone.classList.add('dragover');
});

uploadZone.addEventListener('dragleave', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
});

uploadZone.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadZone.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) handleFileSelect(e.dataTransfer.files[0]);
});

function handleFileSelect(file) {
    const ext = file.name.split('.').pop().toLowerCase();
    const allowedExts = ['png', 'jpg', 'jpeg', 'bmp', 'tiff', 'tif', 'pdf'];

    if (!allowedExts.includes(ext)) {
        showError('Desteklenmeyen dosya formatı. PNG, JPG, PDF, BMP veya TIFF dosyası yükleyin.');
        return;
    }
    if (file.size > 20 * 1024 * 1024) {
        showError('Dosya boyutu 20MB\'dan büyük olamaz.');
        return;
    }

    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatFileSize(file.size);
    filePreview.style.display = 'block';
    uploadZone.style.display = 'none';
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

removeFile.addEventListener('click', () => resetUpload());

function resetUpload() {
    selectedFile = null;
    fileInput.value = '';
    filePreview.style.display = 'none';
    uploadZone.style.display = '';
}

// ===== Scan =====
scanBtn.addEventListener('click', () => {
    if (selectedFile) performScan(selectedFile);
});

async function performScan(file) {
    showSection('loading');
    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch('/api/scan', {
            method: 'POST',
            body: formData
        });
        const data = await response.json();

        if (!response.ok || !data.success) {
            showError(data.error || data.detail || 'Bilinmeyen bir hata oluştu.');
            return;
        }

        lastResult = data;
        displayResults(data);
        showSection('results');
    } catch (err) {
        showError('Sunucuya bağlanılamadı. Sunucunun çalıştığından emin olun.');
    }
}

// ===== Display Results =====
function displayResults(data) {
    // Total stats
    statTotal.textContent = data.total_questions;
    statAnswered.textContent = data.total_stats.answered;
    statBlank.textContent = data.total_stats.blank;
    statMultiple.textContent = data.total_stats.multiple_marked;

    const sectionKeys = Object.keys(data.sections);

    // Build tabs
    sectionTabs.innerHTML = '';
    sectionContent.innerHTML = '';

    sectionKeys.forEach((key, idx) => {
        const section = data.sections[key];

        // Tab button
        const tab = document.createElement('button');
        tab.className = 'section-tab' + (idx === 0 ? ' active' : '');
        tab.dataset.section = key;
        tab.innerHTML = `
            <span class="tab-name">${section.name}</span>
            <span class="tab-stats">${section.stats.answered}/${section.total_questions} cevap</span>
        `;
        tab.addEventListener('click', () => switchTab(key));
        sectionTabs.appendChild(tab);

        // Section panel
        const panel = document.createElement('div');
        panel.className = 'section-panel' + (idx === 0 ? ' active' : '');
        panel.id = `panel-${key}`;
        panel.innerHTML = buildSectionHTML(section);
        sectionContent.appendChild(panel);
    });

    // JSON output
    jsonOutput.textContent = JSON.stringify(data, null, 2);
}

function buildSectionHTML(section) {
    let html = '';

    // Section mini stats
    html += `
        <div class="section-stats">
            <div class="section-stat">
                <span class="dot answered"></span>
                Cevaplanan: <strong>${section.stats.answered}</strong>
            </div>
            <div class="section-stat">
                <span class="dot blank"></span>
                Boş: <strong>${section.stats.blank}</strong>
            </div>
            <div class="section-stat">
                <span class="dot multiple"></span>
                Çoklu: <strong>${section.stats.multiple_marked}</strong>
            </div>
        </div>
    `;

    // Answer grid
    html += '<div class="answers-panel"><div class="answers-grid">';

    for (let i = 1; i <= section.total_questions; i++) {
        const answer = section.answers[String(i)];
        if (!answer) continue;

        let valueClass = 'blank';
        let valueText = 'Boş';
        let confidenceDot = '';

        if (answer.multiple_marked) {
            valueClass = 'multiple';
            valueText = answer.multiple_marked.join(', ');
        } else if (answer.selected) {
            valueClass = 'answered';
            valueText = answer.selected;

            let dotClass = 'confidence-low';
            if (answer.confidence >= 0.7) dotClass = 'confidence-high';
            else if (answer.confidence >= 0.4) dotClass = 'confidence-medium';
            confidenceDot = `<span class="confidence-dot ${dotClass}"></span>`;
        }

        html += `
            <div class="answer-cell">
                <span class="question-num">S${i}</span>
                <span class="answer-value ${valueClass}">${valueText}</span>
                ${confidenceDot}
            </div>
        `;
    }

    html += '</div></div>';
    return html;
}

function switchTab(key) {
    // Update tab active states
    document.querySelectorAll('.section-tab').forEach(t => {
        t.classList.toggle('active', t.dataset.section === key);
    });
    // Update panel visibility
    document.querySelectorAll('.section-panel').forEach(p => {
        p.classList.toggle('active', p.id === `panel-${key}`);
    });
}

// ===== JSON Actions =====
copyJsonBtn.addEventListener('click', () => {
    if (!lastResult) return;
    navigator.clipboard.writeText(JSON.stringify(lastResult, null, 2)).then(() => {
        copyJsonBtn.classList.add('copied');
        const orig = copyJsonBtn.innerHTML;
        copyJsonBtn.innerHTML = `
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="20 6 9 17 4 12"/>
            </svg>
            Kopyalandı!
        `;
        setTimeout(() => {
            copyJsonBtn.classList.remove('copied');
            copyJsonBtn.innerHTML = orig;
        }, 2000);
    });
});

downloadJsonBtn.addEventListener('click', () => {
    if (!lastResult) return;
    const blob = new Blob([JSON.stringify(lastResult, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'omr_result.json';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
});

toggleJson.addEventListener('click', () => {
    const isHidden = jsonOutput.style.display === 'none';
    jsonOutput.style.display = isHidden ? 'block' : 'none';
    toggleJson.classList.toggle('open', isHidden);
});

// ===== Navigation =====
newScanBtn.addEventListener('click', () => {
    resetUpload();
    lastResult = null;
    showSection('upload');
});

retryBtn.addEventListener('click', () => {
    if (selectedFile) performScan(selectedFile);
    else { resetUpload(); showSection('upload'); }
});

// ===== Section Management =====
function showSection(section) {
    uploadSection.style.display = section === 'upload' ? '' : 'none';
    loadingSection.style.display = section === 'loading' ? '' : 'none';
    resultsSection.style.display = section === 'results' ? '' : 'none';
    errorSection.style.display = section === 'error' ? '' : 'none';
}

function showError(message) {
    errorMessage.textContent = message;
    showSection('error');
}
