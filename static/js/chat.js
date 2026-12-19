/* =============================================================================
   ClassAgent 对话页 · 交互脚本
   -----------------------------------------------------------------------------
   POST /assistant/api/stream/                      对话（SSE）
   GET  /assistant/api/conversations/               会话列表
   GET  /assistant/api/conversations/<uuid>/messages/  某个会话的历史消息
   ============================================================================= */

(function () {
    'use strict';

    var root = document.querySelector('[data-chat]');
    if (!root) return;

    var els = {
        log: root.querySelector('[data-log]'),
        messages: root.querySelector('[data-messages]'),
        // welcome: root.querySelector('[data-welcome]'),
        input: root.querySelector('[data-input]'),
        form: root.querySelector('[data-composer]'),
        send: root.querySelector('[data-send]'),
        stop: root.querySelector('[data-stop]'),
        count: root.querySelector('[data-count]'),
        title: root.querySelector('[data-title]'),
        demoBadge: root.querySelector('[data-demo-badge]'),
        live: document.querySelector('[data-live]'),
        railBtn: root.querySelector('[data-rail-toggle]'),
        scrim: root.querySelector('[data-scrim]')
    };

    var STREAM_URL = '/assistant/api/stream/';
    var CONVERSATIONS_URL = '/assistant/api/conversations/';
    var MAX_LEN = 2000;

    var state = {
        streaming: false,
        conversationId: null,
        messageId: null,
        controller: null,
        active: null
    };

    /* ============================== 小工具 ============================== */

    function esc(text) {
        return String(text).replace(/[&<>"']/g, function (ch) {
            return {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#39;'
            }[ch];
        });
    }

    // 极简 Markdown：先转义再替换，模型输出不会被当成 HTML 执行。
    function mdToHtml(src) {
        function inline(text) {
            return text
                .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
                .replace(/`([^`]+)`/g, '<code>$1</code>');
        }

        var lines = esc(src).split('\n');
        var html = '';
        var list = '';

        lines.forEach(function (line) {
            var text = line.trim();

            if (!text) {
                if (list) { html += '</' + list + '>'; list = ''; }
                return;
            }

            var ol = /^(\d+)[.)、]\s+(.*)$/.exec(text);
            var ul = /^[-*]\s+(.*)$/.exec(text);

            if (ol) {
                if (list !== 'ol') {
                    if (list) html += '</' + list + '>';
                    html += '<ol>';
                    list = 'ol';
                }
                html += '<li>' + inline(ol[2]) + '</li>';
                return;
            }

            if (ul) {
                if (list !== 'ul') {
                    if (list) html += '</' + list + '>';
                    html += '<ul>';
                    list = 'ul';
                }
                html += '<li>' + inline(ul[1]) + '</li>';
                return;
            }

            if (list) { html += '</' + list + '>'; list = ''; }
            html += '<p>' + inline(text) + '</p>';
        });

        if (list) html += '</' + list + '>';
        return html;
    }

    function now() {
        var d = new Date();
        return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
    }

    function formatTime(iso) {
        var d = new Date(iso);
        if (isNaN(d.getTime())) return '';
        return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
    }

    function csrfToken() {
        var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? decodeURIComponent(match[1]) : '';
    }

    function messagesUrl(id) {
        return '/assistant/api/conversations/' + encodeURIComponent(id) + '/messages/';
    }

    /* ============================== 滚动 ============================== */

    var logEl = els.log;
    var raf = 0;

    function follow(force) {
        var near = logEl.scrollHeight - logEl.scrollTop - logEl.clientHeight < 160;
        if (!force && !near) return;
        if (raf) return;
        raf = window.requestAnimationFrame(function () {
            raf = 0;
            logEl.scrollTop = logEl.scrollHeight;
        });
    }

    /* ============================== 消息构建 ============================== */

    function buildAssistant(text, time) {
        var art = document.createElement('article');
        art.className = 'msg msg--assistant';
        art.innerHTML =
            '<span class="msg__avatar" aria-hidden="true">CA</span>' +
            '<div class="msg__body">' +
                '<header class="msg__head">' +
                    '<span class="msg__who">ClassAgent</span>' +
                    '<span class="msg__time">' + time + '</span>' +
                    '<span class="msg__flag" data-flag hidden>已停止</span>' +
                '</header>' +
                '<div class="msg__bubble"><div class="md" data-md></div></div>' +
                '<div class="msg__actions" data-actions hidden>' +
                    '<button class="msg__action" type="button" data-copy>复制</button>' +
                    '<button class="msg__action" type="button" data-retry>重新生成</button>' +
                '</div>' +
            '</div>';

        if (text) {
            art.querySelector('[data-md]').innerHTML = mdToHtml(text);
        }
        art._text = text || '';
        art._caret = null;
        return art;
    }

    function buildUser(text, time) {
        var art = document.createElement('article');
        art.className = 'msg msg--user';
        art.innerHTML =
            '<div class="msg__body">' +
                '<header class="msg__head">' +
                    '<span class="msg__who">我</span>' +
                    '<span class="msg__time">' + time + '</span>' +
                '</header>' +
                '<div class="msg__bubble"><p></p></div>' +
            '</div>';

        art.querySelector('p').textContent = text;
        art._text = text;
        return art;
    }

    function buildPending(time) {
        var art = buildAssistant('', time);
        art.classList.add('is-streaming');
        art.querySelector('[data-md]').innerHTML =
            '<span class="typing"><i></i><i></i><i></i></span>';
        return art;
    }

    /* ============================== SSE 读取 ============================== */

    function dispatchFrame(frame, onEvent) {
        var name = '';
        var data = '';

        frame.split('\n').forEach(function (line) {
            if (line.indexOf('event:') === 0) {
                name = line.slice(6).trim();
            } else if (line.indexOf('data:') === 0) {
                data += line.slice(5).trim();
            }
        });

        if (!name || !data) return;
        try {
            onEvent(name, JSON.parse(data));
        } catch (err) {
            // 坏帧跳过，不要因为一个解析失败中断整条流
        }
    }

    function streamRequest(body, onEvent, signal) {
        return fetch(STREAM_URL, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken()
            },
            body: JSON.stringify(body),
            signal: signal
        }).then(function (res) {
            if (!res.ok) {
                return res.json().catch(function () {
                    return { detail: '请求失败（' + res.status + '）' };
                }).then(function (data) {
                    throw new Error(data.detail || '请求失败');
                });
            }
            if (!res.body) {
                throw new Error('当前浏览器不支持流式读取');
            }

            var reader = res.body.getReader();
            var decoder = new TextDecoder();
            var buffer = '';

            function pump() {
                return reader.read().then(function (chunk) {
                    if (chunk.done) return;
                    buffer += decoder.decode(chunk.value, { stream: true });

                    var frames = buffer.split('\n\n');
                    buffer = frames.pop();
                    frames.forEach(function (frame) {
                        dispatchFrame(frame, onEvent);
                    });

                    return pump();
                });
            }

            return pump();
        });
    }

    /* ============================== 流式渲染 ============================== */

    function setStreaming(on) {
        state.streaming = on;
        els.send.hidden = on;
        els.stop.hidden = !on;
        if (els.live) els.live.textContent = on ? '正在生成回答' : '';
        if (!on) state.active = null;
        updateSend();
    }

    function pushDelta(node, text) {
        var md = node.querySelector('[data-md]');

        if (!node._caret) {
            node._caret = document.createElement('span');
            node._caret.className = 'md__caret';
            md.replaceChildren(node._caret);
        }

        node._text = (node._text || '') + text;
        node._caret.remove();
        md.textContent = node._text;
        md.appendChild(node._caret);
        follow();
    }

    function finishNode(node, status, message) {
        var md = node.querySelector('[data-md]');

        if (node._caret) {
            node._caret.remove();
            node._caret = null;
        }
        node.classList.remove('is-streaming');

        if (status === 'done') {
            md.innerHTML = mdToHtml(node._text || '');
        } else if (status === 'error') {
            md.innerHTML = mdToHtml(node._text || '') +
                '<p class="msg__flag">' + esc(message || '生成失败') + '</p>';
        } else {
            if (node._text) {
                md.innerHTML = mdToHtml(node._text);
            } else {
                md.innerHTML = '<p class="muted">已停止生成。</p>';
            }
            var flag = node.querySelector('[data-flag]');
            if (flag) flag.hidden = false;
        }

        var actions = node.querySelector('[data-actions]');
        if (actions) actions.hidden = false;
        follow(true);
    }

    /* ============================== 发送 ============================== */

    function requestAssistant(text) {
        var node = buildPending(now());
        els.messages.appendChild(node);
        state.active = node;
        state.messageId = null;
        setStreaming(true);
        follow(true);

        state.controller = new AbortController();

        streamRequest(
            {
                query: text,
                conversation_id: state.conversationId,
                inputs: {}
            },
            function (name, data) {
                if (name === 'meta') {
                    state.conversationId = data.conversation_id;
                    state.messageId = data.message_id;
                } else if (name === 'delta') {
                    pushDelta(node, data.text);
                } else if (name === 'done') {
                    finishNode(node, 'done');
                } else if (name === 'error') {
                    finishNode(node, 'error', data.message);
                }
            },
            state.controller.signal
        ).catch(function (err) {
            if (err && err.name === 'AbortError') {
                finishNode(node, 'stopped');
            } else {
                finishNode(node, 'error', err && err.message);
            }
        }).then(function () {
            state.controller = null;
            setStreaming(false);
            loadRail();               // 刷新侧栏，新会话或新标题
        });
    }

    function send(text) {
        var clean = String(text || '').trim();
        if (!clean || state.streaming) return;

        setEmpty(false);
        els.messages.appendChild(buildUser(clean, now()));
        els.input.value = '';
        grow();
        updateCount();

        if (!state.conversationId) {
            els.title.textContent = clean.slice(0, 30);
        }
        requestAssistant(clean);
    }

    function stopGenerating() {
        if (!state.streaming || !state.controller) return;
        state.controller.abort();   // 断开后后端走 GeneratorExit，把消息记成 stopped
    }

    function regenerate(node) {
        if (state.streaming) return;

        var prev = node.previousElementSibling;
        while (prev && !prev.classList.contains('msg--user')) {
            prev = prev.previousElementSibling;
        }
        if (!prev) return;

        var text = prev._text || '';
        node.remove();
        requestAssistant(text);
    }

    /* ============================== 空态 / 会话 ============================== */

    function setEmpty(on) {
        // els.welcome.hidden = !on;
        els.log.classList.toggle('is-empty', on);
    }

    function renderRail(conversations, activeId) {
        var scroll = root.querySelector('.rail__scroll');
        if (!scroll) return;

        if (!conversations.length) {
            scroll.innerHTML = '<p class="rail__group">还没有对话</p>';
            return;
        }

        scroll.innerHTML = '';

        conversations.forEach(function (item) {
            var entry = document.createElement('div');
            entry.className = 'rail__entry';

            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'rail__item' + (item.conversation_id === activeId ? ' is-active' : '');
            btn.setAttribute('data-conversation', item.conversation_id);

            var title = document.createElement('span');
            title.className = 'rail__title';
            title.textContent = item.title || '新对话';

            var meta = document.createElement('span');
            meta.className = 'rail__meta';
            meta.textContent = formatTime(item.last_message_at);

            btn.appendChild(title);
            btn.appendChild(meta);

            var del = document.createElement('button');
            del.type = 'button';
            del.className = 'rail__delete';
            del.setAttribute('data-delete-conversation', item.conversation_id);
            del.setAttribute('aria-label', '删除对话');
            del.title = '删除对话';
            del.textContent = '×';

            entry.appendChild(btn);
            entry.appendChild(del);
            scroll.appendChild(entry);
        });
    }

    function deleteConversation(id) {
        if (!id) return;
        if (state.streaming && state.conversationId === id) return;
        if (!window.confirm('确认删除该对话？')) return;

        fetch('/assistant/api/conversations/' + encodeURIComponent(id) + '/delete/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken()
            },
            body: '{}'
        }).then(function (res) {
            if (!res.ok) throw new Error('删除失败');
            return res.json();
        }).then(function () {
            if (state.conversationId === id) {
                newChat();
            } else {
                loadRail();
            }
        }).catch(function () {
            window.alert('删除对话失败，请稍后重试。');
        });
    }

    function loadRail() {
        return fetch(CONVERSATIONS_URL, { headers: { Accept: 'application/json' } })
            .then(function (res) {
                return res.ok ? res.json() : { results: [] };
            })
            .then(function (data) {
                renderRail(data.results || [], state.conversationId);
            })
            .catch(function () {
                renderRail([], state.conversationId);
            });
    }

    function renderHistory(messages) {
        els.messages.replaceChildren();
        setEmpty(messages.length === 0);

        messages.forEach(function (item) {
            var time = formatTime(item.created_at);
            var node;

            if (item.role === 'user') {
                node = buildUser(item.content, time);
            } else {
                node = buildAssistant(item.content, time);

                if (item.status !== 'done') {
                    var flag = node.querySelector('[data-flag]');
                    if (flag) {
                        flag.hidden = false;
                        flag.textContent = item.status === 'error' ? '生成失败' : '已中断';
                    }
                }

                node.querySelector('[data-actions]').hidden = false;
            }

            els.messages.appendChild(node);
        });

        follow(true);
    }

    function openConversation(id) {
        if (state.streaming) return;

        fetch(messagesUrl(id), { headers: { Accept: 'application/json' } })
            .then(function (res) {
                if (!res.ok) throw new Error('加载失败');
                return res.json();
            })
            .then(function (data) {
                state.conversationId = id;
                state.messageId = null;
                renderHistory(data.results || []);

                var item = root.querySelector('[data-conversation="' + id + '"]');
                els.title.textContent = item
                    ? item.querySelector('.rail__title').textContent
                    : '对话';

                loadRail();
                closeRail();
            })
            .catch(function () {
                // 加载失败保持原样，不弹窗打断
            });
    }

    function newChat() {
        if (state.controller) state.controller.abort();

        state.conversationId = null;
        state.messageId = null;
        state.active = null;

        els.messages.replaceChildren();
        setEmpty(true);
        els.title.textContent = '新对话';

        els.input.value = '';
        grow();
        updateCount();
        els.input.focus();
        els.log.scrollTop = 0;
        closeRail();
        loadRail();
    }

    /* ============================== 输入区 ============================== */

    function grow() {
        els.input.style.height = 'auto';
        els.input.style.height = Math.min(els.input.scrollHeight, 200) + 'px';
    }

    function updateCount() {
        var len = els.input.value.length;
        els.count.textContent = len + ' / ' + MAX_LEN;
        els.count.classList.toggle('is-near', len > MAX_LEN * 0.9);
    }

    function updateSend() {
        els.send.disabled = state.streaming || els.input.value.trim().length === 0;
    }

    function copyText(text, btn) {
        function done() {
            var old = btn.textContent;
            btn.textContent = '已复制';
            window.setTimeout(function () { btn.textContent = old; }, 1400);
        }

        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(text).then(done, done);
            return;
        }

        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand('copy'); } catch (err) { /* 复制失败不阻塞 */ }
        document.body.removeChild(ta);
        done();
    }

    /* ============================== 会话栏 ============================== */

    function openRail() {
        root.classList.add('is-open');
        els.railBtn.setAttribute('aria-expanded', 'true');
        els.scrim.hidden = false;
    }

    function closeRail() {
        root.classList.remove('is-open');
        els.railBtn.setAttribute('aria-expanded', 'false');
        els.scrim.hidden = true;
    }

    /* ============================== 事件绑定 ============================== */

    els.form.addEventListener('submit', function (e) {
        e.preventDefault();
        send(els.input.value);
    });

    els.input.addEventListener('input', function () {
        grow();
        updateCount();
        updateSend();
    });

    els.input.addEventListener('keydown', function (e) {
        if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            if (!state.streaming) send(els.input.value);
        } else if (e.key === 'Escape' && state.streaming) {
            stopGenerating();
        }
    });

    els.stop.addEventListener('click', stopGenerating);

    root.addEventListener('click', function (e) {
        var newChatBtn = e.target.closest('[data-new-chat]');
        if (newChatBtn) { newChat(); return; }

        var prompt = e.target.closest('[data-prompt]');
        if (prompt) { send(prompt.getAttribute('data-prompt')); return; }

        var del = e.target.closest('[data-delete-conversation]');
        if (del) {
            deleteConversation(del.getAttribute('data-delete-conversation'));
            return;
        }

        var item = e.target.closest('[data-conversation]');
        if (item) { openConversation(item.getAttribute('data-conversation')); return; }

        var copy = e.target.closest('[data-copy]');
        if (copy) {
            var msg = copy.closest('.msg');
            var body = msg ? msg.querySelector('[data-md]') : null;
            copyText(body ? body.innerText : (msg ? msg._text : ''), copy);
            return;
        }

        var retry = e.target.closest('[data-retry]');
        if (retry) {
            var target = retry.closest('.msg');
            if (target) regenerate(target);
        }
    });

    els.railBtn.addEventListener('click', function () {
        if (root.classList.contains('is-open')) closeRail();
        else openRail();
    });

    els.scrim.addEventListener('click', closeRail);

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && root.classList.contains('is-open')) closeRail();
    });

    /* ============================== 初始化 ============================== */

    loadRail();
    setEmpty(true);
    els.demoBadge.hidden = true;
    els.title.textContent = '新对话';

    grow();
    updateCount();
    updateSend();
    els.input.focus();
})();
