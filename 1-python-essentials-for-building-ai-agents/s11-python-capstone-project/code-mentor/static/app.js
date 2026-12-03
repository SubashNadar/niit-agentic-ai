document.addEventListener('DOMContentLoaded', () => {
  // --- DOM Elements ---
  const modeTextBtn = document.getElementById('mode-text');
  const modeFileBtn = document.getElementById('mode-file');
  const textInputContainer = document.getElementById('text-input-container');
  const fileInputContainer = document.getElementById('file-input-container');
  
  const codeTextarea = document.getElementById('code-textarea');
  const editorLineNumbers = document.getElementById('editor-line-numbers');
  const fileUploader = document.getElementById('file-uploader');
  const uploadedFileCard = document.getElementById('uploaded-file-card');
  const uploadedFileName = document.getElementById('uploaded-file-name');
  const uploadedFileSize = document.getElementById('uploaded-file-size');
  const btnClearFile = document.getElementById('btn-clear-file');
  
  const actionCards = document.querySelectorAll('.action-card');
  const expBtns = document.querySelectorAll('.exp-btn');
  const languageSelect = document.getElementById('language-select');
  const contextInput = document.getElementById('context-input');
  const userIdInput = document.getElementById('user-id-input');
  const btnFetchProfile = document.getElementById('btn-fetch-profile');
  const profileViewBox = document.getElementById('profile-view-box');
  
  const profileRating = document.getElementById('profile-rating');
  const profileStyle = document.getElementById('profile-style');
  const profileLanguages = document.getElementById('profile-languages');
  
  const btnSubmitAnalysis = document.getElementById('btn-submit-analysis');
  const analysisLoader = document.getElementById('analysis-loader');
  const resultsDashboard = document.getElementById('results-dashboard');
  
  // Response fields
  const metricLanguage = document.getElementById('metric-language');
  const metricProvider = document.getElementById('metric-provider');
  const metricErrors = document.getElementById('metric-errors');
  const metricWarnings = document.getElementById('metric-warnings');
  
  const personalizedNoteBanner = document.getElementById('personalized-note-banner');
  const personalizedNoteText = document.getElementById('personalized-note-text');
  
  const responseActionTitle = document.getElementById('response-action-title');
  const responseSummary = document.getElementById('response-summary');
  const responseExplanation = document.getElementById('response-explanation');
  const responseIssuesList = document.getElementById('response-issues-list');
  
  const codeComparisonContainer = document.getElementById('code-comparison-container');
  const codeBlockOriginal = document.getElementById('code-block-original');
  const codeBlockImproved = document.getElementById('code-block-improved');
  const btnCopyImproved = document.getElementById('btn-copy-improved');
  
  const snippetsContainer = document.getElementById('snippets-container');
  const responseSnippetsGrid = document.getElementById('response-snippets-grid');
  
  const responseBestPractices = document.getElementById('response-best-practices');
  const responseAlternatives = document.getElementById('response-alternatives');
  
  // Feedback components
  const feedbackForm = document.getElementById('feedback-form');
  const feedbackRatingStars = document.getElementById('feedback-rating-stars');
  const feedbackComment = document.getElementById('feedback-comment');
  const feedbackStyle = document.getElementById('feedback-style');
  const toastMessage = document.getElementById('toast-message');
  
  // --- Application State ---
  let selectedMode = 'text'; // 'text' | 'file'
  let selectedAction = 'full_review';
  let selectedExperience = 'intermediate';
  let uploadedFile = null;
  let activeRating = 0;
  let originalCodeSubmitted = '';
  
  // --- UI Micro-interactions & Event Handlers ---
  
  // Code Editor Line Numbers Generator
  codeTextarea.addEventListener('input', updateLineNumbers);
  codeTextarea.addEventListener('scroll', () => {
    editorLineNumbers.scrollTop = codeTextarea.scrollTop;
  });
  
  function updateLineNumbers() {
    const lines = codeTextarea.value.split('\n');
    const lineCount = Math.max(lines.length, 1);
    let html = '';
    for (let i = 1; i <= lineCount; i++) {
      html += `<div>${i}</div>`;
    }
    editorLineNumbers.innerHTML = html;
  }
  updateLineNumbers();

  // Mode Switcher Toggle
  modeTextBtn.addEventListener('click', () => {
    selectedMode = 'text';
    modeTextBtn.classList.add('active');
    modeFileBtn.classList.remove('active');
    textInputContainer.classList.remove('hide');
    fileInputContainer.classList.add('hide');
  });
  
  modeFileBtn.addEventListener('click', () => {
    selectedMode = 'file';
    modeFileBtn.classList.add('active');
    modeTextBtn.classList.remove('active');
    fileInputContainer.classList.remove('hide');
    textInputContainer.classList.add('hide');
  });

  // Action Cards Selection
  actionCards.forEach(card => {
    card.addEventListener('click', () => {
      actionCards.forEach(c => c.classList.remove('selected'));
      card.classList.add('selected');
      selectedAction = card.dataset.action;
    });
  });

  // Experience level Tabs
  expBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      expBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      selectedExperience = btn.dataset.exp;
    });
  });

  // Drag and Drop File Upload Event Listeners
  fileInputContainer.addEventListener('click', (e) => {
    // Avoid triggering file selector if clicking the delete button in the file card
    if (!e.target.closest('#btn-clear-file')) {
      fileUploader.click();
    }
  });

  fileUploader.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
      handleFileSelection(e.target.files[0]);
    }
  });

  fileInputContainer.addEventListener('dragover', (e) => {
    e.preventDefault();
    fileInputContainer.classList.add('dragover');
  });

  fileInputContainer.addEventListener('dragleave', () => {
    fileInputContainer.classList.remove('dragover');
  });

  fileInputContainer.addEventListener('drop', (e) => {
    e.preventDefault();
    fileInputContainer.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) {
      handleFileSelection(e.dataTransfer.files[0]);
    }
  });

  function handleFileSelection(file) {
    if (file.size > 5 * 1024 * 1024) {
      alert("File size exceeds 5MB limit.");
      return;
    }
    uploadedFile = file;
    uploadedFileName.textContent = file.name;
    
    // Format size
    const kb = (file.size / 1024).toFixed(1);
    uploadedFileSize.textContent = `${kb} KB`;
    
    uploadedFileCard.classList.remove('hide');
    
    // Auto language detect logic from filename
    if (languageSelect.value === 'auto') {
      const ext = file.name.split('.').pop().toLowerCase();
      const languageMap = {
        'py': 'python',
        'js': 'javascript',
        'jsx': 'javascript',
        'ts': 'typescript',
        'tsx': 'typescript',
        'java': 'java',
        'go': 'go',
        'cpp': 'cpp',
        'h': 'cpp',
        'cc': 'cpp'
      };
      if (languageMap[ext]) {
        console.log(`Auto detected file language: ${languageMap[ext]}`);
      }
    }
  }

  btnClearFile.addEventListener('click', (e) => {
    e.stopPropagation();
    uploadedFile = null;
    fileUploader.value = '';
    uploadedFileCard.classList.add('hide');
  });

  // --- Profile personalization fetching ---
  btnFetchProfile.addEventListener('click', async () => {
    const userId = userIdInput.value.trim();
    if (!userId) {
      alert("Please enter a Developer ID to load profile information.");
      return;
    }
    
    try {
      btnFetchProfile.textContent = 'Loading...';
      btnFetchProfile.disabled = true;
      
      const response = await fetch(`/api/v1/profile/${userId}`);
      if (!response.ok) {
        throw new Error("Profile not found. Submit feedback to create one!");
      }
      
      const profile = await response.json();
      
      // Update UI elements
      profileRating.textContent = profile.average_rating ? `${profile.average_rating.toFixed(1)} / 5 (${profile.feedback_count} reviews)` : '5.0 / 5 (0 reviews)';
      profileStyle.textContent = profile.preferred_style.toUpperCase();
      profileLanguages.textContent = profile.languages_used.length > 0 ? profile.languages_used.join(', ') : 'None yet';
      
      profileViewBox.classList.add('show-flex');
      
      // Pre-select options based on profile
      if (profile.experience_level) {
        expBtns.forEach(b => {
          b.classList.remove('active');
          if (b.dataset.exp === profile.experience_level) {
            b.classList.add('active');
            selectedExperience = profile.experience_level;
          }
        });
      }
      
      if (profile.preferred_style) {
        feedbackStyle.value = profile.preferred_style;
      }
      
    } catch (err) {
      alert(err.message);
      profileViewBox.classList.remove('show-flex');
    } finally {
      btnFetchProfile.textContent = 'Load';
      btnFetchProfile.disabled = false;
    }
  });

  // --- Star Feedback Click Logic ---
  const stars = feedbackRatingStars.querySelectorAll('.star');
  stars.forEach(star => {
    star.addEventListener('click', () => {
      const rating = parseInt(star.dataset.rating);
      activeRating = rating;
      stars.forEach(s => {
        if (parseInt(s.dataset.rating) <= rating) {
          s.classList.add('active');
        } else {
          s.classList.remove('active');
        }
      });
    });
  });

  // --- API Submission Operations ---
  btnSubmitAnalysis.addEventListener('click', async () => {
    const language = languageSelect.value;
    const context = contextInput.value.trim() || null;
    const userId = userIdInput.value.trim() || null;

    let payload = null;
    let url = '';
    let requestOptions = {};

    hideResultsDashboard();

    if (selectedMode === 'text') {
      const code = codeTextarea.value.trim();
      if (!code) {
        alert("Please paste some code in the sandbox editor to analyze!");
        return;
      }
      originalCodeSubmitted = code;
      url = '/api/v1/analyze';
      payload = {
        code: code,
        language: language === 'auto' ? 'python' : language, // default to python if auto selected
        action: selectedAction,
        experience_level: selectedExperience,
        user_id: userId,
        context: context
      };
      requestOptions = {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      };
    } else {
      // File upload mode
      if (!uploadedFile) {
        alert("Please upload or drag a code file inside the workspace dropzone!");
        return;
      }
      
      // Read the file content as text to populate original code block
      originalCodeSubmitted = await new Promise((resolve) => {
        const reader = new FileReader();
        reader.onload = (e) => resolve(e.target.result);
        reader.readAsText(uploadedFile);
      });

      url = '/api/v1/analyze/file';
      const formData = new FormData();
      formData.append('file', uploadedFile);
      formData.append('action', selectedAction);
      formData.append('experience_level', selectedExperience);
      
      if (language !== 'auto') {
        formData.append('language', language);
      }
      if (userId) {
        formData.append('user_id', userId);
      }
      if (context) {
        formData.append('context', context);
      }

      requestOptions = {
        method: 'POST',
        body: formData
      };
    }

    try {
      // Show Loader
      analysisLoader.classList.add('show-flex');
      btnSubmitAnalysis.disabled = true;
      btnSubmitAnalysis.innerHTML = `
        <svg viewBox="0 0 24 24" class="spinner" style="width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2.5; display: inline-block; animation: spin 1s linear infinite;">
          <circle cx="12" cy="12" r="10"/>
        </svg>
        Analyzing...`;

      const response = await fetch(url, requestOptions);
      if (!response.ok) {
        const errData = await response.json().catch(() => ({}));
        throw new Error(errData.detail || `Analysis request failed with status: ${response.status}`);
      }

      const data = await response.json();
      renderDashboardResults(data);

    } catch (err) {
      showAnalysisError(err.message);
    } finally {
      analysisLoader.classList.remove('show-flex');
      btnSubmitAnalysis.disabled = false;
      btnSubmitAnalysis.innerHTML = `
        <svg viewBox="0 0 24 24" style="width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 2.5;">
          <path d="m22 2-7 20-4-9-9-4z" stroke-linecap="round" stroke-linejoin="round"/>
          <path d="M22 2 11 13" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        Analyze Code`;
    }
  });

  // --- Result Rendering Engine ---
  function renderDashboardResults(data) {
    // 1. Setup Quick Metrics
    metricLanguage.textContent = data.language.toUpperCase();
    metricProvider.textContent = data.provider.toUpperCase();
    
    // Count severities
    let errorsCount = 0;
    let warningsCount = 0;
    
    if (data.issues) {
      data.issues.forEach(issue => {
        if (issue.severity === 'error') errorsCount++;
        if (issue.severity === 'warning') warningsCount++;
      });
    }
    
    metricErrors.textContent = errorsCount;
    metricWarnings.textContent = warningsCount;

    // Apply color accents for counts
    metricErrors.className = 'metric-value ' + (errorsCount > 0 ? 'amber' : 'indigo');
    metricWarnings.className = 'metric-value ' + (warningsCount > 0 ? 'amber' : 'indigo');

    // 2. Personalized Note
    if (data.personalized_note) {
      personalizedNoteText.textContent = data.personalized_note;
      personalizedNoteBanner.classList.remove('hide');
    } else {
      personalizedNoteBanner.classList.add('hide');
    }

    // 3. Summaries & Explanation
    responseActionTitle.textContent = `${formatActionName(data.action)} Report`;
    responseSummary.textContent = data.summary;
    responseExplanation.innerHTML = formatMarkdownParagraphs(data.explanation);

    // 4. Code Issues List
    responseIssuesList.innerHTML = '';
    if (!data.issues || data.issues.length === 0) {
      responseIssuesList.innerHTML = `
        <div style="text-align: center; padding: 2rem; color: var(--text-muted); font-size: 0.9rem;">
          <svg viewBox="0 0 24 24" style="width: 40px; height: 40px; stroke: #10b981; fill: none; stroke-width: 1.5; margin-bottom: 0.5rem;"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" stroke-linecap="round" stroke-linejoin="round"/><path d="M22 4 12 14.01l-3-3" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <p>No critical issues detected in this scope. Good quality code!</p>
        </div>`;
    } else {
      data.issues.forEach(issue => {
        const card = document.createElement('div');
        card.className = `issue-card ${issue.severity}`;
        
        let lineHintHtml = issue.line_hint ? `<span class="issue-line">Location: ${issue.line_hint}</span>` : '';
        let suggestionHtml = issue.suggestion ? `
          <div class="issue-suggestion-box">
            <div class="issue-suggestion-title">AI Recommendation</div>
            <div class="issue-suggestion-content">${issue.suggestion}</div>
          </div>` : '';

        card.innerHTML = `
          <div class="issue-card-header">
            <span class="issue-badge">${issue.severity}</span>
            ${lineHintHtml}
          </div>
          <div class="issue-message">${issue.message}</div>
          ${suggestionHtml}
        `;
        responseIssuesList.appendChild(card);
      });
    }

    // 5. Code Comparison
    codeBlockOriginal.textContent = originalCodeSubmitted;
    if (data.improved_code) {
      codeBlockImproved.textContent = data.improved_code;
      codeComparisonContainer.classList.remove('hide');
    } else {
      codeComparisonContainer.classList.add('hide');
    }

    // 6. Alternative Snippets
    responseSnippetsGrid.innerHTML = '';
    if (!data.snippets || data.snippets.length === 0) {
      snippetsContainer.classList.add('hide');
    } else {
      snippetsContainer.classList.remove('hide');
      data.snippets.forEach(snip => {
        const snipCard = document.createElement('div');
        snipCard.className = 'snippet-card';
        snipCard.innerHTML = `
          <div class="snippet-header">${snip.title}</div>
          <div class="snippet-code-box">${escapeHtml(snip.code)}</div>
          <div class="snippet-rationale">${snip.rationale}</div>
        `;
        responseSnippetsGrid.appendChild(snipCard);
      });
    }

    // 7. Best practices & Alternatives Lists
    responseBestPractices.innerHTML = '';
    if (!data.best_practices || data.best_practices.length === 0) {
      responseBestPractices.innerHTML = `<div class="extras-item"><p style="color: var(--text-muted);">None documented.</p></div>`;
    } else {
      data.best_practices.forEach(p => {
        const item = document.createElement('div');
        item.className = 'extras-item';
        item.innerHTML = `
          <svg viewBox="0 0 24 24" fill="none" stroke-width="2.5"><polyline points="20 6 9 17 4 12" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <p>${p}</p>
        `;
        responseBestPractices.appendChild(item);
      });
    }

    responseAlternatives.innerHTML = '';
    if (!data.alternatives || data.alternatives.length === 0) {
      responseAlternatives.innerHTML = `<div class="extras-item"><p style="color: var(--text-muted);">None documented.</p></div>`;
    } else {
      data.alternatives.forEach(alt => {
        const item = document.createElement('div');
        item.className = 'extras-item';
        item.innerHTML = `
          <svg viewBox="0 0 24 24" fill="none" stroke-width="2.5"><line x1="5" y1="12" x2="19" y2="12" stroke-linecap="round"/><polyline points="12 5 19 12 12 19" stroke-linecap="round"/></svg>
          <p>${alt}</p>
        `;
        responseAlternatives.appendChild(item);
      });
    }

    hideAnalysisError();
    showResultsDashboard();
  }

  function showResultsDashboard() {
    resultsDashboard.classList.remove('hide');
    resultsDashboard.classList.add('show-flex');
    resultsDashboard.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function hideResultsDashboard() {
    resultsDashboard.classList.remove('show-flex');
    resultsDashboard.classList.add('hide');
    hideAnalysisError();
  }

  function showAnalysisError(message) {
    const errorBanner = document.getElementById('analysis-error-banner');
    const errorText = document.getElementById('analysis-error-text');
    if (!errorBanner || !errorText) {
      alert(`Error during analysis: ${message}`);
      return;
    }
    errorText.textContent = message;
    errorBanner.classList.remove('hide');
    showResultsDashboard();
  }

  function hideAnalysisError() {
    const errorBanner = document.getElementById('analysis-error-banner');
    if (errorBanner) {
      errorBanner.classList.add('hide');
    }
  }

  // --- Copy Improved Code to Clipboard ---
  btnCopyImproved.addEventListener('click', () => {
    const textToCopy = codeBlockImproved.textContent;
    navigator.clipboard.writeText(textToCopy).then(() => {
      const copyLabel = btnCopyImproved.innerHTML;
      btnCopyImproved.innerHTML = `
        <svg viewBox="0 0 24 24" style="width: 14px; height: 14px; fill: none; stroke: #10b981; stroke-width: 2.5; display: inline-block;"><polyline points="20 6 9 17 4 12"/></svg>
        Copied!`;
      setTimeout(() => {
        btnCopyImproved.innerHTML = copyLabel;
      }, 2000);
    });
  });

  // --- Submit User Rating Feedback ---
  feedbackForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const userId = userIdInput.value.trim();
    if (!userId) {
      alert("Please specify a Developer ID in the Personalization box to store ratings!");
      return;
    }
    
    if (activeRating === 0) {
      alert("Please select a rating (1 to 5 stars) before submitting!");
      return;
    }

    const payload = {
      user_id: userId,
      rating: activeRating,
      helpful: activeRating >= 3,
      comment: feedbackComment.value.trim() || null,
      preferred_style: feedbackStyle.value
    };

    try {
      const response = await fetch('/api/v1/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!response.ok) {
        throw new Error("Unable to submit feedback.");
      }

      // Success animation Toast
      toastMessage.classList.add('show');
      setTimeout(() => {
        toastMessage.classList.remove('show');
      }, 3500);

      // Refresh developer profile card locally
      btnFetchProfile.click();

    } catch (err) {
      alert(`Feedback submission failed: ${err.message}`);
    }
  });

  // --- Utility functions ---
  function formatActionName(action) {
    const mapping = {
      'full_review': 'Full Code Review',
      'improve': 'Refactoring & Performance',
      'debug': 'Bug Investigation',
      'explain': 'Concept Explanations',
      'best_practices': 'Best Practices'
    };
    return mapping[action] || 'Code Mentor';
  }

  function formatMarkdownParagraphs(text) {
    if (!text) return '';
    // Basic formatting for code blocks or paragraphs
    return text.split('\n\n').map(p => {
      // Escape code markers
      let clean = p.replace(/`([^`]+)`/g, '<code>$1</code>');
      return `<p>${clean}</p>`;
    }).join('');
  }

  function escapeHtml(string) {
    return String(string).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  // --- Health check on load ---
  async function checkSystemHealth() {
    const statusLabel = document.getElementById('system-status-label');
    const statusDot = document.querySelector('.status-dot');
    try {
      const response = await fetch('/health');
      if (!response.ok) throw new Error('offline');
      const data = await response.json();
      const provider = data.gemini_configured ? 'Gemini ready' : 'Mock / Ollama mode';
      statusLabel.textContent = `Online · ${provider}`;
      if (statusDot) {
        statusDot.style.backgroundColor = '#10b981';
      }
    } catch {
      statusLabel.textContent = 'Offline';
      if (statusDot) {
        statusDot.style.backgroundColor = '#e11d48';
      }
    }
  }

  checkSystemHealth();
});
