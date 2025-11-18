// === DOM References ===
const submitButton = document.getElementById('submit-btn');
const questionInput = document.getElementById('question');
const topKInput = document.getElementById('top_k');
const loadingElement = document.getElementById('loading');
const errorContainer = document.getElementById('error-container');
const errorText = document.getElementById('error-text');
const resultElement = document.getElementById('result');
const answerElement = document.getElementById('answer');
const sourcesElement = document.getElementById('sources');
const contextsElement = document.getElementById('contexts');

// === Global Variables ===
let requestTimeout;

// === Utility Functions ===

/**
 * Reset UI state - Hide results and error messages
 */
function resetUI() {
    resultElement.style.display = 'none';
    errorContainer.style.display = 'none';
}

/**
 * Show loading state
 */
function showLoading() {
    loadingElement.style.display = 'flex';
    submitButton.disabled = true;
}

/**
 * Hide loading state
 */
function hideLoading() {
    loadingElement.style.display = 'none';
    submitButton.disabled = false;
    clearTimeout(requestTimeout);
}

/**
 * Show error message
 * @param {string} message - Error message to display
 */
function showError(message) {
    errorText.textContent = message;
    errorContainer.style.display = 'block';
}

/**
 * Create unique sources list from source documents
 * @param {Array} sourceDocuments - Array of source document strings
 * @returns {Array} Array of unique sources
 */
function getUniqueSources(sourceDocuments) {
    if (!sourceDocuments || !Array.isArray(sourceDocuments)) {
        return [];
    }
    
    // Create a Set to store unique sources
    const uniqueSources = new Set();
    
    sourceDocuments.forEach(source => {
        if (source && typeof source === 'string') {
            uniqueSources.add(source.trim());
        }
    });
    
    return Array.from(uniqueSources);
}

/**
 * Extract unique sources from contexts metadata
 * @param {Array} contexts - Array of context objects with metadata
 * @returns {Array} Array of unique sources from metadata
 */
function extractSourcesFromContexts(contexts) {
    if (!contexts || !Array.isArray(contexts)) {
        return [];
    }
    
    const sources = new Set();
    
    contexts.forEach(ctx => {
        // Check for source in metadata
        if (ctx.metadata && ctx.metadata.sumber) {
            sources.add(ctx.metadata.sumber);
        }
        // Fallback to direct source field
        else if (ctx.source) {
            sources.add(ctx.source);
        }
    });
    
    return Array.from(sources);
}

/**
 * Render sources section
 * @param {Array} sourceDocuments - Array of source documents
 * @param {Array} contexts - Array of context objects for metadata extraction
 */
function renderSources(sourceDocuments, contexts) {
    sourcesElement.innerHTML = '';
    
    // Get unique sources from both sources and metadata
    const mainSources = getUniqueSources(sourceDocuments);
    const metadataSources = extractSourcesFromContexts(contexts);
    
    // Combine and deduplicate all sources
    const allSources = new Set([...mainSources, ...metadataSources]);
    const uniqueSources = Array.from(allSources).filter(source => source && source.trim());
      if (uniqueSources.length > 0) {
        // Create unordered list for sources
        const sourcesList = document.createElement('ul');
        sourcesList.className = 'sources-list';
        
        uniqueSources.forEach(source => {
            const listItem = document.createElement('li');
            listItem.className = 'source-item';
            listItem.textContent = source;
            sourcesList.appendChild(listItem);
        });
        
        sourcesElement.appendChild(sourcesList);
    } else {
        const noSources = document.createElement('div');
        noSources.className = 'source-item';
        noSources.textContent = 'Tidak ada sumber data.';
        noSources.style.fontStyle = 'italic';
        noSources.style.color = 'var(--gray-600)';
        sourcesElement.appendChild(noSources);
    }
}

/**
 * Render contexts section
 * @param {Array} contexts - Array of context objects
 */
