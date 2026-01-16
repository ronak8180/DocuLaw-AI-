document.addEventListener('DOMContentLoaded', () => {
    // --- UI Elements ---
    const fileInput = document.getElementById('file-input');
    const attachBtn = document.getElementById('attach-btn');
    const activeFileIndicator = document.getElementById('active-file-indicator');
    const newChatBtn = document.getElementById('new-chat-btn');
    const chatInput = document.getElementById('chat-input');
    const sendBtn = document.getElementById('send-btn');
    const chatHistory = document.getElementById('chat-history');

    // --- Upload Logic ---
    if (attachBtn && fileInput) {
        attachBtn.addEventListener('click', () => fileInput.click());
        fileInput.addEventListener('change', () => {
            if (fileInput.files.length > 0) handleUpload(fileInput.files[0]);
        });
    }

    function handleUpload(file) {
        const allowedExtensions = ['pdf', 'txt', 'docx', 'xlsx', 'xls'];
        const extension = file.name.split('.').pop().toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            alert('Unsupported file type. Please upload PDF, TXT, DOCX, or Excel files.');
            return;
        }

        const formData = new FormData();
        formData.append('file', file);

        if (activeFileIndicator) {
            activeFileIndicator.innerHTML = `
                <div class="spinner secondary" style="width: 14px; height: 14px; border-width: 2px;"></div>
                <span>Uploading ${file.name}...</span>
            `;
            activeFileIndicator.style.display = 'flex';
        }

        fetch('/upload', {
            method: 'POST',
            body: formData
        })
            .then(response => response.json())
            .then(data => {
                if (data.success || data.message) {
                    if (activeFileIndicator) {
                        let iconClass = 'fa-file-alt';
                        let iconColor = 'var(--accent)';

                        if (extension === 'pdf') { iconClass = 'fa-file-pdf'; iconColor = '#ef4444'; }
                        else if (extension === 'docx') { iconClass = 'fa-file-word'; iconColor = '#2b579a'; }
                        else if (extension === 'xlsx' || extension === 'xls') { iconClass = 'fa-file-excel'; iconColor = '#217346'; }

                        activeFileIndicator.innerHTML = `
                            <i class="fas ${iconClass}" style="color: ${iconColor};"></i>
                            <span>${file.name}</span>
                            <i class="fas fa-check-circle" style="color: var(--success); margin-left: 0.5rem;"></i>
                        `;
                        activeFileIndicator.style.display = 'flex';
                    }
                } else {
                    throw new Error(data.error || 'Unknown error');
                }
            })
            .catch(error => {
                console.error('Upload error:', error);
                alert('Upload failed: ' + error.message);
                if (activeFileIndicator) activeFileIndicator.style.display = 'none';
            });
    }

    // --- New Chat Functionality ---
    if (newChatBtn) {
        newChatBtn.addEventListener('click', (e) => {
            e.preventDefault();
            if (chatHistory) {
                chatHistory.innerHTML = `
                    <div class="message ai">
                        <p>Hello! I am DocuLaw AI. How can I assist you with your legal queries today?</p>
                    </div>
                `;
            }
            if (activeFileIndicator) {
                activeFileIndicator.style.display = 'none';
                activeFileIndicator.innerHTML = '';
            }
        });
    }

    // --- Chat Logic ---
    if (chatInput && sendBtn) {

        sendBtn.addEventListener('click', sendMessage);
        chatInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });

        // Auto-resize textarea
        chatInput.addEventListener('input', function () {
            this.style.height = 'auto';
            this.style.height = (this.scrollHeight) + 'px';
            if (this.value === '') this.style.height = 'auto';
        });
    }

    function sendMessage() {
        const question = chatInput.value.trim();
        if (!question) return;

        // Add User Message
        appendMessage(question, 'user');
        chatInput.value = '';
        chatInput.style.height = 'auto';

        // Show Loading
        const loadingId = appendMessage('<div class="spinner secondary"></div> Generating answer...', 'ai');

        fetch('/query', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: question })
        })
            .then(response => response.json())
            .then(data => {
                removeMessage(loadingId);
                if (data.error) {
                    appendMessage(`Error: ${data.error}`, 'ai', null, true);
                } else {
                    const answer = formatAnswer(data.answer);
                    appendMessage(answer, 'ai', data.sources);
                }
            })
            .catch(error => {
                removeMessage(loadingId);
                appendMessage(`Network Error: ${error.message}`, 'ai', null, true);
            });
    }

    function appendMessage(content, type, sources = null, isError = false) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${type}`;
        if (isError) msgDiv.style.borderColor = 'var(--danger)';

        let htmlContent = content;

        // Simple markdown parsing for the AI answer if not raw HTML (like spinner)
        if (type === 'ai' && !content.includes('<div')) {
            // Bold
            htmlContent = htmlContent.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
            // Headers
            htmlContent = htmlContent.replace(/### (.*?)\n/g, '<h3>$1</h3>');
            // Lists
            htmlContent = htmlContent.replace(/- (.*?)\n/g, '<ul><li>$1</li></ul>');
            // Fix nested uls (simple regex approach, not perfect but works for this format)
            htmlContent = htmlContent.replace(/<\/ul><ul>/g, '');
            // Newlines
            htmlContent = htmlContent.replace(/\n/g, '<br>');
        }

        msgDiv.innerHTML = htmlContent;

        if (sources && sources.length > 0) {
            const sourcesDiv = document.createElement('div');
            sourcesDiv.style.marginTop = '1rem';
            sourcesDiv.style.borderTop = '1px solid var(--glass-border)';
            sourcesDiv.style.paddingTop = '0.5rem';

            const uniqueSources = [...new Set(sources.map(s => `${s.source} (Page ${s.page})`))];

            uniqueSources.forEach(src => {
                const tag = document.createElement('span');
                tag.className = 'citation-tag';
                tag.textContent = src;
                sourcesDiv.appendChild(tag);
                sourcesDiv.appendChild(document.createTextNode(' '));
            });
            msgDiv.appendChild(sourcesDiv);
        }

        const id = 'msg-' + Date.now();
        msgDiv.id = id;
        chatHistory.appendChild(msgDiv);
        chatHistory.scrollTop = chatHistory.scrollHeight;
        return id;
    }

    function removeMessage(id) {
        const el = document.getElementById(id);
        if (el) el.remove();
    }

    function formatAnswer(text) {
        return text; // The simple markdown parser in appendMessage handles it
    }
});
