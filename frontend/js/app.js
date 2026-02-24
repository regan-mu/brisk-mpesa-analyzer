/**
 * M-Pesa Statement Analyzer - Frontend Application
 */

// API Base URL
const API_BASE = window.location.origin;

// State
let currentView = 'upload';
let currentStatementId = null;
let statements = [];

// DOM Elements
const elements = {
    // Views
    uploadView: document.getElementById('upload-view'),
    statementsView: document.getElementById('statements-view'),
    
    // Upload
    uploadArea: document.getElementById('upload-area'),
    fileInput: document.getElementById('file-input'),
    browseBtn: document.getElementById('browse-btn'),
    uploadProgress: document.getElementById('upload-progress'),
    uploadingFilename: document.getElementById('uploading-filename'),
    progressPercent: document.getElementById('progress-percent'),
    progressFill: document.getElementById('progress-fill'),
    statusText: document.getElementById('status-text'),
    
    // Password Modal
    passwordModal: document.getElementById('password-modal'),
    pdfPassword: document.getElementById('pdf-password'),
    cancelPassword: document.getElementById('cancel-password'),
    submitPassword: document.getElementById('submit-password'),
    
    // Recent Uploads
    uploadsList: document.getElementById('uploads-list'),
    
    // Statements
    statementsGrid: document.getElementById('statements-grid'),
    statusFilter: document.getElementById('status-filter'),
    
    // Statement Modal
    statementModal: document.getElementById('statement-modal'),
    modalOverlay: document.getElementById('modal-overlay'),
    closeModal: document.getElementById('close-modal'),
    modalTitle: document.getElementById('modal-title'),
    statementInfo: document.getElementById('statement-info'),
    extractedText: document.getElementById('extracted-text'),
    parseBtn: document.getElementById('parse-btn'),
    deleteBtn: document.getElementById('delete-btn'),
    transactionsSummary: document.getElementById('transactions-summary'),
    transactionsBody: document.getElementById('transactions-body'),
    
    // Tabs
    tabBtns: document.querySelectorAll('.tab-btn'),
    tabInfo: document.getElementById('tab-info'),
    tabText: document.getElementById('tab-text'),
    tabTransactions: document.getElementById('tab-transactions'),
    
    // Toast
    toastContainer: document.getElementById('toast-container'),
};

// Pending password unlock
let pendingPasswordStatementId = null;
let pendingPasswordFile = null;

// ============ Initialization ============

document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initUpload();
    initPasswordModal();
    initStatementModal();
    initTabs();
    loadStatements();
});

// ============ Navigation ============

function initNavigation() {
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const view = btn.dataset.view;
            switchView(view);
        });
    });
}

function switchView(view) {
    currentView = view;
    
    // Update nav buttons
    document.querySelectorAll('.nav-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.view === view);
    });
    
    // Update views
    document.querySelectorAll('.view').forEach(v => {
        v.classList.remove('active');
    });
    
    document.getElementById(`${view}-view`).classList.add('active');
    
    // Load data if needed
    if (view === 'statements') {
        loadStatements();
    }
}

// ============ Upload ============

function initUpload() {
    const { uploadArea, fileInput, browseBtn } = elements;
    
    // Click to browse
    browseBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        fileInput.click();
    });
    
    uploadArea.addEventListener('click', () => {
        fileInput.click();
    });
    
    // File selection
    fileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            uploadFile(file);
        }
    });
    
    // Drag and drop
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
        
        const file = e.dataTransfer.files[0];
        if (file && file.type === 'application/pdf') {
            uploadFile(file);
        } else {
            showToast('Please upload a PDF file', 'error');
        }
    });
    
    // Status filter
    elements.statusFilter.addEventListener('change', loadStatements);
}

