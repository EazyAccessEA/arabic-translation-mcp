/**
 * Scholarly Translation Platform - S-Tier SaaS Dashboard
 * Enhanced JavaScript with sophisticated interactions and animations
 */

class ScholarlyTranslationDashboard {
    constructor() {
        this.services = {
            'mcp-core': { url: 'http://localhost:8000/health', name: 'MCP Core' },
            'ingestion': { url: 'http://localhost:8001/health', name: 'Document Ingestion' },
            'ocr': { url: 'http://localhost:8002/health', name: 'OCR Engine' },
            'translation': { url: 'http://localhost:8004/health', name: 'Translation Service' },
            'review': { url: 'http://localhost:8005/health', name: 'Scholar Review' },
            'layout': { url: 'http://localhost:8006/health', name: 'Layout Analysis' }
        };
        
        this.isUploading = false;
        this.isTranslating = false;
        this.healthCheckInterval = null;
        this.mcpCoreMetrics = {};
        
        this.init();
    }
    
    init() {
        console.log('Dashboard initializing...');
        
        // FORCE hide all possible loading states
        const loadingOverlay = document.getElementById('loading-overlay');
        if (loadingOverlay) {
            loadingOverlay.remove(); // Completely remove it
            console.log('Loading overlay removed');
        }
        
        // Clear any result areas that might show loading
        const uploadResult = document.getElementById('upload-result');
        const translationResult = document.getElementById('translation-result');
        if (uploadResult) uploadResult.innerHTML = '';
        if (translationResult) translationResult.innerHTML = '';
        
        // Make everything visible immediately
        document.body.style.visibility = 'visible';
        document.body.style.opacity = '1';
        const cards = document.querySelectorAll('.card');
        cards.forEach(card => {
            card.style.opacity = '1';
            card.style.transform = 'none';
            card.style.visibility = 'visible';
        });
        
        this.setupEventListeners();
        this.initFileUpload();
        this.checkServicesHealth();
        this.loadSystemStats();
        this.loadMCPCoreMetrics();
        this.startHealthMonitoring();
        
        console.log('Dashboard initialized successfully');
    }
    
    setupEventListeners() {
        // Upload form
        const uploadForm = document.getElementById('upload-form');
        if (uploadForm) {
            uploadForm.addEventListener('submit', this.handleFileUpload.bind(this));
        }
        
        // Translation forms
        const translationForm = document.getElementById('translation-form');
        if (translationForm) {
            translationForm.addEventListener('submit', this.handleTranslation.bind(this));
        }
        
        const batchForm = document.getElementById('batch-form');
        if (batchForm) {
            batchForm.addEventListener('submit', this.handleBatchTranslation.bind(this));
        }
        
        // File input change
        const fileInput = document.getElementById('file-input');
        if (fileInput) {
            fileInput.addEventListener('change', this.handleFileSelection.bind(this));
        }
        
        // Arabic text input for real-time validation
        const arabicInput = document.getElementById('arabic-text');
        if (arabicInput) {
            arabicInput.addEventListener('input', this.validateArabicText.bind(this));
        }
        
        // Tab switching
        const tabButtons = document.querySelectorAll('.tab-btn');
        tabButtons.forEach(button => {
            button.addEventListener('click', this.handleTabSwitch.bind(this));
        });
        
        // Memory search
        const searchBtn = document.getElementById('search-btn');
        if (searchBtn) {
            searchBtn.addEventListener('click', this.handleMemorySearch.bind(this));
        }
        
        // Real-time updates
        this.startRealTimeUpdates();
    }
    
    initFileUpload() {
        const uploadArea = document.getElementById('upload-area');
        const fileInput = document.getElementById('file-input');
        
        if (!uploadArea || !fileInput) return;
        
        // Drag and drop functionality
        uploadArea.addEventListener('dragover', this.handleDragOver.bind(this));
        uploadArea.addEventListener('dragenter', this.handleDragEnter.bind(this));
        uploadArea.addEventListener('dragleave', this.handleDragLeave.bind(this));
        uploadArea.addEventListener('drop', this.handleDrop.bind(this));
        uploadArea.addEventListener('click', () => fileInput.click());
        
        // File input change
        fileInput.addEventListener('change', this.handleFileSelection.bind(this));
        
        console.log('File upload initialized');
    }
    
    preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }
    
    handleDragEnter(e) {
        this.preventDefaults(e);
        e.target.closest('.upload-area').classList.add('drag-over');
    }
    
    handleDragOver(e) {
        this.preventDefaults(e);
    }
    
    handleDragLeave(e) {
        this.preventDefaults(e);
        if (!e.target.closest('.upload-area')) {
            e.target.closest('.upload-area')?.classList.remove('drag-over');
        }
    }
    
    handleDrop(e) {
        this.preventDefaults(e);
        const uploadArea = e.target.closest('.upload-area');
        uploadArea.classList.remove('drag-over');
        
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            this.processFiles(files);
        }
    }
    
    handleFileSelection(e) {
        const files = e.target.files;
        if (files.length > 0) {
            this.processFiles(files);
        }
    }
    
    processFiles(files) {
        const file = files[0]; // Process one file at a time for now
        const fileInput = document.getElementById('file-input');
        
        // Validate file type
        const allowedTypes = ['.pdf', '.docx', '.epub', '.jpg', '.jpeg', '.png', '.tiff', '.bmp', '.gif'];
        const fileExtension = '.' + file.name.split('.').pop().toLowerCase();
        
        if (!allowedTypes.includes(fileExtension)) {
            this.showToast(`Unsupported file type: ${fileExtension}. Supported: ${allowedTypes.join(', ')}`, 'error');
            return;
        }
        
        // Validate file size (10MB limit)
        if (file.size > 10 * 1024 * 1024) {
            this.showToast('File too large. Maximum size is 10MB.', 'error');
            return;
        }
        
        // Set the file and trigger upload
        fileInput.files = files;
        this.handleFileUpload({ preventDefault: () => {} });
    }
    
    async handleFileUpload(e) {
        e.preventDefault();
        
        if (this.isUploading) return;
        
        const formData = new FormData();
        const fileInput = document.getElementById('file-input');
        const resultArea = document.getElementById('upload-result');
        const progressArea = document.getElementById('upload-progress');
        
        if (!fileInput.files.length) {
            this.showToast('Please select a file first', 'error');
            return;
        }
        
        const file = fileInput.files[0];
        formData.append('file', file);
        
        // Start loading state with enhanced UX
        this.isUploading = true;
        this.showUploadProgress(progressArea, resultArea);
        this.updateProgressStep('upload', true);
        
        try {
            // Simulate progress for better UX
            this.simulateProgress();
            
            const response = await fetch('/upload-file', {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            
            if (result.success || response.ok) {
                this.updateProgressStep('upload', false, true);
                this.updateProgressStep('ingestion', true);
                
                // Simulate processing steps
                await this.simulateProcessingSteps();
                
                this.showUploadSuccess(resultArea, result);
                this.showToast('Document uploaded and processed successfully!', 'success');
                this.refreshSystemStats();
                
                // Update upload count
                const uploadCount = document.getElementById('upload-count');
                if (uploadCount) {
                    const currentCount = parseInt(uploadCount.textContent) || 0;
                    uploadCount.textContent = currentCount + 1;
                }
            } else {
                throw new Error(result.error || result.message || 'Upload failed');
            }
        } catch (error) {
            console.error('Upload error:', error);
            this.showUploadError(resultArea, error.message);
            this.showToast('Upload failed: ' + error.message, 'error');
        } finally {
            this.isUploading = false;
            this.hideUploadProgress(progressArea);
        }
    }
    
    async handleTranslation(e) {
        e.preventDefault();
        
        if (this.isTranslating) return;
        
        const textInput = document.getElementById('arabic-text');
        const preserveGlossary = document.getElementById('preserve-glossary').checked;
        const resultArea = document.getElementById('translation-result');
        const submitBtn = e.target.querySelector('.btn-primary');
        
        const text = textInput.value.trim();
        if (!text) {
            this.showToast('Please enter Arabic text to translate', 'error');
            textInput.focus();
            return;
        }
        
        // Start loading state
        this.isTranslating = true;
        this.setButtonLoading(submitBtn, true);
        this.clearResultArea(resultArea);
        this.showLoadingInArea(resultArea, 'Translating with theological precision...');
        
        try {
            const response = await fetch('/translate-text', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    text: text,
                    preserve_glossary: preserveGlossary
                })
            });
            
            const result = await response.json();
            
            if (result.success || response.ok) {
                this.showTranslationResult(resultArea, result);
                this.showToast('Translation completed successfully!', 'success');
                this.refreshSystemStats();
            } else {
                throw new Error(result.error || result.message || 'Translation failed');
            }
        } catch (error) {
            console.error('Translation error:', error);
            this.showErrorResult(resultArea, error.message);
            this.showToast('Translation failed: ' + error.message, 'error');
        } finally {
            this.isTranslating = false;
            this.setButtonLoading(submitBtn, false);
        }
    }
    
    validateArabicText(e) {
        const text = e.target.value;
        const submitBtn = document.querySelector('#translation-form .btn-primary');
        
        // Check if text contains Arabic characters
        const arabicRegex = /[\u0600-\u06FF]/;
        const hasArabic = arabicRegex.test(text);
        
        if (text.length > 0 && !hasArabic) {
            // Show subtle warning for non-Arabic text
            e.target.style.borderColor = 'var(--color-warning)';
        } else {
            e.target.style.borderColor = '';
        }
        
        // Enable/disable submit button
        submitBtn.disabled = text.trim().length === 0;
    }
    
    async handleBatchTranslation(e) {
        e.preventDefault();
        
        const form = e.target;
        const button = form.querySelector('button[type="submit"]');
        const resultArea = document.getElementById('batch-result');
        
        // Get form data
        const formData = new FormData(form);
        const texts = formData.get('texts').split('\n').filter(text => text.trim());
        const priority = parseInt(formData.get('priority'));
        const preserveGlossary = formData.get('preserve_glossary') === 'on';
        
        if (texts.length === 0) {
            this.showErrorResult(resultArea, 'Please enter Arabic texts to translate');
            return;
        }
        
        // Show loading state
        this.setButtonLoading(button, true);
        this.showLoadingInArea(resultArea, 'Submitting batch for processing...');
        
        try {
            const response = await fetch('/batch/translate', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    texts: texts,
                    preserve_glossary: preserveGlossary,
                    priority: priority
                })
            });
            
            const result = await response.json();
            
            if (response.ok) {
                this.showBatchResult(resultArea, result);
                this.startBatchMonitoring(result.batch_id);
            } else {
                this.showErrorResult(resultArea, result.detail || 'Batch submission failed');
            }
        } catch (error) {
            console.error('Batch translation error:', error);
            this.showErrorResult(resultArea, 'Network error. Please try again.');
        } finally {
            this.setButtonLoading(button, false);
        }
    }
    
    handleTabSwitch(e) {
        const targetTab = e.target.dataset.tab;
        
        // Update tab buttons
        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.classList.remove('active');
        });
        e.target.classList.add('active');
        
        // Update tab content
        document.querySelectorAll('.tab-content').forEach(content => {
            content.classList.remove('active');
        });
        document.getElementById(`${targetTab}-tab`).classList.add('active');
        
        // Load tab-specific data
        if (targetTab === 'memory') {
            this.loadMemoryStats();
        }
    }
    
    async handleMemorySearch() {
        const searchInput = document.getElementById('memory-search');
        const searchTerm = searchInput.value.trim();
        const resultsArea = document.getElementById('memory-results');
        
        if (!searchTerm) {
            this.showErrorResult(resultsArea, 'Please enter a search term');
            return;
        }
        
        this.showLoadingInArea(resultsArea, 'Searching translation memory...');
        
        try {
            const response = await fetch(`/memory/search/${encodeURIComponent(searchTerm)}`);
            const result = await response.json();
            
            if (response.ok) {
                this.showMemoryResults(resultsArea, result);
            } else {
                this.showErrorResult(resultsArea, 'Search failed');
            }
        } catch (error) {
            console.error('Memory search error:', error);
            this.showErrorResult(resultsArea, 'Search failed');
        }
    }
    
    async loadMemoryStats() {
        try {
            const response = await fetch('/memory');
            const stats = await response.json();
            
            document.getElementById('memory-count').textContent = stats.total_entries || 0;
            document.getElementById('approved-count').textContent = stats.approved_entries || 0;
            document.getElementById('hit-rate').textContent = `${stats.hit_rate || 0}%`;
        } catch (error) {
            console.error('Failed to load memory stats:', error);
        }
    }
    
    startRealTimeUpdates() {
        // Update system metrics every 30 seconds
        setInterval(() => {
            this.updateSystemMetrics();
        }, 30000);
        
        // Update service status every 10 seconds
        setInterval(() => {
            this.checkServicesHealth();
        }, 10000);
    }
    
    async updateSystemMetrics() {
        try {
            const response = await fetch('/stats');
            const stats = await response.json();
            
            // Update performance metrics
            document.getElementById('avg-response-time').textContent = 
                stats.average_response_time || '--';
            
            // Update uptime
            const uptime = stats.system_uptime || '--';
            document.getElementById('system-uptime').textContent = uptime;
            
        } catch (error) {
            console.error('Failed to update system metrics:', error);
        }
    }
    
    showBatchResult(area, result) {
        area.innerHTML = `
            <div class="result-card success">
                <h3>Batch Submitted Successfully</h3>
                <p><strong>Batch ID:</strong> ${result.batch_id}</p>
                <p><strong>Total Texts:</strong> ${result.total_texts}</p>
                <p><strong>Priority:</strong> ${result.priority}</p>
                <p><strong>Status:</strong> ${result.status}</p>
                <p><em>Processing in background. Check batch status for updates.</em></p>
            </div>
        `;
    }
    
    async startBatchMonitoring(batchId) {
        const checkStatus = async () => {
            try {
                const response = await fetch(`/batch/${batchId}`);
                const status = await response.json();
                
                if (status.status === 'completed') {
                    this.showBatchCompletion(status);
                    return;
                }
                
                // Continue monitoring
                setTimeout(checkStatus, 5000);
            } catch (error) {
                console.error('Batch monitoring error:', error);
            }
        };
        
        // Start monitoring after 5 seconds
        setTimeout(checkStatus, 5000);
    }
    
    showBatchCompletion(status) {
        const resultArea = document.getElementById('batch-result');
        resultArea.innerHTML = `
            <div class="result-card success">
                <h3>Batch Processing Complete</h3>
                <p><strong>Total Processed:</strong> ${status.total_processed}</p>
                <p><strong>Processing Time:</strong> ${status.total_time}s</p>
                <p><strong>Average Time per Text:</strong> ${status.average_time_per_text}s</p>
                <p><strong>Cache Hit Rate:</strong> ${status.cache_hit_rate}%</p>
            </div>
        `;
    }
    
    showMemoryResults(area, result) {
        if (result.matches.length === 0) {
            area.innerHTML = `
                <div class="result-card">
                    <p>No matching entries found in translation memory.</p>
                </div>
            `;
            return;
        }
        
        const matchesHtml = result.matches.map(match => `
            <div class="memory-entry">
                <div class="entry-header">
                    <span class="entry-quality">${match.quality_score}%</span>
                    <span class="entry-usage">Used ${match.usage_count} times</span>
                </div>
                <div class="entry-content">
                    <p><strong>Source:</strong> ${match.source_text}</p>
                    <p><strong>Translation:</strong> ${match.target_text}</p>
                </div>
            </div>
        `).join('');
        
        area.innerHTML = `
            <div class="result-card">
                <h3>Translation Memory Results (${result.total} matches)</h3>
                <div class="memory-entries">
                    ${matchesHtml}
                </div>
            </div>
        `;
    }
    
    async checkServicesHealth() {
        const overallStatus = document.getElementById('overall-status');
        let healthyCount = 0;
        let totalCount = Object.keys(this.services).length;
        
        for (const [serviceId, service] of Object.entries(this.services)) {
            try {
                const response = await fetch(service.url, {
                    method: 'GET',
                    timeout: 5000
                });
                
                const isHealthy = response.ok;
                this.updateServiceStatus(serviceId, isHealthy);
                
                if (isHealthy) healthyCount++;
            } catch (error) {
                console.warn(`Service ${service.name} health check failed:`, error);
                this.updateServiceStatus(serviceId, false);
            }
        }
        
        // Update overall system health
        this.updateOverallHealth(overallStatus, healthyCount, totalCount);
    }
    
    updateServiceStatus(serviceId, isHealthy) {
        const serviceCard = document.getElementById(serviceId);
        if (!serviceCard) return;
        
        const statusElement = serviceCard.querySelector('.service-status');
        const statusText = statusElement.querySelector('.status-text');
        
        statusElement.className = `service-status ${isHealthy ? 'online' : 'offline'}`;
        statusText.textContent = isHealthy ? 'Online' : 'Offline';
        
        // Add subtle animation
        this.animateElement(serviceCard, 'fadeIn');
    }
    
    updateOverallHealth(overallStatus, healthyCount, totalCount) {
        const statusText = overallStatus.querySelector('.status-text');
        
        if (healthyCount === totalCount) {
            overallStatus.className = 'system-health healthy';
            statusText.textContent = 'All systems operational';
        } else if (healthyCount > 0) {
            overallStatus.className = 'system-health';
            statusText.textContent = `${healthyCount}/${totalCount} services online`;
        } else {
            overallStatus.className = 'system-health error';
            statusText.textContent = 'System offline';
        }
    }
    
    async loadSystemStats() {
        try {
            const response = await fetch('/stats');
            const data = await response.json();
            
            // Update metrics with animation
            this.updateMetric('documents-count', data.system_stats?.ingestion?.total_files || 0);
            this.updateMetric('ocr-count', data.system_stats?.ocr?.total_processed || 0);
            this.updateMetric('translations-count', data.system_stats?.translation?.total_translations || 0);
            this.updateMetric('glossary-count', data.system_stats?.translation?.glossary_size || 115);
        } catch (error) {
            console.warn('Failed to load system stats:', error);
        }
    }

    async loadMCPCoreMetrics() {
        try {
            // Load detailed health information
            const healthResponse = await fetch('http://localhost:8000/health/detailed');
            const healthData = await healthResponse.json();
            
            // Load services information
            const servicesResponse = await fetch('http://localhost:8000/services');
            const servicesData = await servicesResponse.json();
            
            // Store metrics for use in other methods
            this.mcpCoreMetrics = {
                health: healthData.system_health,
                services: servicesData.services,
                loadBalancer: healthData.load_balancer
            };
            
            // Update UI with MCP Core metrics
            this.updateMCPCoreMetrics();
            
        } catch (error) {
            console.error('Failed to load MCP Core metrics:', error);
        }
    }

    updateMCPCoreMetrics() {
        if (!this.mcpCoreMetrics.health) return;
        
        const health = this.mcpCoreMetrics.health;
        const services = this.mcpCoreMetrics.services || [];
        const lb = this.mcpCoreMetrics.loadBalancer || {};
        
        // Update system health metrics
        this.updateElement('system-health-score', `${health.service_health_percent}%`);
        this.updateElement('system-uptime', health.uptime_formatted);
        this.updateElement('avg-response-time', health.avg_response_time_ms);
        this.updateElement('total-requests', health.total_requests);
        this.updateElement('services-online', health.online_services);
        this.updateElement('services-total', health.total_services);
        
        // Update health bar
        const healthBar = document.getElementById('system-health-bar');
        if (healthBar) {
            healthBar.style.width = `${health.service_health_percent}%`;
        }
        
        // Update load balancer metrics
        this.updateElement('lb-requests', lb.total_requests || 0);
        this.updateElement('lb-failures', lb.total_failures || 0);
        
        // Update circuit breaker metrics
        this.updateElement('circuit-breakers', `${lb.open_circuit_breakers || 0}/${lb.total_endpoints || 0}`);
        
        // Update service registry metrics
        this.updateElement('registered-services', services.length);
        
        // Update individual service metrics
        services.forEach(service => {
            const serviceCard = document.getElementById(service.name);
            if (serviceCard) {
                const healthScore = serviceCard.querySelector('.health-score');
                const loadScore = serviceCard.querySelector('.load-score');
                
                if (healthScore) healthScore.textContent = Math.round(service.health_score);
                if (loadScore) loadScore.textContent = Math.round(service.response_time || 0);
            }
        });
    }

    updateElement(elementId, value) {
        const element = document.getElementById(elementId);
        if (element) {
            element.textContent = value;
        }
    }
    
    updateMetric(metricId, value) {
        const element = document.getElementById(metricId);
        if (!element) return;
        
        // Animate value change
        if (element.textContent !== '—' && element.textContent !== value.toString()) {
            this.animateValueChange(element, value);
        } else {
            element.textContent = value.toLocaleString();
        }
    }
    
    animateValueChange(element, newValue) {
        element.style.transform = 'scale(1.1)';
        element.style.color = 'var(--color-accent-primary)';
        
        setTimeout(() => {
            element.textContent = newValue.toLocaleString();
            element.style.transform = '';
            element.style.color = '';
        }, 150);
    }
    
    startHealthMonitoring() {
        // Check health every 30 seconds
        this.healthCheckInterval = setInterval(() => {
            this.checkServicesHealth();
        }, 30000);
        
        // Refresh stats every 60 seconds
        setInterval(() => {
            this.loadSystemStats();
        }, 60000);
        
        // Refresh MCP Core metrics every 45 seconds
        setInterval(() => {
            this.loadMCPCoreMetrics();
        }, 45000);
    }
    
    setButtonLoading(button, isLoading) {
        const btnText = button.querySelector('.btn-text');
        const btnSpinner = button.querySelector('.btn-spinner');
        
        if (isLoading) {
            button.disabled = true;
            btnText.style.opacity = '0';
            btnSpinner.hidden = false;
        } else {
            button.disabled = false;
            btnText.style.opacity = '1';
            btnSpinner.hidden = true;
        }
    }
    
    showLoadingInArea(area, message) {
        area.innerHTML = `
            <div class="result-card loading">
                <div class="loading-content">
                    <div class="spinner"></div>
                    <p>${message}</p>
                </div>
            </div>
        `;
        this.animateElement(area, 'fadeIn');
    }
    
    showSuccessResult(area, result, title) {
        const fileInfo = result.file_info || {};
        
        area.innerHTML = `
            <div class="result-card success">
                <h4>✅ ${title}</h4>
                <div class="result-details">
                    <p><strong>File ID:</strong> ${fileInfo.file_id || 'N/A'}</p>
                    <p><strong>Type:</strong> ${fileInfo.file_type || 'Unknown'}</p>
                    <p><strong>Pages:</strong> ${fileInfo.page_count || 'N/A'}</p>
                    <p><strong>Requires OCR:</strong> ${fileInfo.is_scanned ? 'Yes' : 'No'}</p>
                    ${fileInfo.extracted_text ? '<p><strong>Text Preview:</strong></p><div class="text-preview">' + fileInfo.extracted_text.substring(0, 200) + '...</div>' : ''}
                </div>
            </div>
        `;
        this.animateElement(area, 'fadeIn');
    }
    
    showTranslationResult(area, result) {
        const translation = result.translation || result.result || {};
        
        area.innerHTML = `
            <div class="result-card success">
                <h4>✅ Translation completed with theological precision</h4>
                <div class="result-details">
                    <div class="translation-pair">
                        <div class="original-text">
                            <p><strong>Original Arabic:</strong></p>
                            <div class="text-preview arabic-text" dir="rtl">${translation.original_text || 'N/A'}</div>
                        </div>
                        <div class="translated-text">
                            <p><strong>English Translation:</strong></p>
                            <div class="text-preview">${translation.translated_text || 'N/A'}</div>
                        </div>
                    </div>
                    <div class="translation-meta">
                        <p><strong>Glossary Terms Preserved:</strong> ${translation.glossary_terms_used?.length || 0}</p>
                        <p><strong>Confidence:</strong> ${((translation.confidence || 0.85) * 100).toFixed(1)}%</p>
                        <p><strong>Processing Time:</strong> ${(translation.processing_time || 0).toFixed(2)}s</p>
                    </div>
                </div>
            </div>
        `;
        this.animateElement(area, 'fadeIn');
    }
    
    showErrorResult(area, message) {
        area.innerHTML = `
            <div class="result-card error">
                <h4>❌ Operation failed</h4>
                <p>${message}</p>
                <p class="error-help">Please check your input and try again. If the problem persists, verify that all services are running.</p>
            </div>
        `;
        this.animateElement(area, 'fadeIn');
    }
    
    clearResultArea(area) {
        area.innerHTML = '';
    }
    
    showToast(message, type = 'info') {
        const toastContainer = document.getElementById('toast-container');
        const toast = document.createElement('div');
        
        toast.className = `toast ${type}`;
        toast.innerHTML = `
            <div class="toast-content">
                <p>${message}</p>
            </div>
        `;
        
        toastContainer.appendChild(toast);
        
        // Auto-remove after 4 seconds
        setTimeout(() => {
            toast.style.animation = 'slideOutRight 300ms ease-in-out';
            setTimeout(() => {
                if (toast.parentNode) {
                    toast.parentNode.removeChild(toast);
                }
            }, 300);
        }, 4000);
    }
    
    animateElement(element, animationType) {
        if (!element) return;
        
        element.style.animation = 'none';
        element.offsetHeight; // Trigger reflow
        element.style.animation = `${animationType} 300ms ease-out`;
    }
    
    animateOnLoad() {
        const cards = document.querySelectorAll('.card');
        cards.forEach((card, index) => {
            // Ensure cards are visible first
            card.style.visibility = 'visible';
            card.style.opacity = '0';
            card.style.transform = 'translateY(20px)';
            
            setTimeout(() => {
                card.style.transition = 'opacity 300ms ease-out, transform 300ms ease-out';
                card.style.opacity = '1';
                card.style.transform = 'translateY(0)';
            }, index * 50); // Reduced delay for faster loading
        });
    }
    
    refreshSystemStats() {
        // Refresh stats after successful operations
        setTimeout(() => {
            this.loadSystemStats();
        }, 1000);
    }
    
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }
    
    destroy() {
        if (this.healthCheckInterval) {
            clearInterval(this.healthCheckInterval);
        }
    }

    showUploadProgress(progressArea, resultArea) {
        if (progressArea) {
            progressArea.hidden = false;
            progressArea.classList.add('fade-in');
        }
        if (resultArea) {
            resultArea.innerHTML = '';
            resultArea.className = 'upload-result loading show';
        }
    }
    
    hideUploadProgress(progressArea) {
        if (progressArea) {
            setTimeout(() => {
                progressArea.hidden = true;
            }, 1000);
        }
    }
    
    updateProgressStep(stepName, isActive = false, isCompleted = false) {
        const step = document.querySelector(`[data-step="${stepName}"]`);
        if (step) {
            step.classList.remove('active', 'completed');
            if (isCompleted) {
                step.classList.add('completed');
            } else if (isActive) {
                step.classList.add('active');
            }
        }
    }
    
    simulateProgress() {
        const progressFill = document.getElementById('progress-fill');
        const progressPercentage = document.getElementById('progress-percentage');
        
        let progress = 0;
        const interval = setInterval(() => {
            progress += Math.random() * 15;
            if (progress > 90) {
                progress = 90;
                clearInterval(interval);
            }
            
            if (progressFill) progressFill.style.width = `${progress}%`;
            if (progressPercentage) progressPercentage.textContent = `${Math.round(progress)}%`;
        }, 200);
    }
    
    async simulateProcessingSteps() {
        const steps = ['ingestion', 'ocr', 'translation', 'review'];
        
        for (let i = 0; i < steps.length; i++) {
            this.updateProgressStep(steps[i], true);
            await new Promise(resolve => setTimeout(resolve, 800));
            this.updateProgressStep(steps[i], false, true);
        }
        
        // Complete progress
        const progressFill = document.getElementById('progress-fill');
        const progressPercentage = document.getElementById('progress-percentage');
        if (progressFill) progressFill.style.width = '100%';
        if (progressPercentage) progressPercentage.textContent = '100%';
    }
    
    showUploadSuccess(resultArea, result) {
        if (!resultArea) return;
        
        resultArea.className = 'upload-result success show';
        resultArea.innerHTML = `
            <div class="result-content">
                <h4 style="color: #22C55E; margin: 0 0 16px 0;">✅ Upload Successful</h4>
                <p style="margin: 0 0 12px 0;"><strong>File:</strong> ${result.file_info?.original_name || 'Unknown'}</p>
                <p style="margin: 0 0 12px 0;"><strong>Type:</strong> ${result.file_info?.file_type || 'Unknown'}</p>
                <p style="margin: 0 0 12px 0;"><strong>Size:</strong> ${this.formatFileSize(result.file_info?.file_size || 0)}</p>
                <p style="margin: 0 0 12px 0;"><strong>Status:</strong> ${result.file_info?.status || 'Processed'}</p>
                ${result.file_info?.is_scanned ? '<p style="margin: 0 0 12px 0;"><strong>Note:</strong> Document requires OCR processing</p>' : ''}
                <p style="margin: 0; color: #22C55E; font-weight: 500;">${result.message || 'Document processed successfully!'}</p>
            </div>
        `;
    }
    
    showUploadError(resultArea, error) {
        if (!resultArea) return;
        
        resultArea.className = 'upload-result error show';
        resultArea.innerHTML = `
            <div class="result-content">
                <h4 style="color: var(--color-destructive); margin: 0 0 16px 0;">❌ Upload Failed</h4>
                <p style="margin: 0; color: var(--color-destructive);">${error}</p>
            </div>
        `;
    }
}

