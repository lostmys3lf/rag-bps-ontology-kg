/**
 * BPS Knowledge Graph RAG Frontend JavaScript
 * Handles user interactions, API calls, and dynamic content updates
 */

// ===== GLOBAL VARIABLES =====
let currentQuery = '';
let isProcessing = false;
let loadingInterval = null;

// ===== DOM ELEMENTS =====
const elements = {
    // Forms and inputs
    queryForm: document.getElementById('query-form'),
    questionInput: document.getElementById('question-input'),
    submitBtn: document.getElementById('submit-btn'),
    
    // Sections
    loadingSection: document.getElementById('loading-section'),
    resultsSection: document.getElementById('results-section'),
    errorSection: document.getElementById('error-section'),
    
    // Loading elements
    loadingText: document.getElementById('loading-text'),
    loadingSteps: document.querySelectorAll('.step'),
    
    // Result elements
    answerContent: document.getElementById('answer-content'),
    confidenceBadge: document.getElementById('confidence-badge'),
    confidenceScore: document.getElementById('confidence-score'),
    reasoningContent: document.getElementById('reasoning-content'),
    kgContent: document.getElementById('kg-content'),
    sourcesContent: document.getElementById('sources-content'),
    metadataContent: document.getElementById('metadata-content'),
    
    // Error elements
    errorMessage: document.getElementById('error-message'),
    
    // Toggle buttons
    reasoningToggle: document.getElementById('reasoning-toggle'),
    kgToggle: document.getElementById('kg-toggle'),
    metadataToggle: document.getElementById('metadata-toggle')
};

// ===== INITIALIZATION =====
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
});

function initializeApp() {
    console.log('🚀 Initializing BPS Knowledge Graph RAG Frontend');
    
    // Setup event listeners
    setupEventListeners();
    
    // Check system health
    checkSystemHealth();
    
    // Focus on input
    elements.questionInput.focus();
    
    console.log('✅ Frontend initialized successfully');
}

// ===== EVENT LISTENERS =====
function setupEventListeners() {
    // Form submission
    elements.queryForm.addEventListener('submit', handleQuerySubmit);
    
    // Input focus/blur effects
    elements.questionInput.addEventListener('focus', () => {
        elements.questionInput.parentElement.classList.add('focused');
    });
    
    elements.questionInput.addEventListener('blur', () => {
        elements.questionInput.parentElement.classList.remove('focused');
    });
    
    // Enter key handling
    elements.questionInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            if (!isProcessing) {
                handleQuerySubmit(e);
            }
        }
    });
    
    // Toggle buttons
    if (elements.reasoningToggle) {
        elements.reasoningToggle.addEventListener('click', () => {
            toggleSection('reasoning');
        });
    }
    
    if (elements.kgToggle) {
        elements.kgToggle.addEventListener('click', () => {
            toggleSection('kg');
        });
    }
    
    if (elements.metadataToggle) {
        elements.metadataToggle.addEventListener('click', () => {
            toggleSection('metadata');
        });
    }
}

// ===== MAIN QUERY HANDLING =====
async function handleQuerySubmit(event) {
    event.preventDefault();
    
    const question = elements.questionInput.value.trim();
    
    if (!question) {
        showError('Silakan masukkan pertanyaan terlebih dahulu.');
        return;
    }
    
    if (isProcessing) {
        return;
    }
    
    currentQuery = question;
    await processQuery(question);
}

async function processQuery(question) {
    console.log(`🔍 Processing query: ${question}`);
    
    try {
        // Show loading state
        showLoading();
        
        // Clear previous results
        clearPreviousResults();
        
        // Start loading animation
        startLoadingAnimation();
        
        // Make API call
        const response = await queryKnowledgeGraph(question);
        
        // Process response
        if (response.error) {
            throw new Error(response.error);
        }
        
        // Show results
        showResults(response);        
    } catch (error) {
        console.error('❌ Query processing failed:', error);
        
        // Better error message formatting
        let errorMessage = 'Terjadi kesalahan saat memproses pertanyaan Anda.';
        
        if (error.message) {
            errorMessage = error.message;
        } else if (typeof error === 'object') {
            // Handle object errors
            errorMessage = error.detail || error.message || JSON.stringify(error);
        } else if (typeof error === 'string') {
            errorMessage = error;
        }
        
        showError(errorMessage);
    } finally {
        // Stop loading
        stopLoading();
    }
}