async function uploadFile(file, password = null) {
    const { uploadArea, uploadProgress, uploadingFilename, progressFill, progressPercent, statusText } = elements;
    
    // Show progress
    uploadArea.style.display = 'none';
    uploadProgress.style.display = 'block';
    uploadingFilename.textContent = file.name;
    progressFill.style.width = '0%';
    progressPercent.textContent = '0%';
    statusText.textContent = 'Uploading...';
    
    try {
        const formData = new FormData();
        formData.append('file', file);
        if (password) {
            formData.append('password', password);
        }
        
        // Simulate progress for better UX
        let progress = 0;
        const progressInterval = setInterval(() => {
            progress += Math.random() * 15;
            if (progress > 90) progress = 90;
            progressFill.style.width = `${progress}%`;
            progressPercent.textContent = `${Math.round(progress)}%`;
        }, 200);
        
        const response = await fetch(`${API_BASE}/api/upload/`, {
            method: 'POST',
            body: formData,
        });
        
        clearInterval(progressInterval);
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.detail || 'Upload failed');
        }
        
        // Complete progress
        progressFill.style.width = '100%';
        progressPercent.textContent = '100%';
        
        if (data.status === 'pending_password') {
            // Need password
            statusText.textContent = 'PDF is password-protected';
            pendingPasswordStatementId = data.id;
            pendingPasswordFile = file;
            showPasswordModal();
        } else {
            // Trigger AI analysis automatically
            statusText.textContent = 'Analyzing statement with AI...';
            await analyzeStatementAI(data.id);
            
            statusText.textContent = 'Analysis complete!';
            showToast('Statement uploaded and analyzed', 'success');
            
            // Refresh recent uploads and show the analyzed statement
            setTimeout(() => {
                resetUploadArea();
                loadRecentUploads();
                viewStatement(data.id);  // Open statement modal with analysis
            }, 500);
        }
        
    } catch (error) {
        console.error('Upload error:', error);
        statusText.textContent = `Error: ${error.message}`;
        showToast(error.message, 'error');
        
        setTimeout(resetUploadArea, 2000);
    }
}

function resetUploadArea() {
    elements.uploadArea.style.display = 'block';
    elements.uploadProgress.style.display = 'none';
    elements.fileInput.value = '';
}

// ============ Password Modal ============

function initPasswordModal() {
    const { cancelPassword, submitPassword, pdfPassword } = elements;
    
    cancelPassword.addEventListener('click', () => {
        hidePasswordModal();
        resetUploadArea();
        pendingPasswordStatementId = null;
        pendingPasswordFile = null;
    });
    
    submitPassword.addEventListener('click', submitPasswordUnlock);
    
    pdfPassword.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            submitPasswordUnlock();
        }
    });
}

function showPasswordModal() {
    elements.passwordModal.style.display = 'flex';
    elements.pdfPassword.value = '';
    elements.pdfPassword.focus();
}

function hidePasswordModal() {
    elements.passwordModal.style.display = 'none';
}

async function submitPasswordUnlock() {
    const password = elements.pdfPassword.value;
    
    if (!password) {
        showToast('Please enter the password', 'warning');
        return;
    }
    
    hidePasswordModal();
    
    if (pendingPasswordStatementId) {
        // Unlock existing statement
        await unlockStatement(pendingPasswordStatementId, password);
    } else if (pendingPasswordFile) {
        // Re-upload with password
        await uploadFile(pendingPasswordFile, password);
    }
    
    pendingPasswordStatementId = null;
    pendingPasswordFile = null;
}

async function unlockStatement(statementId, password) {
    elements.statusText.textContent = 'Unlocking PDF...';
    
    try {
        const formData = new FormData();
        formData.append('password', password);
        
        const response = await fetch(`${API_BASE}/api/upload/${statementId}/unlock`, {
            method: 'POST',
            body: formData,
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.detail || 'Unlock failed');
        }
        
        // Trigger AI analysis automatically
        elements.statusText.textContent = 'Analyzing statement with AI...';
        await analyzeStatementAI(statementId);
        
        elements.statusText.textContent = 'Analysis complete!';
        showToast('Statement unlocked and analyzed', 'success');
        
        setTimeout(() => {
            resetUploadArea();
            loadRecentUploads();
            viewStatement(statementId);  // Open statement modal with analysis
        }, 500);
        
    } catch (error) {
        console.error('Unlock error:', error);
        showToast(error.message, 'error');
        
        // Show password modal again
        pendingPasswordStatementId = statementId;
        showPasswordModal();
    }
}