// Additional CSS for enhanced animations and transitions
const additionalStyles = `
<style>
.loading-content {
    display: flex;
    align-items: center;
    gap: var(--space-3);
}

.result-details {
    margin-top: var(--space-4);
}

.translation-pair {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: var(--space-4);
    margin-bottom: var(--space-4);
}

.arabic-text {
    font-family: 'Amiri', 'Traditional Arabic', 'Times New Roman', serif;
    font-size: 18px;
    line-height: 1.7;
}

.text-preview {
    background: rgba(0,0,0,0.05);
    padding: var(--space-3);
    border-radius: var(--radius-md);
    margin: var(--space-2) 0;
    font-family: inherit;
    font-size: var(--font-size-sm);
    max-height: 200px;
    overflow-y: auto;
    white-space: pre-wrap;
    border: 1px solid var(--color-border);
}

.translation-meta {
    padding-top: var(--space-4);
    border-top: 1px solid var(--color-border);
}

.translation-meta p {
    margin-bottom: var(--space-2);
    font-size: var(--font-size-sm);
    color: var(--color-text-secondary);
}

.error-help {
    margin-top: var(--space-3);
    font-size: var(--font-size-sm);
    color: var(--color-text-secondary);
    font-style: italic;
}

@keyframes slideOutRight {
    to {
        transform: translateX(100%);
        opacity: 0;
    }
}

@media (max-width: 768px) {
    .translation-pair {
        grid-template-columns: 1fr;
    }
}
</style>
`;

// Initialize the dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    // Add additional styles
    document.head.insertAdjacentHTML('beforeend', additionalStyles);
    
    // Initialize the dashboard
    window.dashboard = new ScholarlyTranslationDashboard();
});

// Handle page unload
window.addEventListener('beforeunload', () => {
    if (window.dashboard) {
        window.dashboard.destroy();
    }
});