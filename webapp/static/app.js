/* 音频内容保护系统 · 前端逻辑（原生 JS，无构建） */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const setText = (id, text) => { const el = $(id); if (el) el.textContent = text; };
  const state = {
    meta: null,
    preset: 'paper',
    embed: { file: null, blob: null, name: '', result: null, origBlob: null, done: false },
    detect: { file: null, done: false },
    attack: { file: null, name: '', running: false, done: false },
    audioCtx: null,
  };

  const FAST = ['无攻击', '低通 8kHz', 'MP3 128kbps(近似)', '抖动 1/100', '时间缩放 110%', '模拟翻录 SNR25dB'];
  const VISIBLE_PRESETS = ['paper', 'best'];
  const PRESET_META = {
    paper: { name: '论文', desc: '严格复现 · SNR 优先', bench: '21.9' },
    balanced: { name: '折中', desc: '扩裕量 · 平均通过 24.7/33', bench: '17.3' },
    robust: { name: '强鲁棒', desc: '强鲁棒 · 平均通过 25.3/33', bench: '15.9' },
    lean: { name: '推荐', desc: '省能量 · SNR 回到 20+', bench: '20.6' },
    best: { name: '最佳', desc: '综合平衡 · 平均通过 23.7/33', bench: '19.8' },
  };
  const TAB_META = {
    embed: { eyebrow: 'STEP 01 · EMBED', title: '嵌入水印', sub: '为原始音频嵌入不可听的版权水印' },
    detect: { eyebrow: 'STEP 02 · DETECT', title: '检测提取', sub: '盲同步并提取版权文本' },
    attack: { eyebrow: 'STEP 03 · ATTACK', title: '攻击评测', sub: '批量模拟攻击并评估误码率' },
  };
  const ATTACK_GROUPS = [
    { title: '基线', test: (text) => /无攻击/.test(text) },
    { title: '信号处理', test: (text) => /低通|MP3|AAC/i.test(text) },
    { title: '去同步攻击', test: (text) => /抖动/.test(text) },
    { title: '时间缩放', test: (text) => /时间缩放/.test(text) },
    { title: '音高缩放', test: (text) => /音高缩放/.test(text) },
    { title: '翻录', test: (text) => /模拟翻录/.test(text) },
    { title: '其它', test: () => true },
  ];

  // ---------------------------------------------------------------- 工作台状态
  function presetMeta(presetId) {
    return PRESET_META[presetId] || { name: presetId || '未命名', desc: '自定义参数策略', bench: '' };
  }

  function visiblePresets() {
    const all = (state.meta && state.meta.presets) || [];
    const shown = all.filter((p) => VISIBLE_PRESETS.includes(p.preset));
    return shown.length ? shown : all.slice(0, 2);
  }

  function activateTab(name) {
    const key = TAB_META[name] ? name : 'embed';
    document.querySelectorAll('.tab').forEach((tab) => {
      const active = tab.dataset.tab === key;
      tab.classList.toggle('active', active);
      if (active) tab.setAttribute('aria-current', 'page');
      else tab.removeAttribute('aria-current');
    });
    document.querySelectorAll('.panel').forEach((panel) => {
      panel.classList.toggle('active', panel.id === 'panel-' + key);
    });
    const meta = TAB_META[key];
    $('page-eyebrow').textContent = meta.eyebrow;
    $('page-title').textContent = meta.title;
    $('page-sub').textContent = meta.sub;
    window.requestAnimationFrame(() => {
      document.querySelectorAll('.panel.active canvas.wave').forEach((canvas) => {
        if (canvas._lastSamples) drawSamples(canvas, canvas._lastSamples, canvas._opts || {});
      });
    });
  }

  function refreshSteps() {
    const doneMap = {
      embed: !!state.embed.done,
      detect: !!state.detect.done,
      attack: !!state.attack.done,
    };
    document.querySelectorAll('.tab-state[data-state]').forEach((el) => {
      const done = !!doneMap[el.dataset.state];
      el.textContent = done ? '已完成' : '待开始';
      el.classList.toggle('done', done);
      const tab = el.closest('.tab');
      if (tab) tab.classList.toggle('done', done);
    });
  }

  function updateSampleChip(text) {
    const el = $('sample-chip-value');
    if (el) el.textContent = text || '尚未生成';
  }

  // ---------------------------------------------------------------- 工具
  function toast(msg, ms = 4200) {
    const el = $('toast');
    el.textContent = msg;
    el.classList.remove('hidden');
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.add('hidden'), ms);
  }

  function fmtBytes(n) {
    if (n < 1024) return n + ' B';
    if (n < 1048576) return (n / 1024).toFixed(1) + ' KB';
    return (n / 1048576).toFixed(2) + ' MB';
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function berClass(ber) {
    if (ber === null || ber === undefined) return '';
    if (ber <= 0.0001) return 'good';
    if (ber < 0.05) return 'good';
    if (ber < 0.2) return 'warn';
    return 'bad';
  }

  function audioCtx() {
    if (!state.audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      state.audioCtx = new Ctx();
    }
    return state.audioCtx;
  }

  async function decodeBlob(blob) {
    const buf = await blob.arrayBuffer();
    return await audioCtx().decodeAudioData(buf).catch(() => null);
  }

  // ---------------------------------------------------------------- 画波形
  function drawSamples(canvas, samples, opts = {}) {
    canvas._lastSamples = samples;
    canvas._opts = opts;
    const color = opts.color || '#4e9fff';
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth || 600;
    const h = canvas.clientHeight || 90;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const ctx = canvas.getContext('2d');
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, w, h);

    ctx.strokeStyle = '#1d2531';
    ctx.beginPath();
    ctx.moveTo(0, h / 2);
    ctx.lineTo(w, h / 2);
    ctx.stroke();

    if (!samples || !samples.length) {
      ctx.fillStyle = '#4a5666';
      ctx.font = '12px sans-serif';
      ctx.fillText('暂无波形', 10, h / 2 - 6);
      return;
    }

    const block = Math.max(1, Math.floor(samples.length / w));
    let peak = 0.0001;
    for (let i = 0; i < samples.length; i += 1) peak = Math.max(peak, Math.abs(samples[i]));
    const scale = (h / 2 - 4) / Math.min(1, Math.max(peak, opts.minPeak || 0.05));

    ctx.strokeStyle = color;
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = 0; x < w; x += 1) {
      const start = x * block;
      const end = Math.min(samples.length, start + block);
      let mn = 0, mx = 0;
      for (let i = start; i < end; i += 1) {
        const v = samples[i];
        if (v < mn) mn = v;
        if (v > mx) mx = v;
      }
      const y1 = h / 2 - mx * scale;
      const y2 = h / 2 - mn * scale;
      ctx.moveTo(x + 0.5, y1);
      ctx.lineTo(x + 0.5, Math.max(y2, y1 + 0.6));
    }
    ctx.stroke();
  }

  function chanData(buffer) {
    return buffer ? buffer.getChannelData(0) : null;
  }

  async function showWaveform(canvasId, blob) {
    const canvas = $(canvasId);
    if (!blob) { canvas.classList.add('hidden'); drawSamples(canvas, null); return null; }
    const buffer = await decodeBlob(blob);
    canvas.classList.remove('hidden');
    drawSamples(canvas, chanData(buffer), { color: '#4fc38a' });
    return buffer;
  }

  // ---------------------------------------------------------------- 上传与文件
  async function pickFile(file) {
    if (!file) return null;
    if (!/\.wav$/i.test(file.name) && file.type !== 'audio/wav' && file.type !== 'audio/x-wav') {
      toast('只支持 WAV。其它格式请先用 ffmpeg 转成 wav：ffmpeg -i in.mp3 -ac 1 -ar 44100 out.wav');
      return null;
    }
    return file;
  }

  function fileInfoHtml(file, buffer) {
    const dur = buffer ? buffer.duration : 0;
    return [
      '<span>文件名 ' + escapeHtml(file.name) + '</span>',
      '<span>大小 ' + fmtBytes(file.size) + '</span>',
      dur ? '<span>时长 ' + dur.toFixed(2) + ' s</span>' : '',
      buffer ? '<span>采样率 ' + buffer.sampleRate + ' Hz</span>' : '',
      buffer ? '<span>声道 ' + buffer.numberOfChannels + '</span>' : '',
    ].join('');
  }

  // ---------------------------------------------------------------- 元数据
  async function loadMeta() {
    const health = await fetch('/api/health').then((r) => r.json()).catch(() => ({ ok: false, error: '服务未启动' }));
    if (!health.ok) toast('算法包导入失败：' + (health.error || '未知错误'));

    const meta = await fetch('/api/meta').then((r) => r.json()).catch(() => null);
    if (!meta || !meta.presets) return;
    state.meta = meta;

    const sel = $('preset');
    const presets = visiblePresets();
    sel.innerHTML = presets
      .map((p) => {
        const pm = presetMeta(p.preset);
        return '<option value="' + escapeHtml(p.preset) + '">' +
          escapeHtml(pm.name + ' · ' + pm.desc) + '</option>';
      })
      .join('');
    state.preset = meta.default_preset || presets[0].preset;
    if (!presets.some((p) => p.preset === state.preset)) state.preset = presets[0].preset;
    sel.value = state.preset;
    sel.onchange = () => {
      state.preset = sel.value;
      renderPresetCards();
      renderParamHint();
    };
    renderPresetCards();
    renderParamHint();

    const groups = ATTACK_GROUPS.map((rule) => ({ title: rule.title, items: [] }));
    (meta.attacks || []).forEach((attack) => {
      const text = String(attack.label || attack.id || '');
      const idx = ATTACK_GROUPS.findIndex((rule) => rule.test(text));
      groups[idx < 0 ? groups.length - 1 : idx].items.push(attack);
    });
    const grid = $('attack-grid');
    grid.innerHTML = groups
      .filter((group) => group.items.length)
      .map((group) =>
        '<section class="attack-group">' +
          '<div class="attack-group-title">' + escapeHtml(group.title) + '</div>' +
          '<div class="attack-group-grid">' +
            group.items.map((a) =>
              '<label class="chk"><input type="checkbox" value="' + escapeHtml(a.id) + '">' +
              escapeHtml(a.label) + '</label>').join('') +
          '</div>' +
        '</section>')
      .join('');
    grid.querySelectorAll('input').forEach((cb) => {
      cb.onchange = () => cb.closest('.chk').classList.toggle('on', cb.checked);
    });
    selectAttacks(FAST);
    $('foot-info').textContent = '音频内容保护 · 大作业演示 · 帧长 ' +
      meta.presets[0].frame_seconds + ' s';
  }

  function renderPresetCards() {
    const list = $('preset-list');
    if (!list || !state.meta || !state.meta.presets) return;
    list.innerHTML = visiblePresets().map((p) => {
      const meta = presetMeta(p.preset);
      const active = p.preset === state.preset;
      return '<button class="preset-btn' + (active ? ' active' : '') + '" type="button" role="radio" ' +
        'aria-checked="' + (active ? 'true' : 'false') + '" data-preset="' + escapeHtml(p.preset) + '" ' +
        'title="' + escapeHtml(meta.desc) + '">' + escapeHtml(meta.name) + '</button>';
    }).join('');
    list.querySelectorAll('.preset-btn').forEach((btn) => {
      btn.onclick = () => {
        state.preset = btn.dataset.preset;
        const sel = $('preset');
        if (sel) sel.value = state.preset;
        renderPresetCards();
        renderParamHint();
      };
    });
  }

  function currentParams() {
    if (!state.meta) return null;
    const presets = state.meta.presets;
    return presets.find((p) => p.preset === state.preset) || visiblePresets()[0] || presets[0];
  }

  function renderParamHint() {
    const p = currentParams();
    if (!p) return;
    const hintEl = $('param-hint');
    if (hintEl) hintEl.textContent =
      '帧长 ' + p.frame_seconds + ' s · 每帧 ' + p.bits_per_frame + ' bit（同步 ' + p.sync_code_len +
      ' + 版权 ' + p.msg_len + '）· 最短 ' + p.min_seconds + ' s';
    const note = $('preset-note');
    if (note) {
      const meta = presetMeta(p.preset);
      note.textContent = '当前策略：' + meta.name +
        (meta.desc ? ' · ' + meta.desc : '') +
        (meta.bench ? ' · 三音频平均 SNR ' + meta.bench + ' dB' : '');
    }
    setText('rec-preset', presetMeta(p.preset).name);
    updatePayloadHint();
  }

  // 版权位是定长的：按 UTF-8 字节算占用，超出部分会被截断（截在完整字符上，避免解码出乱码）
  function utf8Bits(s) {
    return new TextEncoder().encode(s).length * 8;
  }

  function fitPayload(text, msgLen) {
    let out = '';
    for (const ch of text) {
      if (utf8Bits(out + ch) > msgLen) break;
      out += ch;
    }
    return out;
  }

  function updatePayloadHint() {
    const p = currentParams();
    const hint = $('payload-hint');
    if (!p || !hint) return;
    const raw = $('payload').value;
    const used = utf8Bits(raw);
    const fitted = fitPayload(raw, p.msg_len);
    const over = fitted.length < raw.length;
    hint.textContent = over ? '超出容量，将截断为 “' + fitted + '”' : 'ASCII 8 bit/字 · 中文 24 bit/字';
    hint.style.color = over ? 'var(--warn)' : '';
    setText('payload-count', Math.min(used, p.msg_len) + ' / ' + p.msg_len + ' bit');
    setText('rec-payload', raw ? fitted + ' · ' + used + ' bit' : '—');
    const fill = $('payload-meter-fill');
    if (fill) {
      const pct = Math.min(100, Math.max(0, (used / (p.msg_len || 1)) * 100));
      fill.style.width = pct.toFixed(1) + '%';
      fill.classList.toggle('over', over || used > p.msg_len);
      const meter = fill.parentElement;
      if (meter) {
        meter.setAttribute('aria-valuemax', String(p.msg_len));
        meter.setAttribute('aria-valuenow', String(Math.min(used, p.msg_len)));
      }
    }
    return fitted;
  }

  // ---------------------------------------------------------------- 嵌入
  async function onEmbedFile(file) {
    const f = await pickFile(file);
    if (!f) return;
    state.embed.file = f;
    const dz = $('dz-embed');
    if (dz) dz.classList.add('loaded');
    setText('rec-file', f.name);
    $('info-embed').classList.remove('hidden');
    $('info-embed').innerHTML = fileInfoHtml(f, null);
    const buffer = await showWaveform('wave-embed', f);
    $('info-embed').innerHTML = fileInfoHtml(f, buffer);
    const au = $('audio-embed');
    au.classList.remove('hidden');
    au.src = URL.createObjectURL(f);
    const p = currentParams();
    if (p && buffer && buffer.duration < p.min_seconds) {
      notice('embed-notice', '音频只有 ' + buffer.duration.toFixed(1) + ' s，少于最短 ' +
        p.min_seconds + ' s（' + p.frame_seconds + ' s/帧），服务端会拒绝。', 'err');
    } else {
      notice('embed-notice', '');
    }
  }

  function notice(id, text, cls) {
    const el = $(id);
    if (!text) { el.classList.add('hidden'); el.textContent = ''; return; }
    el.className = 'banner ' + (cls || '');
    el.textContent = text;
    el.classList.remove('hidden');
  }

  async function doEmbed() {
    if (!state.embed.file) { toast('请先选择原始音频'); return; }
    const btn = $('btn-embed');
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
    const t0 = performance.now();
    $('embed-status').textContent = '正在嵌入音频，请稍候…';
    try {
      const p = currentParams();
      const payload = p ? fitPayload($('payload').value, p.msg_len) : $('payload').value;
      if (p && payload !== $('payload').value) {
        notice('embed-notice', '版权文本超出 ' + p.msg_len + ' bit 容量，已截断为 “' + payload + '” 写入。', '');
      }
      const fd = new FormData();
      fd.append('file', state.embed.file);
      fd.append('payload', payload);
      fd.append('preset', state.preset);
      const r = await fetch('/api/embed', { method: 'POST', body: fd });
      const data = await r.json();
      if (!r.ok || !data.ok) throw new Error(data.error || ('HTTP ' + r.status));
      state.embed.result = data;

      const wmBlob = await fetch(data.watermarked_url).then((x) => x.blob());
      const origBlob = await fetch(data.original_url).then((x) => x.blob());
      state.embed.blob = wmBlob;
      state.embed.origBlob = origBlob;
      state.embed.name = data.watermarked_name;

      $('result-embed').classList.remove('hidden');
      $('dl-wm').href = data.watermarked_url;
      $('dl-wm').setAttribute('download', data.watermarked_name);
      $('dl-orig').href = data.original_url;
      $('dl-orig').setAttribute('download', data.original_name);
      $('player-wm').src = data.watermarked_url;
      $('player-orig').src = data.original_url;
      $('bits-str').textContent = data.msg_bits_str;
      $('bits-len').textContent = data.msg_bits_str.length;

      const snrCls = data.snr >= 20 ? 'good' : (data.snr >= 15 ? 'warn' : 'bad');
      const elapsed = ((performance.now() - t0) / 1000).toFixed(1);
      $('metrics-embed').classList.remove('hidden');
      $('metrics-embed').innerHTML = [
        metric('时长', data.duration.toFixed(1), 's'),
        metric('帧数', data.frames, ''),
        metric('耗时', elapsed, 's'),
        metric('容量', data.params.capacity_bps, 'bit/s'),
      ].join('');
      $('embed-status').textContent = '完成：' + data.params.preset + ' 预设，' +
        (data.resampled ? '输入已重采样至 44.1 kHz' : '采样率 44.1 kHz');
      notice('embed-notice', '');

      $('embed-hero-snr').textContent = data.snr.toFixed(2);
      const verdictEl = $('embed-verdict');
      verdictEl.textContent = data.snr >= 20 ? '不可听性达标' :
        (data.snr >= 15 ? '接近阈值' : '失真偏高');
      verdictEl.className = 'verdict-badge ' + snrCls;
      setText('rec-file', state.embed.file.name);
      setText('rec-frames', data.frames + ' 帧');
      setText('rec-elapsed', elapsed + ' s');
      setText('rec-snr', data.snr.toFixed(2) + ' dB');
      state.embed.done = true;
      refreshSteps();
      const activePreset = presetMeta((data.params && data.params.preset) || state.preset);
      updateSampleChip((data.watermarked_name || state.embed.name || '水印音频') + ' · ' +
        activePreset.name + ' · SNR ' + data.snr.toFixed(2) + ' dB');

      // 波形三连
      const [b1, b2] = await Promise.all([decodeBlob(origBlob), decodeBlob(wmBlob)]);
      drawSamples($('wave-orig'), chanData(b1), { color: '#5eb8a8' });
      drawSamples($('wave-wm'), chanData(b2), { color: '#4fc38a' });
      if (b1 && b2) {
        const a = b1.getChannelData(0), b = b2.getChannelData(0);
        const n = Math.min(a.length, b.length);
        const d = new Float32Array(n);
        for (let i = 0; i < n; i += 1) d[i] = (b[i] - a[i]) * 20;
        drawSamples($('wave-diff'), d, { color: '#e0a84b', minPeak: 0.02 });
      }
      $('payload-attack').value = $('payload').value;
      $('payload-detect').value = $('payload').value;
      toast('水印生成完成：SNR ' + data.snr.toFixed(2) + ' dB', 3000);
    } catch (err) {
      toast('嵌入失败：' + err.message, 6000);
      $('embed-status').textContent = '';
    } finally {
      btn.disabled = false;
      btn.removeAttribute('aria-busy');
    }
  }

  function metric(k, v, unit, cls) {
    return '<div class="metric ' + (cls || '') + '"><div class="k">' + k +
      '</div><div class="v">' + v + (unit ? ' <small>' + unit + '</small>' : '') + '</div></div>';
  }

  function renderBitGrid(rawBits) {
    const grid = $('bit-grid');
    if (!grid) return;
    const bits = String(rawBits || '').replace(/[^01]/g, '');
    if (!bits) {
      grid.innerHTML = '<p class="bit-empty">未提取到有效比特，无法生成比特矩阵。</p>';
      return;
    }
    const bytes = [];
    for (let i = 0; i < bits.length; i += 8) bytes.push(bits.slice(i, i + 8));
    grid.innerHTML = bytes.map((byte, byteIndex) => {
      const label = 'B' + (byteIndex + 1);
      const cells = byte.split('').map((bit, bitIndex) => {
        const one = bit === '1';
        const title = label + ' · 第 ' + (bitIndex + 1) + ' 位：' + bit;
        return '<span class="bit ' + (one ? 'one' : 'zero') + '" title="' + title +
          '" aria-label="' + title + '">' + bit + '</span>';
      }).join('');
      return '<div class="byte"><span class="byte-label">' + label + '</span>' +
        '<div class="byte-bits">' + cells + '</div></div>';
    }).join('');
  }

  // ---------------------------------------------------------------- 检测
  async function onDetectFile(file) {
    const f = await pickFile(file);
    if (!f) return;
    state.detect.file = f;
    const dz = $('dz-detect');
    if (dz) dz.classList.add('loaded');
    $('info-detect').classList.remove('hidden');
    $('info-detect').innerHTML = fileInfoHtml(f, null);
    const buffer = await showWaveform('wave-detect', f);
    $('info-detect').innerHTML = fileInfoHtml(f, buffer);
    const au = $('audio-detect');
    au.classList.remove('hidden');
    au.src = URL.createObjectURL(f);
  }

  async function doDetect() {
    if (!state.detect.file) { toast('请先选择待检测音频'); return; }
    const btn = $('btn-detect');
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
    $('detect-status').textContent = '正在盲检测（同步码搜索耗时较长）…';
    try {
      const fd = new FormData();
      fd.append('file', state.detect.file);
      fd.append('payload', $('payload-detect').value.trim());
      fd.append('preset', state.preset);
      const r = await fetch('/api/detect', { method: 'POST', body: fd });
      const d = await r.json();
      if (!r.ok || !d.ok) throw new Error(d.error || ('HTTP ' + r.status));

      $('result-detect').classList.remove('hidden');
      const detCls = d.detection >= 0.999 ? 'good' : (d.detection > 0 ? 'warn' : 'bad');
      const m = [
        metric('同步检出率 P', d.detection.toFixed(2), '', detCls),
        metric('版权 BER', d.ber === null ? '—' : d.ber.toFixed(3), '', d.ber === null ? '' : berClass(d.ber)),
        metric('同步起点', d.start, 'sample', d.sync_ok ? 'good' : 'bad'),
        metric('汉明距离', d.sync_hamming + ' / ' + d.sync_threshold_used, '阈值', d.sync_ok ? 'good' : 'bad'),
        metric('有效帧', d.n_frames, ''),
        metric('耗时', d.elapsed, 's'),
      ];
      $('metrics-detect').innerHTML = m.join('');
      $('kv-detect').innerHTML = [
        '<div>预设 <b>' + escapeHtml(d.params.preset) + '</b></div>',
        '<div>同步码位数 <b>' + d.sync_code_len_used + '</b></div>',
        '<div>时长 <b>' + d.duration.toFixed(2) + ' s</b></div>',
        '<div>输入采样率 <b>' + d.input_sr + ' Hz</b>' + (d.resampled ? '（已重采样）' : '') + '</div>',
      ].join('');

      $('bits-detect').textContent = d.bits_str;
      renderBitGrid(d.bits_str);
      const txt = (d.text || '').replace(/\u0000/g, '');
      const el = $('text-detect');
      el.textContent = txt || '（未解出可读文本）';
      const expect = $('payload-detect').value.trim();
      el.className = 'decoded' + (!expect ? '' : (txt === expect ? ' good' : ' bad'));
      const verdictEl = $('detect-verdict');
      if (!expect) {
        verdictEl.textContent = '已提取 · 未提供原文比对';
        verdictEl.className = 'verdict-banner neutral';
      } else if (txt && txt === expect) {
        verdictEl.textContent = '提取成功 · 与原文一致';
        verdictEl.className = 'verdict-banner good';
      } else {
        verdictEl.textContent = '提取有误 · 与原文不一致';
        verdictEl.className = 'verdict-banner bad';
      }
      const exEl = $('expect-detect');
      if (!expect) {
        exEl.textContent = '未填写原始文本，无法计算 BER，也无法判断解出文本是否正确。';
        exEl.className = 'muted';
      } else if (txt === expect) {
        exEl.textContent = '与原始文本一致：' + expect;
        exEl.className = 'muted good';
      } else {
        exEl.textContent = '与原始文本不一致：期望 “' + expect + '”，解出 “' +
          (txt || '空') + '”（比特受攻击或容量截断时会缺字符）。';
        exEl.className = 'muted bad';
      }

      const tb = $('frames-table').querySelector('tbody');
      tb.innerHTML = (d.frames || []).map((f) =>
        '<tr><td class="num">' + f.frame + '</td><td class="num">' + f.pos +
        '</td><td class="num">' + f.hamming + '</td><td>' +
        (f.detected ? '<span class="good">检出</span>' : '<span class="bad">未检出</span>') +
        '</td><td class="num ' + (f.ber === null ? '' : berClass(f.ber)) + '">' +
        (f.ber === null ? '—' : f.ber.toFixed(3)) + '</td></tr>').join('');

      state.detect.done = true;
      refreshSteps();
      $('detect-status').textContent = '完成';
      toast('检测完成：P=' + d.detection.toFixed(2) +
        (d.ber === null ? '' : '，BER=' + d.ber.toFixed(3)), 3500);
    } catch (err) {
      toast('检测失败：' + err.message, 6000);
      $('detect-status').textContent = '';
    } finally {
      btn.disabled = false;
      btn.removeAttribute('aria-busy');
    }
  }

  // ---------------------------------------------------------------- 攻击
  function selectAttacks(labels) {
    document.querySelectorAll('#attack-grid input').forEach((cb) => {
      cb.checked = labels.includes(cb.value);
      cb.closest('.chk').classList.toggle('on', cb.checked);
    });
  }

  function chosenAttacks() {
    return Array.from(document.querySelectorAll('#attack-grid input:checked')).map((cb) => cb.value);
  }

  async function useWatermarked() {
    if (!state.embed.blob) { toast('还没有生成水印音频，先在「嵌入水印」页生成'); return; }
    const f = new File([state.embed.blob], state.embed.name || 'watermarked.wav', { type: 'audio/wav' });
    state.attack.file = f;
    state.attack.name = f.name;
    $('attack-source-label').textContent = '当前样本：' + f.name + '（' + fmtBytes(f.size) + '）';
    $('payload-attack').value = $('payload').value;
    notice('attack-notice', '');
  }

  async function onAttackFile(file) {
    const f = await pickFile(file);
    if (!f) return;
    state.attack.file = f;
    state.attack.name = f.name;
    $('attack-source-label').textContent = '当前样本：' + f.name + '（' + fmtBytes(f.size) + '）';
  }

  function resetAttackResults() {
    $('attack-cards').innerHTML = '';
    $('attack-bars').innerHTML = '';
    $('metrics-attack').innerHTML = '';
    const ring = $('attack-ring');
    if (ring) {
      ring.style.setProperty('--pct', '0%');
      ring.setAttribute('aria-label', '完全通过率');
    }
    $('attack-ring-value').textContent = '—';
    $('attack-verdict').textContent = '—';
    $('attack-hero-note').textContent = '';
  }

  async function doAttack() {
    if (state.attack.running) return;
    if (!state.attack.file) { toast('请先选择水印音频（或点「使用上面生成的水印音频」）'); return; }
    const list = chosenAttacks();
    if (!list.length) { toast('请至少选择一条攻击'); return; }

    state.attack.running = true;
    state.attack.done = false;
    refreshSteps();
    const btn = $('btn-attack');
    btn.disabled = true;
    btn.setAttribute('aria-busy', 'true');
    $('attack-empty').classList.add('hidden');
    $('result-attack').classList.remove('hidden');
    resetAttackResults();
    const prog = $('attack-progress');
    prog.classList.remove('hidden');
    $('attack-bar').style.width = '0%';
    $('attack-progress-text').textContent = '准备中… 0 / ' + list.length;

    const rows = [];
    const t0 = performance.now();
    try {
      const fd = new FormData();
      fd.append('file', state.attack.file);
      fd.append('payload', $('payload-attack').value.trim());
      fd.append('preset', state.preset);
      fd.append('attacks', JSON.stringify(list));

      const resp = await fetch('/api/attack', { method: 'POST', body: fd });
      if (!resp.ok) {
        const e = await resp.json().catch(() => ({}));
        throw new Error(e.error || ('HTTP ' + resp.status));
      }
      const reader = resp.body.getReader();
      const dec = new TextDecoder();
      let buf = '';
      let done = 0;
      let total = list.length;
      for (;;) {
        const { value, done: eof } = await reader.read();
        if (eof) break;
        buf += dec.decode(value, { stream: true });
        let idx;
        while ((idx = buf.indexOf('\n')) >= 0) {
          const line = buf.slice(0, idx).trim();
          buf = buf.slice(idx + 1);
          if (!line) continue;
          let msg;
          try { msg = JSON.parse(line); } catch (e) { continue; }
          if (msg.type === 'start') { total = msg.total; continue; }
          if (msg.type === 'error') { throw new Error(msg.message); }
          if (msg.type === 'result') {
            done += 1;
            rows.push(msg);
            appendAttackRow(msg);
            $('attack-bar').style.width = Math.round((done / total) * 100) + '%';
            $('attack-progress-text').textContent = done + ' / ' + total + ' · ' + msg.attack;
          }
        }
      }
      renderAttackSummary(rows);
      state.attack.done = true;
      refreshSteps();
      $('attack-progress-text').textContent = '完成 ' + rows.length + ' 项 · 用时 ' +
        ((performance.now() - t0) / 1000).toFixed(1) + ' s';
      toast('攻击测试完成，共 ' + rows.length + ' 项', 3000);
    } catch (err) {
      toast('攻击测试失败：' + err.message, 7000);
      $('attack-progress-text').textContent = '失败：' + err.message;
    } finally {
      state.attack.running = false;
      btn.disabled = false;
      btn.removeAttribute('aria-busy');
    }
  }

  function appendAttackRow(r) {
    const ber = r.ber === null || r.ber === undefined ? null : Number(r.ber);
    const detection = r.detection === undefined || r.detection === null ? null : Number(r.detection);
    const syncFailed = r.sync_ok === false;
    const failed = !r.ok || syncFailed || ber === null;

    let badgeText = '失败';
    let badgeCls = 'bad';
    if (!failed) {
      if (ber <= 0.05) { badgeText = '稳健'; badgeCls = 'good'; }
      else if (ber < 0.2) { badgeText = '一般'; badgeCls = 'warn'; }
      else { badgeText = '失效'; badgeCls = 'bad'; }
    }

    const card = document.createElement('article');
    card.className = 'attack-result-card';
    const cardIndex = r.index !== undefined && r.index !== null
      ? r.index
      : $('attack-cards').children.length + 1;
    let footNote = '';
    if (!r.ok) {
      const errText = r.error || '攻击失败';
      footNote = '<span class="arc-error" title="' + escapeHtml(errText) + '">' + escapeHtml(errText) + '</span>';
    } else if (syncFailed) {
      footNote = '<span class="arc-error">同步失败</span>';
    } else if (ber === null) {
      footNote = '<span class="muted">未计算 BER</span>';
    }
    const dl = r.url
      ? '<a class="arc-dl" href="' + escapeHtml(r.url) + '" download>下载 WAV</a>'
      : '';
    if (!footNote && !dl) footNote = '<span class="muted">无音频输出</span>';
    card.innerHTML =
      '<div class="arc-head">' +
        '<span class="arc-id">#' + escapeHtml(cardIndex) + '</span>' +
        '<span class="arc-title" title="' + escapeHtml(r.attack || '未命名攻击') + '">' +
          escapeHtml(r.attack || '未命名攻击') + '</span>' +
        '<span class="arc-badge ' + badgeCls + '">' + badgeText + '</span>' +
      '</div>' +
      '<div class="arc-body">' +
        '<div class="arc-ber"><span>BER</span><strong class="' + (failed ? 'muted' : badgeCls) + '">' +
          (failed ? '—' : ber.toFixed(3)) + '</strong></div>' +
        '<div class="arc-stats">' +
          '<div><span>P</span><b>' + (detection === null ? '—' : detection.toFixed(2)) + '</b></div>' +
          '<div><span>起点</span><b>' + (r.start === undefined || r.start === null ? '—' : r.start) + '</b></div>' +
          '<div><span>帧数</span><b>' + (r.n_frames === undefined || r.n_frames === null ? '—' : r.n_frames) + '</b></div>' +
        '</div>' +
      '</div>' +
      '<div class="arc-foot">' + footNote + dl + '</div>';
    $('attack-cards').appendChild(card);

    if (ber !== null) {
      const box = $('attack-bars');
      const row = document.createElement('div');
      row.className = 'bar-row';
      const pct = Math.max(1.5, Math.min(100, ber * 100));
      row.innerHTML = '<span class="muted">' + escapeHtml(r.attack || '未命名攻击') + '</span>' +
        '<div class="bar-track"><div class="bar-fill ' + (berClass(ber) || '') + '" style="width:' + pct + '%"></div></div>' +
        '<span class="num ' + berClass(ber) + '">' + ber.toFixed(3) + '</span>';
      box.appendChild(row);
    }
  }

  function renderAttackSummary(rows) {
    const ok = rows.filter((r) => r.ok && r.ber !== null && r.ber !== undefined);
    const ber = ok.map((r) => Number(r.ber));
    const avg = ber.length ? ber.reduce((a, b) => a + b, 0) / ber.length : null;
    const total = rows.length;
    const pass = ok.filter((r) => Number(r.ber) <= 0.0001 && (r.detection || 0) >= 0.999).length;
    const passRatio = total ? pass / total : 0;
    const pct = Math.round(passRatio * 100);
    const ring = $('attack-ring');
    ring.style.setProperty('--pct', pct + '%');
    ring.setAttribute('aria-label', '完全通过率 ' + pct + '%');
    $('attack-ring-value').textContent = pass + '/' + total;

    let verdict = '鲁棒性不足';
    if (total) {
      if (pass === total) verdict = '整体稳健';
      else if (passRatio >= 0.6) verdict = '存在薄弱项';
    }
    $('attack-verdict').textContent = verdict;

    const worst = ok.slice().sort((a, b) => Number(b.ber) - Number(a.ber))[0];
    const failedRow = rows.find((r) =>
      !r.ok || r.sync_ok === false || r.ber === null || r.ber === undefined);
    const worstText = failedRow
      ? failedRow.attack + '（失败）'
      : (worst ? worst.attack + '（' + Number(worst.ber).toFixed(3) + '）' : '—');
    $('attack-hero-note').textContent = '平均 BER ' +
      (avg === null ? '—' : avg.toFixed(3)) + ' · 最差项：' + worstText;

    $('metrics-attack').innerHTML = [
      metric('平均 BER', avg === null ? '—' : avg.toFixed(3), '', avg === null ? '' : berClass(avg)),
      metric('完全通过', pass + ' / ' + total, '项'),
      metric('最差', failedRow ? failedRow.attack : (worst ? worst.attack : '—'),
        '', failedRow ? 'bad' : 'warn'),
    ].join('');
  }

  async function goNextDetect() {
    activateTab('detect');
    if (state.embed.blob) {
      const file = new File(
        [state.embed.blob],
        state.embed.name || 'watermarked.wav',
        { type: 'audio/wav' }
      );
      await onDetectFile(file);
    }
  }

  async function goNextAttack() {
    if (state.detect.file) {
      state.attack.file = state.detect.file;
      state.attack.name = state.detect.file.name;
      $('attack-source-label').textContent = '当前样本：' + state.detect.file.name +
        '（' + fmtBytes(state.detect.file.size) + '）';
      notice('attack-notice', '');
    } else if (state.embed.blob) {
      await useWatermarked();
    }
    activateTab('attack');
  }

  // ---------------------------------------------------------------- 事件绑定
  function bindDropzone(dzId, handler) {
    const dz = $(dzId);
    const input = dz.querySelector('input[type=file]');
    dz.addEventListener('click', () => input.click());
    dz.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        input.click();
      }
    });
    input.addEventListener('change', () => { if (input.files[0]) handler(input.files[0]); input.value = ''; });
    ['dragenter', 'dragover'].forEach((e) => dz.addEventListener(e, (ev) => {
      ev.preventDefault(); dz.classList.add('over');
    }));
    ['dragleave', 'drop'].forEach((e) => dz.addEventListener(e, (ev) => {
      ev.preventDefault(); dz.classList.remove('over');
    }));
    dz.addEventListener('drop', (ev) => {
      const f = ev.dataTransfer.files && ev.dataTransfer.files[0];
      if (f) handler(f);
    });
  }

  function bind() {
    document.querySelectorAll('.tab').forEach((tab) => {
      tab.onclick = () => activateTab(tab.dataset.tab);
    });
    activateTab('embed');
    refreshSteps();
    updateSampleChip('尚未生成');

    $('payload').addEventListener('input', updatePayloadHint);
    bindDropzone('dz-embed', onEmbedFile);
    bindDropzone('dz-detect', onDetectFile);

    $('btn-embed').onclick = doEmbed;
    $('btn-detect').onclick = doDetect;
    $('btn-attack').onclick = doAttack;
    $('btn-use-wm').onclick = useWatermarked;
    $('btn-next-detect').onclick = goNextDetect;
    $('btn-next-attack').onclick = goNextAttack;
    $('file-attack').onchange = (e) => { if (e.target.files[0]) onAttackFile(e.target.files[0]); e.target.value = ''; };

    $('btn-all').onclick = () => selectAttacks(Array.from(document.querySelectorAll('#attack-grid input')).map((c) => c.value));
    $('btn-none').onclick = () => selectAttacks([]);
    $('btn-fast').onclick = () => selectAttacks(FAST);

    window.addEventListener('resize', () => {
      // 重绘当前可见的波形（尺寸变化后 canvas 会拉伸模糊）
      document.querySelectorAll('.panel.active canvas.wave').forEach((c) => {
        if (c._lastSamples) drawSamples(c, c._lastSamples, c._opts || {});
      });
    });
  }

  bind();
  loadMeta();
})();
