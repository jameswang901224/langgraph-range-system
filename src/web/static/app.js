// SSE client & UI helpers for the range construction system

function fillExample(text) {
    const el = document.getElementById('command');
    if (el) el.value = text;
}

async function startBuild(event) {
    event.preventDefault();
    const cmd = document.getElementById('command')?.value?.trim();
    if (!cmd) { alert('请输入构建指令'); return false; }
    try {
        const r = await fetch('/api/build', {
            method:'POST', headers:{'Content-Type':'application/json'},
            body: JSON.stringify({command: cmd}),
        });
        if (!r.ok) throw new Error(await r.text());
        const d = await r.json();
        window.location.href = `/build/${d.thread_id}`;
    } catch(e) { alert('启动失败: '+e.message); }
    return false;
}

function addLog(areaId, msg) {
    const area = document.getElementById(areaId);
    if (!area) return;
    const div = document.createElement('div');
    div.className = 'text-gray-300';
    div.textContent = '> ' + msg;
    area.appendChild(div);
    area.scrollTop = area.scrollHeight;
}