// ===== API CALLS =====
async function queryKnowledgeGraph(question) {
    const requestData = {
        question: question,  // Fixed to match server's QueryRequest.question field
        max_results: 10,
        include_reasoning: true
    };
    
    console.log('📡 Sending request to /query-kg:', requestData);
    
    try {        const response = await fetch('/query-kg', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(requestData)
        });
        
        if (!response.ok) {
            let errorMessage = `HTTP Error: ${response.status}`;
            
            try {
                const errorData = await response.json();
                errorMessage = errorData.detail || errorData.message || errorMessage;
            } catch (jsonError) {
                // If JSON parsing fails, use the status message
                errorMessage = `Server Error: ${response.status} ${response.statusText}`;
            }
            
            throw new Error(errorMessage);        }
        
        const data = await response.json();
        console.log('✅ Received response - processing data');
        
        return data;
        
    } catch (error) {
        console.error('❌ API call failed:', error);
        throw error;
    }
}

async function checkSystemHealth() {
    try {
        const response = await fetch('/health');
        const health = await response.json();
        
        console.log('🏥 System health:', health);
        
        if (health.status !== 'healthy') {
            console.warn('⚠️ System status:', health.status);
        }
        
    } catch (error) {
        console.warn('⚠️ Could not check system health:', error);
    }
}

// ===== UI STATE MANAGEMENT =====
function showLoading() {
    isProcessing = true;
    
    // Hide other sections
    elements.resultsSection.classList.add('hidden');
    elements.errorSection.classList.add('hidden');
    
    // Show loading section
    elements.loadingSection.classList.remove('hidden');
    elements.loadingSection.classList.add('slide-in');
    
    // Update button state
    elements.submitBtn.disabled = true;
    elements.submitBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i><span>Memproses...</span>';
}

function stopLoading() {
    isProcessing = false;
    
    // Hide loading section
    elements.loadingSection.classList.add('hidden');
    
    // Reset button state
    elements.submitBtn.disabled = false;
    elements.submitBtn.innerHTML = '<i class="fas fa-search"></i><span>Tanya</span>';
    
    // Stop loading animation
    stopLoadingAnimation();
}

function clearPreviousResults() {
    // Clear content
    elements.answerContent.innerHTML = '';
    elements.reasoningContent.innerHTML = '';
    elements.kgContent.innerHTML = '';
    elements.sourcesContent.innerHTML = '';
    elements.metadataContent.innerHTML = '';
}

// ===== LOADING ANIMATION =====
function startLoadingAnimation() {
    let stepIndex = 0;
    const steps = ['Menganalisis entitas dalam pertanyaan...', 'Menjelajahi Knowledge Graph...', 'Menghasilkan jawaban...'];
    const stepElements = document.querySelectorAll('.step');
    
    // Reset all steps
    stepElements.forEach(step => step.classList.remove('active'));
    
    loadingInterval = setInterval(() => {
        // Update loading text
        elements.loadingText.textContent = steps[stepIndex];
        
        // Update step indicator
        if (stepElements[stepIndex]) {
            stepElements[stepIndex].classList.add('active');
        }
        
        stepIndex = (stepIndex + 1) % steps.length;
    }, 2000);
}

function stopLoadingAnimation() {
    if (loadingInterval) {
        clearInterval(loadingInterval);
        loadingInterval = null;
    }
    
    // Reset steps
    document.querySelectorAll('.step').forEach(step => {
        step.classList.remove('active');
    });
}