function renderContexts(contexts) {
    contextsElement.innerHTML = '';
    
    if (contexts && contexts.length > 0) {
        contexts.forEach((ctx, index) => {
            const contextCard = document.createElement('div');
            contextCard.className = 'context-card';
            
            // Get text content (try multiple possible fields)
            const textContent = ctx.text || ctx.content || 'No text available';
            
            // Get source information
            const source = ctx.metadata?.sumber || ctx.source || 'Unknown source';
            
            // Create context HTML
            contextCard.innerHTML = `
                <div class="context-text">${textContent}</div>
                <div class="context-metadata">
                    <span class="context-source">📄 ${source}</span>
                    <span class="similarity-score">Score: ${(ctx.score || 0).toFixed(4)}</span>
                </div>
            `;
            
            contextsElement.appendChild(contextCard);
        });
    } else {
        const noContexts = document.createElement('div');
        noContexts.className = 'context-card';
        noContexts.innerHTML = `
            <div class="context-text" style="font-style: italic; color: var(--gray-600);">
                No contexts available.
            </div>
        `;
        contextsElement.appendChild(noContexts);
    }
}

/**
 * Display query results
 * @param {Object} data - Response data from the API
 */
function displayResults(data) {
    // Display answer
    answerElement.textContent = data.answer;
    
    // Render sources
    renderSources(data.source_documents, data.contexts);
    
    // Render contexts
    renderContexts(data.contexts);
    
    // Show results container
    resultElement.style.display = 'block';
}

// === Main Functions ===

/**
 * Main question handler - processes user questions
 */
async function askQuestion() {
    const question = questionInput.value.trim();
    const topK = parseInt(topKInput.value);
    
    // Validation
    if (!question) {
        alert('Please enter a question');
        return;
    }
    
    if (question.length > 1000) {
        showError('Question is too long. Please limit to 1000 characters.');
        return;
    }
    
    if (isNaN(topK) || topK < 1 || topK > 10) {
        showError('Please enter a valid number of contexts (1-10).');
        return;
    }
    
    // Reset UI and show loading
    resetUI();
    showLoading();
    
    // Set timeout for slow response
    requestTimeout = setTimeout(() => {
        if (loadingElement.style.display !== 'none') {
            showError("The request is taking longer than expected. Please wait or try again later.");
        }
    }, 15000); // 15 seconds timeout
    
    try {
        // Make API request
        const response = await fetch('/query', {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ 
                question: question,
                top_k: topK,
                similarity_threshold: 0.3  // Higher threshold for better quality results
            })
        });
        
        // Hide loading
        hideLoading();
        
        // Check response status
        if (!response.ok) {
            let errorMessage = `Error: ${response.status}`;
            try {
                const errorData = await response.json();
                errorMessage = errorData.detail || errorMessage;
            } catch (e) {
                // If JSON parsing fails, use default message
            }
            throw new Error(errorMessage);
        }
        
        // Parse response
        const data = await response.json();
        
        // Display results
        displayResults(data);
        
        console.log('Query processed successfully:', data);
        
    } catch (error) {
        console.error('Error processing query:', error);
        hideLoading();
        showError(`An error occurred: ${error.message || 'Failed to process your question. Please try again.'}`);
    }
}

// === Event Listeners ===

// Allow Enter key to submit (Ctrl+Enter for new line)
questionInput.addEventListener('keydown', function(event) {
    if (event.key === 'Enter' && !event.ctrlKey && !event.shiftKey) {
        event.preventDefault();
        askQuestion();
    }
});

// Submit button click handler
submitButton.addEventListener('click', askQuestion);

// Auto-resize textarea
questionInput.addEventListener('input', function() {
    this.style.height = 'auto';
    this.style.height = Math.min(this.scrollHeight, 200) + 'px';
});

// Focus on question input when page loads
document.addEventListener('DOMContentLoaded', function() {
    questionInput.focus();
});

// === Export for testing (if needed) ===
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        askQuestion,
        resetUI,
        showLoading,
        hideLoading,
        showError,
        getUniqueSources,
        extractSourcesFromContexts,
        renderSources,
        renderContexts,
        displayResults
    };
}