// ============ Recent Uploads ============

async function loadRecentUploads() {
    try {
        const response = await fetch(`${API_BASE}/api/statements/?page=1&page_size=5`);
        const data = await response.json();
        
        renderRecentUploads(data.statements);
    } catch (error) {
        console.error('Error loading recent uploads:', error);
    }
}

function renderRecentUploads(uploads) {
    const container = elements.uploadsList;
    
    if (!uploads || uploads.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>No uploads yet</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = uploads.map(upload => `
        <div class="upload-item" onclick="viewStatement(${upload.id})">
            <div class="upload-item-info">
                <div class="upload-item-icon">
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="20" height="20">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                        <polyline points="14 2 14 8 20 8"/>
                    </svg>
                </div>
                <div class="upload-item-details">
                    <h4>${upload.original_filename}</h4>
                    <p>${formatDate(upload.created_at)} · ${formatFileSize(upload.file_size)}</p>
                </div>
            </div>
            <span class="upload-item-status status-${upload.status}">${formatStatus(upload.status)}</span>
        </div>
    `).join('');
}

// ============ Statements List ============

async function loadStatements() {
    const status = elements.statusFilter.value;
    
    try {
        let url = `${API_BASE}/api/statements/?page=1&page_size=50`;
        if (status) {
            url += `&status=${status}`;
        }
        
        const response = await fetch(url);
        const data = await response.json();
        
        statements = data.statements;
        renderStatements(statements);
        
        // Also update recent uploads
        loadRecentUploads();
        
    } catch (error) {
        console.error('Error loading statements:', error);
        showToast('Failed to load statements', 'error');
    }
}

function renderStatements(stmts) {
    const container = elements.statementsGrid;
    
    if (!stmts || stmts.length === 0) {
        container.innerHTML = `
            <div class="empty-state" style="grid-column: 1 / -1;">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                    <polyline points="14 2 14 8 20 8"/>
                </svg>
                <p>No statements found. Upload your first M-Pesa statement!</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = stmts.map(stmt => `
        <div class="statement-card" onclick="viewStatement(${stmt.id})">
            <div class="statement-card-header">
                <h3>${stmt.original_filename}</h3>
                <span class="upload-item-status status-${stmt.status}">${formatStatus(stmt.status)}</span>
            </div>
            <div class="statement-card-body">
                <div class="stat-row">
                    <span class="stat-label">Uploaded</span>
                    <span class="stat-value">${formatDate(stmt.created_at)}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Transactions</span>
                    <span class="stat-value">${stmt.transaction_count || 0}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Money In</span>
                    <span class="stat-value money-in">${formatCurrency(stmt.total_money_in)}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Money Out</span>
                    <span class="stat-value money-out">${formatCurrency(stmt.total_money_out)}</span>
                </div>
            </div>
        </div>
    `).join('');
}

// ============ Statement Modal ============

function initStatementModal() {
    elements.closeModal.addEventListener('click', hideStatementModal);
    elements.modalOverlay.addEventListener('click', hideStatementModal);
    elements.parseBtn.addEventListener('click', parseCurrentStatement);
    elements.deleteBtn.addEventListener('click', deleteCurrentStatement);
}

function initTabs() {
    elements.tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tab = btn.dataset.tab;
            switchTab(tab);
        });
    });
}

function switchTab(tab) {
    // Update buttons
    elements.tabBtns.forEach(btn => {
        btn.classList.toggle('active', btn.dataset.tab === tab);
    });
    
    // Update content - hide all tabs first
    const tabAnalysis = document.getElementById('tab-analysis');
    elements.tabInfo.style.display = 'none';
    elements.tabText.style.display = 'none';
    elements.tabTransactions.style.display = 'none';
    if (tabAnalysis) tabAnalysis.style.display = 'none';
    
    // Show selected tab
    if (tab === 'analysis' && tabAnalysis) {
        tabAnalysis.style.display = 'block';
    } else if (tab === 'info') {
        elements.tabInfo.style.display = 'block';
    } else if (tab === 'text') {
        elements.tabText.style.display = 'block';
    } else if (tab === 'transactions') {
        elements.tabTransactions.style.display = 'block';
    }
    
    // Load transactions if needed
    if (tab === 'transactions' && currentStatementId) {
        loadTransactions(currentStatementId);
    }
}

async function viewStatement(id) {
    currentStatementId = id;
    
    try {
        // Fetch statement details
        const response = await fetch(`${API_BASE}/api/statements/${id}`);
        const statement = await response.json();
        
        // Update modal title
        elements.modalTitle.textContent = statement.original_filename;
        
        // Render info
        renderStatementInfo(statement);
        
        // Fetch and render text if available
        if (statement.status === 'completed' || statement.status === 'analyzed') {
            await loadStatementText(id);
        } else {
            elements.extractedText.textContent = 'Text not available. Statement needs to be processed.';
        }
        
        // Load AI analysis if available
        const analysisData = await loadStatementAnalysis(id);
        renderAnalysis(analysisData);
        
        // Show modal - default to Analysis tab
        elements.statementModal.style.display = 'block';
        switchTab('analysis');
        
    } catch (error) {
        console.error('Error loading statement:', error);
        showToast('Failed to load statement details', 'error');
    }
}

function renderStatementInfo(statement) {
    elements.statementInfo.innerHTML = `
        <div class="info-item">
            <label>Status</label>
            <span class="upload-item-status status-${statement.status}">${formatStatus(statement.status)}</span>
        </div>
        <div class="info-item">
            <label>File Size</label>
            <span>${formatFileSize(statement.file_size)}</span>
        </div>
        <div class="info-item">
            <label>Uploaded</label>
            <span>${formatDateTime(statement.created_at)}</span>
        </div>
        <div class="info-item">
            <label>Processed</label>
            <span>${statement.processed_at ? formatDateTime(statement.processed_at) : 'Not processed'}</span>
        </div>
        <div class="info-item">
            <label>Account Name</label>
            <span>${statement.account_name || 'Not extracted'}</span>
        </div>
        <div class="info-item">
            <label>Phone Number</label>
            <span>${statement.phone_number || 'Not extracted'}</span>
        </div>
        <div class="info-item">
            <label>Total Money In</label>
            <span class="money-in" style="font-weight: 600;">${formatCurrency(statement.total_money_in)}</span>
        </div>
        <div class="info-item">
            <label>Total Money Out</label>
            <span class="money-out" style="font-weight: 600;">${formatCurrency(statement.total_money_out)}</span>
        </div>
    `;
    
    // Update parse button state
    elements.parseBtn.disabled = statement.status !== 'completed';
}

async function loadStatementText(id) {
    try {
        const response = await fetch(`${API_BASE}/api/upload/${id}/text`);
        
        if (!response.ok) {
            const error = await response.json();
            elements.extractedText.textContent = `Error: ${error.detail || 'Failed to load text'}`;
            return;
        }
        
        const data = await response.json();
        elements.extractedText.textContent = data.text || 'No text extracted';
        
    } catch (error) {
        console.error('Error loading text:', error);
        elements.extractedText.textContent = 'Failed to load extracted text';
    }
}

async function loadTransactions(statementId) {
    try {
        // Load summary
        const summaryResponse = await fetch(`${API_BASE}/api/statements/${statementId}/summary`);
        const summary = await summaryResponse.json();
        
        renderTransactionsSummary(summary);
        
        // Load transactions
        const txResponse = await fetch(`${API_BASE}/api/statements/${statementId}/transactions?page_size=100`);
        const txData = await txResponse.json();
        
        renderTransactions(txData.transactions);
        
    } catch (error) {
        console.error('Error loading transactions:', error);
        elements.transactionsSummary.innerHTML = '<p>Failed to load transactions</p>';
    }
}

function renderTransactionsSummary(summary) {
    elements.transactionsSummary.innerHTML = `
        <div class="summary-card">
            <h4>Total Transactions</h4>
            <div class="value">${summary.total_transactions}</div>
        </div>
        <div class="summary-card">
            <h4>Money In</h4>
            <div class="value positive">${formatCurrency(summary.total_money_in)}</div>
        </div>
        <div class="summary-card">
            <h4>Money Out</h4>
            <div class="value negative">${formatCurrency(summary.total_money_out)}</div>
        </div>
        <div class="summary-card">
            <h4>Net Flow</h4>
            <div class="value ${summary.net_flow >= 0 ? 'positive' : 'negative'}">${formatCurrency(summary.net_flow)}</div>
        </div>
    `;
}

function renderTransactions(transactions) {
    if (!transactions || transactions.length === 0) {
        elements.transactionsBody.innerHTML = `
            <tr>
                <td colspan="7" style="text-align: center; padding: 2rem;">
                    No transactions found. Click "Parse Transactions" to extract them.
                </td>
            </tr>
        `;
        return;
    }
    
    elements.transactionsBody.innerHTML = transactions.map(tx => `
        <tr>
            <td>${tx.transaction_date ? formatDate(tx.transaction_date) : '-'}</td>
            <td>${tx.receipt_number || '-'}</td>
            <td>${formatTransactionType(tx.transaction_type)}</td>
            <td title="${tx.details || ''}">${truncate(tx.details || tx.other_party_name || '-', 30)}</td>
            <td class="money-in">${tx.money_in > 0 ? formatCurrency(tx.money_in) : '-'}</td>
            <td class="money-out">${tx.money_out > 0 ? formatCurrency(tx.money_out) : '-'}</td>
            <td>${tx.balance !== null ? formatCurrency(tx.balance) : '-'}</td>
        </tr>
    `).join('');
}

async function parseCurrentStatement() {
    if (!currentStatementId) return;
    
    elements.parseBtn.disabled = true;
    elements.parseBtn.innerHTML = '<span class="loading-spinner"></span> Parsing...';
    
    try {
        const response = await fetch(`${API_BASE}/api/statements/${currentStatementId}/parse`, {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.detail || 'Parsing failed');
        }
        
        showToast(`Parsed ${data.transactions_found} transactions`, 'success');
        
        // Reload everything
        viewStatement(currentStatementId);
        loadStatements();
        
    } catch (error) {
        console.error('Parse error:', error);
        showToast(error.message, 'error');
    } finally {
        elements.parseBtn.disabled = false;
        elements.parseBtn.innerHTML = 'Parse Transactions';
    }
}

async function deleteCurrentStatement() {
    if (!currentStatementId) return;
    
    if (!confirm('Are you sure you want to delete this statement? This action cannot be undone.')) {
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE}/api/statements/${currentStatementId}`, {
            method: 'DELETE'
        });
        
        if (!response.ok) {
            const data = await response.json();
            throw new Error(data.detail || 'Delete failed');
        }
        
        showToast('Statement deleted', 'success');
        hideStatementModal();
        loadStatements();
        
    } catch (error) {
        console.error('Delete error:', error);
        showToast(error.message, 'error');
    }
}

