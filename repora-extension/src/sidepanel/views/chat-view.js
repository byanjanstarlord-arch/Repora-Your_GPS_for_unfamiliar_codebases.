import { evidenceLinks, escapeHtml } from '../../utils/rendering.js';

/**
 * Repora AI Chat View
 * Evidence-grounded conversational interface with markdown rendering and citation chips.
 */

export function renderChatView(container, chatHistory, onSendMessage, onClearChat) {
  container.innerHTML = `
    <div class="view-content" style="padding-bottom: 8px;">
      <div style="display: flex; align-items: center; justify-content: space-between;">
        <div>
          <h3 style="font-size: 14px; font-weight: 700;">Ask Repora AI</h3>
          <p style="font-size: 11px; color: var(--text-secondary);">Evidence-backed codebase answers</p>
        </div>
        <button class="btn btn-secondary btn-sm" id="btn-clear-chat" title="Clear Chat History">Clear</button>
      </div>

      <div class="chat-container">
        <!-- Message History -->
        <div class="chat-history" id="chat-messages-box">
          ${chatHistory.length === 0 ? `
            <div style="text-align: center; padding: 20px 10px; color: var(--text-secondary);">
              <div style="font-size: 24px; margin-bottom: 6px;">🧭</div>
              <div style="font-weight: 600; color: var(--text-primary); font-size: 13px;">Ask Repora about this repository</div>
              <div style="font-size: 11px; margin-top: 4px; line-height: 1.4;">Try one of the questions below:</div>
              <div style="display: flex; flex-direction: column; gap: 6px; margin-top: 12px;">
                <button class="chip prompt-suggestion">How does this project work?</button>
                <button class="chip prompt-suggestion">Where is the main entry point?</button>
                <button class="chip prompt-suggestion">What should I read first?</button>
                <button class="chip prompt-suggestion">Which files handle core business logic?</button>
              </div>
            </div>
          ` : ''}

          ${chatHistory.map(msg => renderMessageHtml(msg)).join('')}
        </div>

        <!-- Privacy disclaimer -->
        <div style="font-size: 10px; color: var(--text-muted); text-align: center; margin: 4px 0;">
          Repora excludes secret files and redacts credentials before AI queries.
        </div>

        <!-- Chat Input Bar -->
        <form id="chat-form" class="chat-input-wrapper">
          <input type="text" id="chat-input-text" class="chat-input" placeholder="Ask about architecture, entry points, files..." />
          <button type="submit" class="btn btn-primary btn-sm" id="btn-chat-send">Send</button>
        </form>
      </div>
    </div>
  `;

  const form = container.querySelector('#chat-form');
  const input = container.querySelector('#chat-input-text');
  const messagesBox = container.querySelector('#chat-messages-box');
  const clearBtn = container.querySelector('#btn-clear-chat');

  // Scroll to bottom
  messagesBox.scrollTop = messagesBox.scrollHeight;

  clearBtn.addEventListener('click', () => {
    onClearChat();
  });

  container.querySelectorAll('.prompt-suggestion').forEach(btn => {
    btn.addEventListener('click', () => {
      input.value = btn.textContent.trim();
      form.dispatchEvent(new Event('submit'));
    });
  });

  let pending = false;
  const send = container.querySelector('#btn-chat-send');
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text || pending) return;
    pending = true;
    send.disabled = true;
    const prior = chatHistory.slice(-6).map(({ role, content }) => ({ role, content }));

    input.value = '';
    // Append user message immediately
    const userMsg = { role: 'user', content: text };
    chatHistory.push(userMsg);
    appendMessage(userMsg);

    // Append loading bubble
    const loadingEl = document.createElement('div');
    loadingEl.className = 'chat-msg assistant';
    loadingEl.innerHTML = `
      <div class="chat-bubble" style="display: flex; align-items: center; gap: 8px;">
        <div class="spinner" style="width: 14px; height: 14px;"></div>
        <span>Retrieving evidence & generating answer...</span>
      </div>
    `;
    messagesBox.appendChild(loadingEl);
    messagesBox.scrollTop = messagesBox.scrollHeight;

    try {
      const response = await onSendMessage(text, prior);
      loadingEl.remove();

      const aiMsg = {
        role: 'assistant',
        content: response.answer,
        evidence: response.evidence || [],
        is_verified: response.is_verified,
        provider: response.provider
      };
      chatHistory.push(aiMsg);
      appendMessage(aiMsg);
    } catch (err) {
      loadingEl.remove();
      const errEl = document.createElement('div');
      errEl.className = 'chat-msg assistant';
      errEl.innerHTML = `
        <div class="chat-bubble" style="background-color: var(--danger-subtle); color: var(--danger); border-color: #fca5a5;">
          ${escapeHtml(err.message)}
        </div>
      `;
      messagesBox.appendChild(errEl);
      messagesBox.scrollTop = messagesBox.scrollHeight;
    } finally {
      pending = false;
      send.disabled = false;
    }
  });

  function appendMessage(msg) {
    const el = document.createElement('div');
    el.innerHTML = renderMessageHtml(msg);
    messagesBox.appendChild(el.firstElementChild);
    messagesBox.scrollTop = messagesBox.scrollHeight;
    attachCopyHandlers(messagesBox);
  }

  attachCopyHandlers(container);
}

