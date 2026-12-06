/* QueueAI chat widget – injects itself into any page that loads this file. */
(function () {
  const history = [];
  let opened = false;

  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  };

  // ---- build DOM
  const fab = el('button', 'qa-fab');
  fab.setAttribute('aria-label', 'Open QueueAI assistant');
  fab.innerHTML = '<i class="fas fa-comment-dots"></i>';

  const panel = el('section', 'qa-panel');
  panel.setAttribute('aria-live', 'polite');
  const head = el('header', 'qa-head');
  head.innerHTML = '<span><i class="fas fa-robot"></i> QueueAI Assistant</span>';
  const close = el('button', 'qa-close', '✕');
  close.setAttribute('aria-label', 'Close chat');
  head.appendChild(close);
  const body = el('div', 'qa-body');
  const form = el('form', 'qa-form');
  const input = el('input');
  input.placeholder = 'Ask about your token or wait time…';
  input.maxLength = 500;
  input.autocomplete = 'off';
  const sendBtn = el('button', null, '➤');
  sendBtn.type = 'submit';
  form.append(input, sendBtn);
  panel.append(head, body, form);
  document.body.append(fab, panel);

  // ---- rendering helpers
  const scroll = () => (body.scrollTop = body.scrollHeight);

  function addMsg(text, who) {
    const m = el('div', 'qa-msg ' + who, text);   // textContent => no XSS
    body.appendChild(m);
    scroll();
    return m;
  }

  function addExtras(data) {
    if (data.link) {
      const a = el('a', 'qa-link', data.link.label);
      a.href = data.link.url;
      body.appendChild(a);
    }
    if (data.buttons && data.buttons.length) {
      const row = el('div', 'qa-chips');
      data.buttons.forEach((b) => {
        const c = el('button', 'qa-chip', b.label);
        c.type = 'button';
        c.onclick = () => { row.remove(); send(b.message, b.label); };
        row.appendChild(c);
      });
      body.appendChild(row);
    }
    scroll();
  }

  async function send(message, shownText) {
    body.querySelectorAll('.qa-chips').forEach((n) => n.remove());
    addMsg(shownText || message, 'user');
    const typing = addMsg('…', 'bot typing');
    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, history: history.slice(-8) }),
      });
      const data = await res.json();
      typing.remove();
      addMsg(data.reply, 'bot');
      addExtras(data);
      if (!message.startsWith('__')) history.push({ role: 'user', content: message });
      history.push({ role: 'assistant', content: data.reply });
      if (data.refresh && location.pathname === '/dashboard') setTimeout(() => location.reload(), 1500);
    } catch (e) {
      typing.remove();
      addMsg('⚠️ Could not reach the QueueAI server.', 'bot');
    }
  }

  // ---- events
  function toggle(open) {
    opened = open;
    panel.classList.toggle('open', open);
    fab.classList.toggle('hide', open);
    if (open && !body.children.length) {
      addMsg("Hi! I'm the QueueAI assistant 👋 What would you like to do?", 'bot');
      addExtras({ buttons: [
        { label: 'My token', message: 'my token status' },
        { label: 'Join queue', message: 'join queue' },
        { label: 'Wait time', message: 'how long is the wait' },
        { label: 'Now serving', message: 'who is being served now' },
      ]});
    }
    if (open) input.focus();
  }
  fab.onclick = () => toggle(true);
  close.onclick = () => toggle(false);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && opened) toggle(false); });
  form.onsubmit = (e) => {
    e.preventDefault();
    const v = input.value.trim();
    if (!v) return;
    input.value = '';
    send(v);
  };
})();