function hideStatementModal() {
    elements.statementModal.style.display = 'none';
    currentStatementId = null;
}

// ============ Toast Notifications ============

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <span class="toast-message">${message}</span>
        <button class="toast-close">&times;</button>
    `;
    
    toast.querySelector('.toast-close').addEventListener('click', () => {
        toast.remove();
    });
    
    elements.toastContainer.appendChild(toast);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.remove();
        }
    }, 5000);
}

// ============ Utility Functions ============

function formatDate(dateStr) {
    if (!dateStr) return '-';
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: 'numeric'
    });
}

function formatDateTime(dateStr) {
    if (!dateStr) return '-';
    const date = new Date(dateStr);
    return date.toLocaleString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function formatFileSize(bytes) {
    if (!bytes) return '0 B';
    const units = ['B', 'KB', 'MB', 'GB'];
    let i = 0;
    while (bytes >= 1024 && i < units.length - 1) {
        bytes /= 1024;
        i++;
    }
    return `${bytes.toFixed(1)} ${units[i]}`;
}

function formatCurrency(amount) {
    if (amount === null || amount === undefined) return 'KES 0.00';
    return `KES ${amount.toLocaleString('en-KE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function formatStatus(status) {
    const statusMap = {
        'completed': 'Completed',
        'analyzed': 'Analyzed',
        'pending': 'Pending',
        'pending_password': 'Needs Password',
        'processing': 'Processing',
        'failed': 'Failed'
    };
    return statusMap[status] || status;
}

function formatTransactionType(type) {
    const typeMap = {
        'send_money': 'Send Money',
        'receive_money': 'Receive',
        'pay_bill': 'Pay Bill',
        'buy_goods': 'Buy Goods',
        'withdraw': 'Withdraw',
        'deposit': 'Deposit',
        'airtime': 'Airtime',
        'bank_transfer': 'Bank Transfer',
        'reversal': 'Reversal',
        'charge': 'Charge',
        'other': 'Other'
    };
    return typeMap[type] || type || 'Unknown';
}

// ============ AI Analysis Functions ============

/**
 * Trigger AI analysis for a statement
 */
async function analyzeStatementAI(statementId) {
    try {
        const response = await fetch(`${API_BASE}/api/statements/${statementId}/analyze`, {
            method: 'POST'
        });
        
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Analysis failed');
        }
        
        return await response.json();
    } catch (error) {
        console.error('AI analysis error:', error);
        showToast(`Analysis error: ${error.message}`, 'warning');
        return null;
    }
}