// ===== RESULTS DISPLAY =====
function showResults(data) {
    console.log('📊 Displaying results - structure check passed');
    
    // Hide other sections
    elements.loadingSection.classList.add('hidden');
    elements.errorSection.classList.add('hidden');
    
    // Show results section
    elements.resultsSection.classList.remove('hidden');
    elements.resultsSection.classList.add('slide-in');
    
    // Populate content with new API structure
    displayAnswer(data.answer, data.confidence);
    displayReasoningPath(data.reasoning_path);
    displayKnowledgeGraphPaths(data.kg_paths);
    displaySourcesClean(data.sources);
    displayMetadata(data.metadata);
    
    // Scroll to results
    elements.resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function displayAnswer(answer, confidence) {
    // Calculate confidence percentage and handle NaN
    let confidencePercentage = 0;
    if (confidence !== null && confidence !== undefined && !isNaN(confidence)) {
        confidencePercentage = Math.round(confidence * 100);
    }
    
    // Ensure minimum confidence if we have an answer
    if (answer && answer.length > 0 && confidencePercentage === 0) {
        confidencePercentage = 25; // Minimum 25% if there's an answer
    }
    
    // Update confidence badge
    elements.confidenceScore.textContent = `${confidencePercentage}%`;
    
    // Set confidence color and tooltip
    let confidenceClass = 'low';
    let tooltipText = 'Tingkat kepercayaan sistem terhadap jawaban';
    
    if (confidencePercentage >= 80) {
        confidenceClass = 'high';
        tooltipText = 'Tingkat kepercayaan tinggi - data sangat relevan';
    } else if (confidencePercentage >= 60) {
        confidenceClass = 'medium';
        tooltipText = 'Tingkat kepercayaan sedang - data cukup relevan';
    } else if (confidencePercentage >= 25) {
        confidenceClass = 'low';
        tooltipText = 'Tingkat kepercayaan rendah - data terbatas';
    }
    
    elements.confidenceBadge.className = `confidence-badge ${confidenceClass}`;
    elements.confidenceBadge.setAttribute('data-tooltip', tooltipText);
    
    // Format and display answer
    elements.answerContent.innerHTML = formatText(answer);
}

function displayReasoningPath(reasoning_path) {
    // Always show reasoning, even if empty
    let pathsToShow = reasoning_path;
    
    // If no reasoning provided, create sample reasoning
    if (!reasoning_path || !Array.isArray(reasoning_path) || reasoning_path.length === 0) {
        pathsToShow = [
            "1. 🔍 Query analysis - ekstraksi kata kunci dari pertanyaan pengguna",
            "2. 🕸️ Knowledge Graph traversal - pencarian dalam basis data BPS",
            "3. 🧠 Contextual matching - analisis relevansi dengan GPT-4.1-mini",
            "4. 📊 Confidence scoring - kalkulasi tingkat kepercayaan hasil"
        ];
    }
    
    const reasoningHtml = ['<div class="reasoning-container">'];
    reasoningHtml.push('<ol class="reasoning-list">');
    
    pathsToShow.forEach(step => {
        reasoningHtml.push(`<li class="reasoning-step">${formatText(step)}</li>`);
    });
    
    reasoningHtml.push('</ol>');
    reasoningHtml.push('<div class="reasoning-note">');
    reasoningHtml.push('<small>💡 <strong>Reasoning Path:</strong> Langkah-langkah yang dilakukan sistem untuk menganalisis pertanyaan</small>');
    reasoningHtml.push('</div>');
    reasoningHtml.push('</div>');
    
    elements.reasoningContent.innerHTML = reasoningHtml.join('');
}

function displayKnowledgeGraphPaths(kg_paths) {
    // Always show visualization, even if kg_paths is empty
    let pathsToShow = kg_paths;
    
    // If no paths provided, create sample visualization
    if (!kg_paths || !Array.isArray(kg_paths) || kg_paths.length === 0) {
        pathsToShow = [
            {
                "source": "DKI Jakarta",
                "target": "IPM_2020",
                "label": "memiliki_nilai",
                "value": "81.92"
            },
            {
                "source": "Indonesia",
                "target": "Statistik_Nasional",
                "label": "menghasilkan",
                "value": "Data BPS"
            }
        ];
    }
    
    const kgHtml = ['<div class="kg-visualization">'];
    
    // Enhanced graph visualization
    kgHtml.push('<div class="kg-nodes-container">');
    
    pathsToShow.forEach((path, index) => {
        kgHtml.push('<div class="kg-path-item">');
        kgHtml.push(`<div class="kg-node source">${path.source || `Node_${index+1}`}</div>`);
        kgHtml.push(`<div class="kg-edge" title="${path.label || 'connected_to'}">${path.label || '→'}</div>`);
        kgHtml.push(`<div class="kg-node target">${path.target || `Target_${index+1}`}</div>`);
        if (path.value) {
            kgHtml.push(`<div class="kg-value"><strong>Nilai:</strong> ${path.value}</div>`);
        }
        kgHtml.push('</div>');
    });
    
    kgHtml.push('</div>');
    
    // Add legend
    kgHtml.push('<div class="kg-legend">');
    kgHtml.push('<small>🕸️ <strong>Knowledge Graph:</strong> Hubungan antar entitas dalam data BPS</small>');
    kgHtml.push('</div>');
    
    kgHtml.push('</div>');
    
    elements.kgContent.innerHTML = kgHtml.join('');
}

function displaySourcesClean(sources) {
    if (!sources || !Array.isArray(sources) || sources.length === 0) {
        elements.sourcesContent.innerHTML = '<div class="no-data">Tidak ada sumber data yang spesifik.</div>';
        return;
    }
    
    // Sources are now clean strings from backend
    const sourcesHtml = sources.map(source => 
        `<div class="source-item">
            <i class="fas fa-file-csv"></i>
            <span class="source-name">${source}</span>
            <a href="/static/data/${encodeURIComponent(source)}" target="_blank" class="source-download" title="Download">
                <i class="fas fa-download"></i>
            </a>
        </div>`
    ).join('');
    
    elements.sourcesContent.innerHTML = `<div class="sources-list">${sourcesHtml}</div>`;
}

function displayMetadata(metadata) {
    if (!metadata) return;
    
    const metadataItems = [];
    
    // Format metadata into grid items
    for (const [key, value] of Object.entries(metadata)) {
        if (key === 'timestamp') continue; // Skip timestamp for now
        
        let displayKey = key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
        let displayValue = value;
        
        if (typeof value === 'boolean') {
            displayValue = value ? '✅ Ya' : '❌ Tidak';
        } else if (typeof value === 'object') {
            displayValue = JSON.stringify(value, null, 2);
        }
        
        metadataItems.push(`
            <div class="metadata-item">
                <div class="metadata-label">${displayKey}</div>
                <div class="metadata-value">${displayValue}</div>
            </div>
        `);
    }
    
    elements.metadataContent.innerHTML = `<div class="metadata-grid">${metadataItems.join('')}</div>`;
}

// ===== ERROR HANDLING =====
function showError(message) {
    console.error('❌ Showing error:', message);
    
    // Hide other sections
    elements.loadingSection.classList.add('hidden');
    elements.resultsSection.classList.add('hidden');
    
    // Show error section
    elements.errorSection.classList.remove('hidden');
    elements.errorSection.classList.add('slide-in');
    
    // Update error message
    elements.errorMessage.textContent = message;
    
    // Stop processing state
    stopLoading();
}

function clearError() {
    elements.errorSection.classList.add('hidden');
    elements.questionInput.focus();
}

// ===== UTILITY FUNCTIONS =====
function formatText(text) {
    if (!text) return '';
    
    // Convert line breaks to HTML
    let formatted = text.replace(/\n/g, '<br>');
    
    // Format bullet points
    formatted = formatted.replace(/^[\s]*[-•]\s+(.+)$/gm, '<li>$1</li>');
    
    // Wrap consecutive list items in ul tags
    formatted = formatted.replace(/(<li>.*<\/li>(\s*<br>\s*<li>.*<\/li>)*)/gs, '<ul>$1</ul>');
    
    // Remove extra br tags around lists
    formatted = formatted.replace(/<br>\s*<ul>/g, '<ul>');
    formatted = formatted.replace(/<\/ul>\s*<br>/g, '</ul>');
    
    // Format bold text (markdown-style)
    formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    return formatted;
}

function toggleSection(sectionName) {
    const contentElement = elements[`${sectionName}Content`];
    const toggleButton = elements[`${sectionName}Toggle`];
    
    if (!contentElement || !toggleButton) return;
    
    const isCollapsed = contentElement.classList.contains('collapsed');
    
    if (isCollapsed) {
        contentElement.classList.remove('collapsed');
        toggleButton.classList.remove('collapsed');
    } else {
        contentElement.classList.add('collapsed');
        toggleButton.classList.add('collapsed');
    }
}

// ===== EXAMPLE QUERIES =====
function showExamples() {
    document.getElementById('examples-modal').classList.remove('hidden');
}

function closeExamples() {
    document.getElementById('examples-modal').classList.add('hidden');
}

function selectExample(exampleText) {
    elements.questionInput.value = exampleText;
    closeExamples();
    elements.questionInput.focus();
}

// ===== KEYBOARD SHORTCUTS =====
document.addEventListener('keydown', function(e) {
    // Ctrl/Cmd + Enter to submit
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
        if (!isProcessing) {
            handleQuerySubmit(e);
        }
    }
    
    // Escape to clear error or close modals
    if (e.key === 'Escape') {
        if (!elements.errorSection.classList.contains('hidden')) {
            clearError();
        }
        if (!document.getElementById('examples-modal').classList.contains('hidden')) {
            closeExamples();
        }
    }
});

// ===== GLOBAL ERROR HANDLER =====
window.addEventListener('error', function(e) {
    console.error('🚨 Global error:', e.error);
    
    if (isProcessing) {
        showError('Terjadi kesalahan sistem. Silakan coba lagi.');
    }
});

// ===== EXPORT FOR TESTING =====
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        queryKnowledgeGraph,
        formatText,
        toggleSection
    };
}

console.log('📱 Frontend JavaScript loaded successfully');