function renderMessageHtml(msg) {
  const isUser = msg.role === 'user';
  const renderedContent = formatMarkdown(msg.content);

  let evidenceHtml = '';
  if (msg.evidence && msg.evidence.length > 0) {
    evidenceHtml = `
      <div style="margin-top: 8px; border-top: 1px dashed var(--border); padding-top: 6px;">
        <div style="font-size: 10px; font-weight: 700; color: var(--text-secondary); text-transform: uppercase;">
          Repository Evidence:
        </div>
        <div class="evidence-list">
          ${evidenceLinks(msg.evidence)}
        </div>
      </div>
    `;
  }

  return `
    <div class="chat-msg ${isUser ? 'user' : 'assistant'}">
      <div class="chat-bubble">
        ${renderedContent}
        ${evidenceHtml}
        ${!isUser ? '<p class="chat-evidence-status">' +
          (msg.is_verified ? 'Citation targets checked' : 'Limited evidence') +
          (msg.provider === 'deterministic_fallback' ? ' · Indexed findings' : '') + '</p>' : ''}
      </div>
      ${!isUser ? `
        <div style="display: flex; justify-content: flex-end; margin-top: 2px;">
          <button class="btn-icon btn-copy-msg" style="font-size: 11px; padding: 2px 4px;" title="Copy answer">📋 Copy</button>
        </div>
      ` : ''}
    </div>
  `;
}

function attachCopyHandlers(parentEl) {
  parentEl.querySelectorAll('.btn-copy-msg').forEach(btn => {
    btn.onclick = () => {
      const bubble = btn.closest('.chat-msg').querySelector('.chat-bubble');
      if (bubble) {
        navigator.clipboard.writeText(bubble.innerText);
        btn.textContent = '✓ Copied';
        setTimeout(() => { btn.textContent = '📋 Copy'; }, 2000);
      }
    };
  });
}

function formatMarkdown(text) {
  if (!text) return '';
  let escaped = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  // Code blocks: ```code```
  escaped = escaped.replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>');
  // Inline code: `code`
  escaped = escaped.replace(/`([^`]+)`/g, '<code>$1</code>');
  // Bold: **text**
  escaped = escaped.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  // Headings: ###
  escaped = escaped.replace(/^### (.*$)/gim, '<h4 style="font-size:13px; font-weight:700; margin: 4px 0;">$1</h4>');
  escaped = escaped.replace(/^#### (.*$)/gim, '<h5 style="font-size:12px; font-weight:700; margin: 3px 0;">$1</h5>');
  // Bullet points: - item
  escaped = escaped.replace(/^\s*-\s+(.*$)/gim, '<div style="margin-left: 8px;">• $1</div>');
  // Paragraph line breaks
  escaped = escaped.replace(/\n\n/g, '<div style="height: 6px;"></div>');

  return escaped;
}