/**
 * Load AI analysis for a statement
 */
async function loadStatementAnalysis(statementId) {
    try {
        const response = await fetch(`${API_BASE}/api/statements/${statementId}/analysis`);
        
        if (!response.ok) {
            // No analysis yet - that's okay
            return null;
        }
        
        return await response.json();
    } catch (error) {
        console.error('Error loading analysis:', error);
        return null;
    }
}

/**
 * Render AI analysis results
 */
function renderAnalysis(analysisData) {
    const container = document.getElementById('tab-analysis-content');
    if (!container) return;
    
    if (!analysisData || !analysisData.analysis) {
        container.innerHTML = `
            <div class="empty-state">
                <p>No AI analysis available yet.</p>
                <button class="btn btn-primary" onclick="triggerAnalysis()">Analyze Now</button>
            </div>
        `;
        return;
    }
    
    const analysis = analysisData.analysis;
    const clientInfo = analysis.client_info || {};
    const statementInfo = analysis.statement_info || {};
    const cashflow = analysis.cashflow || {};
    const loanSummary = analysis.loan_analysis_summary || {};
    const loans = analysis.loans_detected || [];
    const confidence = analysis.analysis_confidence || {};
    
    container.innerHTML = `
        <!-- Client & Statement Info -->
        <div class="analysis-section">
            <h4>📋 Client Information</h4>
            <div class="info-grid">
                <div class="info-item">
                    <label>Client Name</label>
                    <span>${clientInfo.name || 'Not found'}</span>
                </div>
                <div class="info-item">
                    <label>Phone Number</label>
                    <span>${clientInfo.phone_number || 'Not found'}</span>
                </div>
                <div class="info-item">
                    <label>Statement Period</label>
                    <span>${statementInfo.period_start || '?'} to ${statementInfo.period_end || '?'}</span>
                </div>
                <div class="info-item">
                    <label>Request Date</label>
                    <span>${statementInfo.request_date || 'Not found'}</span>
                </div>
            </div>
        </div>
        
        <!-- Cashflow Summary -->
        <div class="analysis-section">
            <h4>💰 Cashflow Summary</h4>
            <div class="cashflow-cards">
                <div class="cashflow-card money-in-card">
                    <div class="cashflow-label">Money In</div>
                    <div class="cashflow-value">${formatCurrency(cashflow.total_money_in || 0)}</div>
                </div>
                <div class="cashflow-card money-out-card">
                    <div class="cashflow-label">Money Out</div>
                    <div class="cashflow-value">${formatCurrency(cashflow.total_money_out || 0)}</div>
                </div>
                <div class="cashflow-card net-card ${(cashflow.net_cashflow || 0) >= 0 ? 'positive' : 'negative'}">
                    <div class="cashflow-label">Net Cashflow</div>
                    <div class="cashflow-value">${formatCurrency(cashflow.net_cashflow || 0)}</div>
                </div>
            </div>
            <div class="balance-info">
                <span><strong>Opening Balance:</strong> ${formatCurrency(cashflow.opening_balance)}</span>
                <span><strong>Closing Balance:</strong> ${formatCurrency(cashflow.closing_balance)}</span>
            </div>
        </div>
        
        <!-- Loan Analysis -->
        <div class="analysis-section">
            <h4>🏦 Loan Analysis</h4>
            <div class="loan-summary-cards">
                <div class="summary-card">
                    <h5>Loans Detected</h5>
                    <div class="value">${loanSummary.total_loans_detected || 0}</div>
                </div>
                <div class="summary-card">
                    <h5>Total Borrowed</h5>
                    <div class="value">${formatCurrency(loanSummary.total_borrowed || 0)}</div>
                </div>
                <div class="summary-card">
                    <h5>Total Repaid</h5>
                    <div class="value">${formatCurrency(loanSummary.total_loan_repayments || 0)}</div>
                </div>
                <div class="summary-card">
                    <h5>Active Loans</h5>
                    <div class="value ${loanSummary.has_active_loans ? 'warning' : 'success'}">
                        ${loanSummary.has_active_loans ? 'Yes' : 'No'}
                    </div>
                </div>
            </div>
            
            ${loans.length > 0 ? `
                <div class="loans-list">
                    <h5>Detected Loans</h5>
                    ${loans.map(loan => `
                        <div class="loan-card">
                            <div class="loan-header">
                                <span class="loan-provider">${loan.credit_provider}</span>
                                <span class="loan-status status-${loan.repayment_status}">${loan.repayment_status}</span>
                            </div>
                            <div class="loan-details">
                                <div class="loan-detail">
                                    <label>Loan Amount</label>
                                    <span class="loan-amount">${formatCurrency(loan.loan_amount)}</span>
                                </div>
                                <div class="loan-detail">
                                    <label>Disbursed</label>
                                    <span>${loan.disbursement_date || 'Unknown'}</span>
                                </div>
                                <div class="loan-detail">
                                    <label>Total Repaid</label>
                                    <span>${formatCurrency(loan.total_repaid)}</span>
                                </div>
                                <div class="loan-detail">
                                    <label>Est. Remaining</label>
                                    <span class="remaining-amount">${formatCurrency(loan.estimated_remaining)}</span>
                                </div>
                            </div>
                            ${loan.installments_paid && loan.installments_paid.length > 0 ? `
                                <div class="installments">
                                    <h6>Installments (${loan.installments_paid.length})</h6>
                                    <div class="installments-list">
                                        ${loan.installments_paid.map(inst => `
                                            <div class="installment">
                                                <span>${inst.date || 'Unknown date'}</span>
                                                <span>${formatCurrency(inst.amount)}</span>
                                            </div>
                                        `).join('')}
                                    </div>
                                </div>
                            ` : ''}
                        </div>
                    `).join('')}
                </div>
            ` : '<p class="no-loans">No loans detected in this statement period.</p>'}
        </div>
        
        <!-- Analysis Confidence -->
        <div class="analysis-section confidence-section">
            <div class="confidence-badge confidence-${confidence.overall || 'medium'}">
                Analysis Confidence: ${(confidence.overall || 'medium').toUpperCase()}
            </div>
            ${confidence.notes ? `<p class="confidence-notes">${confidence.notes}</p>` : ''}
            <p class="analyzed-at">Analyzed: ${analysisData.analyzed_at ? formatDateTime(analysisData.analyzed_at) : 'Unknown'}</p>
        </div>
    `;
}

/**
 * Trigger analysis for current statement
 */
async function triggerAnalysis() {
    if (!currentStatementId) return;
    
    showToast('Starting AI analysis...', 'info');
    
    const result = await analyzeStatementAI(currentStatementId);
    
    if (result) {
        showToast('Analysis complete!', 'success');
        renderAnalysis(result);
    }
}

function truncate(str, maxLength) {
    if (!str) return '';
    return str.length > maxLength ? str.substring(0, maxLength) + '...' : str;
}

// Make viewStatement available globally
window.viewStatement = viewStatement;
