'use strict';
{
const $ = s => document.querySelector(s), TELA = new URLSearchParams(location.search).has('tela');
if (TELA) document.documentElement.classList.add('tela');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const n = (v, c = 0) => v == null ? '–' : v.toLocaleString('pt-BR', {minimumFractionDigits: c, maximumFractionDigits: c});
const byt = v => { if (v == null) return '–'; let i = 0; const u = ['B', 'kB', 'MB', 'GB', 'TB']; while (v >= 1000 && i < 4) { v /= 1000; i++; } return n(v, i > 1 && v < 100 ? 1 : 0) + ' ' + u[i]; };
const gib = v => v == null ? '–' : n(v / 2 ** 30, 1) + ' GiB';
const dur = s => { if (s == null) return ''; const d = s / 86400 | 0, h = s / 3600 % 24 | 0, m = s / 60 % 60 | 0; return d ? `${d} d ${h} h` : h ? `${h} h ${m} min` : m ? `${m} min` : `${s | 0} s`; };
const hora = (t, seg) => new Date(t * 1000).toLocaleTimeString('pt-BR', {hour: '2-digit', minute: '2-digit', ...(seg && {second: '2-digit'})});
const IC = {
  ok: '<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="8" fill="var(--ok)"/><path d="m4.4 8.3 2.4 2.4 4.8-5" fill="none" stroke="#0b0b0b" stroke-width="1.8"/></svg>',
  av: '<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><path d="M8 .8 15.8 15H.2z" fill="var(--av)"/><path d="M8 5.6v4.6m0 1.4v1.6" stroke="#0b0b0b" stroke-width="1.7"/></svg>',
  cr: '<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.7 0h6.6L16 4.7v6.6L11.3 16H4.7L0 11.3V4.7z" fill="var(--cr)"/><path d="m5 5 6 6m0-6-6 6" stroke="#fff" stroke-width="1.8"/></svg>',
  off: '<svg class="ic" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.8" fill="none" stroke="var(--t2)" stroke-width="1.6"/></svg>'};
const nivel = (v, av, cr) => v == null ? 'off' : v >= cr ? 'cr' : v >= av ? 'av' : 'ok';
const VAR = {ok: 'var(--ok)', av: 'var(--av)', cr: 'var(--cr)', off: 'var(--eixo)'};

// saude do NVMe: null = boa
const ruim = s => !s ? null : !s.ok || s.reserva <= s.reserva_min ? ['cr', 'o disco avisa que está falhando. Copie os dados já'] : s.erros ? ['av', `${n(s.erros)} erros de leitura ou gravação`]
  : s.gasto >= 80 ? ['av', `${n(s.gasto)}% da vida útil gasta`] : null;
/* ---------- saude geral: a frase do topo ---------- */
function problemas(d) {
  const p = [], add = (k, t) => p.push([k, t]), g = d.gpu, m = d.mem;
  const temp = (nome, v, av, cr) => { const k = nivel(v, av, cr); if (k == 'av' || k == 'cr') add(k, `${nome} a ${n(v)} °C`); };
  temp('GPU', g.temp, 75, 85); temp('Processador', d.cpu.temp, 80, 90); temp(`Memória ${m.quente}`, m.max, 80, 88); temp('NVMe', d.nvme_c, 65, 75);
  if (d.vrm?.ok) {
    temp('VRM da GPU', d.vrm.gpu.c, 90, 105); temp('VRM do processador', d.vrm.cpu.c, 90, 105);
    if (d.vrm.vin < 11.4 || d.vrm.vin > 12.6) add('av', `Entrada de 12 V em ${n(d.vrm.vin, 2)} V`);
  } else if (d.vrm) add('av', 'Reguladores (VRM) sem leitura');
  if (g.freio) add('av', 'A placa está reduzindo a velocidade para se proteger');
  if (d.tensoes?.bateria && d.tensoes.bateria < 2.7) add('av', `Bateria da BIOS fraca (${n(d.tensoes.bateria, 2)} V): hora de trocar`);
  if (d.tensoes?.v33 && (d.tensoes.v33 < 3.13 || d.tensoes.v33 > 3.47)) add('av', `Linha de 3,3 V em ${n(d.tensoes.v33, 2)} V`);
  (d.discos || []).forEach(x => { const k = ruim(x.saude); if (k) add(...k.map((t, i) => i ? `${x.modelo}: ${t}` : t)); });
  if (!m.ok) add('av', `Memórias sem leitura (${m.motivo})`);
  if (!d.fan.rpm.length) add('cr', 'Ventoinha parada'); else if (d.fan.rpm[0] < 1000) add('cr', `Ventoinha a ${n(d.fan.rpm[0])} RPM`);
  if (d.vent?.protecao) add('av', 'Ventoinha no máximo por proteção');
  if (g.nucleos != null && g.nucleos < 40) add('av', `GPU com ${g.nucleos} de 40 núcleos`);
  if (d.kernel?.n) add('cr', `${d.kernel.n} ${d.kernel.n > 1 ? 'erros' : 'erro'} no kernel: ${d.kernel.ultimo}`);
  (d.falhas || []).forEach(f => add('cr', `Serviço ${f} falhou`));
  if (d.ram.livre < 4e8) add('av', `Só ${byt(d.ram.livre)} de RAM livre`);
  (d.discos || []).forEach(x => x.partes.forEach(q => { if (q.usado && q.usado / q.tam > .9) add('av', `${x.modelo} quase cheio`); }));
  return p.sort((a, b) => (b[0] == 'cr') - (a[0] == 'cr'));
}

/* ---------- placa: posicoes reais do desenho da placa, vista de tras ---------- */
const POS = {U27: [5324, 1955], U29: [6295, 1344], U31: [7267, 1344], U33: [8238, 1955], U43: [8238, 4356], U41: [7267, 4966], U39: [6295, 4966], U37: [5324, 4356]};
const X = x => (11994 - x) * .09, Y = y => (5511 - y) * .09;
function placa(d) {
  const m = d.mem, g = d.gpu, cx = X(6781), cy = Y(3155);
  let o = `<rect x="-200" y="6" width="1500" height="484" rx="6" fill="var(--q2)"/>`;
  m.nomes.forEach(k => { const x = X(POS[k][0]), y = Y(POS[k][1]); o += `<path d="M${x} ${y}L${cx + (x - cx) * .5} ${cy + (y - cy) * .4}" stroke="var(--eixo)" stroke-width="9" stroke-linecap="round"/>`; });
  o += `<rect x="${cx - 88}" y="${cy - 72}" width="176" height="144" rx="8" fill="var(--chip)" stroke="var(--eixo)"/>`;
  const tot = g.nucleos ?? 40, acesos = Math.round(tot * (g.uso || 0) / 100);      // medidor do uso total: o driver nao informa nucleo por nucleo
  for (let i = 0; i < 40; i++) {
    const lig = i < tot, x = cx - 77 + (i % 10) * 15.6, y = cy - 60 + (i / 10 | 0) * 15.6;
    o += `<rect x="${x}" y="${y}" width="13.6" height="13.6" rx="3" fill="${lig ? 'var(--s1)' : 'none'}" stroke="${lig ? 'none' : 'var(--eixo)'}" opacity="${lig && i >= acesos ? .22 : 1}"/>`;
  }
  o += `<text x="${cx}" y="${cy + 36}" font-size="27">${n(g.temp)} °C</text><title>Uso total da GPU. Os quadradinhos acesos são um medidor, não núcleos específicos.</title><text class="m" x="${cx}" y="${cy + 58}" font-size="14">${g.nucleos ? g.nucleos + ' núcleos, ' : 'GPU, '}${n(g.uso)}% em uso</text>`;
  m.nomes.forEach((k, i) => {
    const x = X(POS[k][0]), y = Y(POS[k][1]) + (POS[k][1] > 4900 ? 3 : 0), v = m.chips?.[i], c = VAR[nivel(v, 70, 80)];
    o += `<g><title>${k}: ${v == null ? 'sem leitura' : v + ' °C'}</title><rect x="${x - 40}" y="${y - 40}" width="80" height="80" rx="7" fill="${v == null ? 'var(--q)' : `color-mix(in srgb,${c} 34%,var(--chip))`}" stroke="${c}" stroke-width="2.5"/>`
      + `<text x="${x}" y="${y + 11}" font-size="34">${v == null ? '–' : v + '°'}</text><text class="m" x="${x}" y="${y + 31}" font-size="14" style="fill:var(--t)">${k}</text></g>`;
  });
  if (d.vrm) for (const [q, nm, y] of [['gpu', 'GPU', 171], ['cpu', 'CPU', 286]]) {      // na placa real: ao lado do chip, 4 fases da GPU e 2 do processador
    const v = d.vrm[q]?.c, c = VAR[nivel(v, 90, 105)];
    o += `<g><title>VRM ${nm}: ${v == null ? 'sem leitura' : n(v) + ' °C'}</title><rect x="152" y="${y - 46}" width="76" height="92" rx="7" fill="${v == null ? 'var(--q)' : `color-mix(in srgb,${c} 34%,var(--chip))`}" stroke="${c}" stroke-width="2.5"/>`
      + `<text x="190" y="${y + 8}" font-size="32">${v == null ? '–' : n(v) + '°'}</text><text class="m" x="190" y="${y + 30}" font-size="14" style="fill:var(--t)">VRM ${nm}</text></g>`;
  }
  $('#mem-t').textContent = tema == 'foto' ? 'Temperaturas na placa' : d.vrm ? 'Memórias e reguladores' : 'Memórias'; $('#leg-vrm').hidden = !d.vrm;
  $('#placa').setAttribute('viewBox', d.vrm ? '140 -4 570 432' : '228 -4 482 432');
  if (tema == 'foto') fotos(d); else $('#placa').innerHTML = o;
  $('#mem-res').textContent = m.ok ? `Mais quente ${m.quente}, ${m.max} °C. Média ${n(m.media)} °C.` : `Sem leitura: ${m.motivo}`;
}

/* ---------- tema de fotos: as temperaturas em cima do lugar real ---------- */
// O verso foi endireitado para as mesmas coordenadas do desenho. As da frente sao pixels de frente.jpg.
const calor = v => v == null ? 0 : Math.min(.95, Math.max(.12, (v - 35) / 50));
const brilho = (x, y, r, v) => `<circle cx="${x}" cy="${y}" r="${r}" fill="url(#calor)" opacity="${calor(v)}"/>`;
const DEF = '<defs><radialGradient id="calor"><stop offset="0" stop-color="#ff5a14"/><stop offset=".45" stop-color="#ff6a1a" stop-opacity=".75"/><stop offset="1" stop-color="#ff8a2a" stop-opacity="0"/></radialGradient></defs>';
function fotos(d) {
  const m = d.mem, g = d.gpu;
  let o = DEF;
  m.nomes.forEach((k, i) => { o += brilho(X(POS[k][0]), Y(POS[k][1]), 52, m.chips?.[i]); });
  m.nomes.forEach((k, i) => {
    const x = X(POS[k][0]), y = Y(POS[k][1]), v = m.chips?.[i], c = VAR[nivel(v, 70, 80)], gira = [1955, 4356].includes(POS[k][1]) ? 45 : 0;
    o += `<g><title>${k}: ${v == null ? 'sem leitura' : v + ' °C'}</title><rect x="${x - 21.5}" y="${y - 25}" width="43" height="50" rx="2" transform="rotate(${gira} ${x} ${y})" fill="#0008" stroke="${c}" stroke-width="2.2"/>`
      + `<text x="${x}" y="${y + 6}" font-size="22">${v == null ? '–' : v + '°'}</text><text class="m" x="${x}" y="${y + 17}" font-size="8.5">${k}</text></g>`;
  });
  $('#f-verso g').innerHTML = o;
  const p = (d.placa || []).map(x => x.c), pior = p.length ? Math.max(...p) : null;
  // caixa com uma linha grande e outras pequenas; o ponto marca o lugar do sensor
  const caixa = (x, y, w, tit, v, k, linhas = []) => `<rect x="${x}" y="${y}" width="${w}" height="${linhas.length ? 124 + linhas.length * 36 : 116}" rx="12" fill="#000b" stroke="${VAR[k]}" stroke-width="5"/><text class="m" x="${x + w / 2}" y="${y + 34}" font-size="28">${tit}</text><text x="${x + w / 2}" y="${y + 92}" font-size="60">${v}</text>`
    + linhas.map((l, i) => `<text class="m" x="${x + w / 2}" y="${y + 132 + i * 36}" font-size="29">${l}</text>`).join('');
  const gr = v => v == null ? '–' : n(v) + '°';
  const V = d.vrm, vr = !V ? '' : [['gpu', 'VRM da GPU', 310, 190], ['cpu', 'VRM do processador', 505, 392]].map(([q, tit, ys, y]) => brilho(1532, ys, 130, V[q]?.c)
    + `<circle cx="1532" cy="${ys}" r="11" fill="#fff" stroke="#000" stroke-width="4"/>` + caixa(1585, y, 300, tit, gr(V[q]?.c), nivel(V[q]?.c, 90, 105), V.ok ? [`${n(V[q].a)} A, ${n(V[q].w)} W`] : [])).join('');
  $('#f-vrm g').innerHTML = DEF + vr; corta();
  $('#f-frente g').innerHTML = DEF + vr + brilho(1073, 380, 330, g.temp) + brilho(242, 71, 190, d.nvme_c) + brilho(654, 585, 150, pior)
    + caixa(948, 262, 250, 'GPU', gr(g.temp), nivel(g.temp, 75, 85), [`Processador ${gr(d.cpu.temp)}`, `SoC ${gr(g.soc)}  L3 ${gr(g.l3)}`])
    + caixa(152, 16, 180, 'NVMe', gr(d.nvme_c), nivel(d.nvme_c, 65, 75))
    + `<circle cx="654" cy="585" r="11" fill="#fff" stroke="#000" stroke-width="4"/>` + caixa(464, 606, 380, 'Sensores da placa', p.map(gr).join('  ') || '–', nivel(pior, 75, 90))
    + caixa(1560, 640, 300, 'Ventoinha', d.fan.rpm.length ? n(d.fan.rpm[0]) : '0', d.fan.rpm[0] >= 1000 ? 'ok' : 'cr');
}
/* ---------- escolha do tema ---------- */
let tema = 'escuro';
function vista(t, guarda) {
  tema = ['escuro', 'claro', 'foto'].includes(t) ? t : 'escuro';
  document.documentElement.dataset.tema = tema;
  if (guarda) try { localStorage.tema = tema; } catch {}
  document.querySelectorAll('[data-tema-bt]').forEach(b => b.setAttribute('aria-pressed', b.dataset.temaBt == tema));
  $('meta[name=theme-color]').content = tema == 'claro' ? '#f2f2f0' : '#0b0b0b';
  const f = tema == 'foto'; $('#fotos').hidden = !f; $('#placa').style.display = f ? 'none' : '';
  $('#mem-t').textContent = f ? 'Temperaturas na placa' : 'Memórias';
  if (f) for (const [q, a] of [['verso', 'verso'], ['frente', 'frente'], ['vrm', 'frente']]) { const i = $(`#f-${q} image`); if (!i.getAttribute('href')) i.setAttribute('href', a + '.jpg'); }
  if (ult) { placa(ult); desenha(); }
}
// no celular, aproxima a parte da frente que tem sensores
const estreita = matchMedia('(max-width:759px)'), corta = () => {
  const p = !TELA && estreita.matches; $('#f-frente').setAttribute('viewBox', p ? '110 0 1130 800' : '0 0 1900 878');
  $('#f-v').hidden = !p || !ult?.vrm || $('#f-f').hidden;      // os reguladores ficam fora desse recorte: ganham um so deles
  $('#f-leg').textContent = `Frente: chip, NVMe${ult?.vrm && !p ? ', reguladores (VRM)' : ''} e sensores da placa`;
};
estreita.addEventListener('change', corta);
// sem a foto da frente (ela nao vem no projeto), mostra so o verso
$('#f-frente image').addEventListener('error', () => { $('#f-f').hidden = $('#f-v').hidden = true; });
document.querySelectorAll('[data-tema-bt]').forEach(b => b.addEventListener('click', () => vista(b.dataset.temaBt, true)));

/* ---------- blocos ---------- */
const dl = p => p.map(([a, b]) => `<dt>${esc(a)}</dt><dd>${esc(b)}</dd>`).join('');
const barra = (pct, c) => `<div class="medidor" style="--c:${c}"><i style="width:${Math.min(100, Math.max(0, pct))}%"></i></div>`;
function blocos(d) {
  const g = d.gpu, c = d.cpu, p = problemas(d);
  $('#saude').innerHTML = p.length ? p.slice(0, TELA ? 4 : 6).map(([k, t]) => `<span class="p">${IC[k]}<b>${esc(t)}</b></span>`).join('') : `${IC.ok}<b>Tudo certo.</b> Temperaturas, serviços e kernel sem problemas.`;
  $('#ligada').textContent = 'ligada há ' + dur(d.ligada);
  $('#gpu-uso').textContent = n(g.uso);
  $('#gpu-med').firstElementChild.style.width = (g.uso || 0) + '%';
  $('#gpu-dl').innerHTML = dl([['Relógio', `${n(g.mhz)} MHz`], ['Temperatura', `${n(g.temp)} °C`], ['Tensão', `${n(g.mv)} mV`], ['Memória da GPU', byt((g.gtt || 0) + (g.vram || 0))]]);
  $('#cpu-res').textContent = `${n(c.uso)}% em uso, ${n(Math.max(...c.mhz, 0) / 1000, 1)} GHz, ${n(c.temp)} °C`;
  $('#fios').innerHTML = Array.from({length: c.fios.length / 2}, (_, i) => {
    const a = c.fios[2 * i], b = c.fios[2 * i + 1];   // fios irmaos: 0 e 1, 2 e 3...
    return `<div title="Núcleo ${i + 1}: ${n(a)}% e ${n(b)}%"><span><b><i style="height:${a}%"></i></b><b><i style="height:${b}%"></i></b></span>${c.nucleos_c?.[i] != null ? n(c.nucleos_c[i]) + '°' : i + 1}</div>`;
  }).join('');
  const V = d.vrm; $('#vrm').hidden = !V;
  if (V) {
    $('#vrm-in').textContent = V.ok ? `entrada de ${n(V.vin, 2)} V` : 'sem leitura';
    $('#vrm tbody').innerHTML = [['GPU', V.gpu], ['Processador', V.cpu]].map(([a, x]) => `<tr><td>${a}<td>${x ? IC[nivel(x.c, 90, 105)] + n(x.c) + ' °C' : '–'}<td>${x ? n(x.v, 3) + ' V' : '–'}<td>${x ? n(x.a, 1) + ' A' : '–'}<td>${x ? n(x.w, 1) + ' W' : '–'}</tr>`).join('');
  }
  const tn = d.tensoes || {}, tl = [tn.v33 && `Linha de 3,3 V: ${n(tn.v33, 2)} V`, tn.bateria && `Bateria da BIOS: ${n(tn.bateria, 2)} V`].filter(Boolean);
  $('#tens').hidden = !tl.length; $('#tens').textContent = tl.join('. ');
  $('#watts').textContent = n(d.watts);
  $('#wh').textContent = d.wh >= 1000 ? `${n(d.wh / 1000, 2)} kWh desde que ligou` : `${n(d.wh)} Wh desde que ligou`;
  const k = d.custo, rs = v => 'R$ ' + v.toLocaleString('pt-BR', {minimumFractionDigits: 2, maximumFractionDigits: 2});
  $('#custo').hidden = !k;
  if (k) {
    const mes = k.desde.slice(8) == '01' ? 'Este mês' : `Desde ${k.desde.slice(8)}/${k.desde.slice(5, 7)}`;
    $('#custo').title = `Estimativa: 1 kWh a ${rs(k.kwh)}, energia do chip mais ${n(k.extra_w)} W do resto da placa. Hoje: ${n(k.hoje, 2)} kWh.`;
    $('#custo').innerHTML = [[k.extra_w ? 'Na tomada' : 'Chip', n((d.watts || 0) + k.extra_w) + ' W'], ['Hoje', rs(k.hoje * k.kwh)], [mes, rs(k.mes * k.kwh)], ['30 dias assim', k.media_w ? rs(k.media_w * .72 * k.kwh) : '–']].map(([a, b]) => `<div><dt>${esc(a)}</dt><dd>${esc(b)}</dd></div>`).join('');
  }
  $('#rpm').textContent = d.fan.rpm.length ? n(d.fan.rpm[0]) : '0';
  vent(d);
  const T = [['GPU', g.temp, 75, 85], ['Processador', c.temp, 80, 90], ['Memória pior', d.mem.max, 80, 88], ...(d.vrm ? [['VRM da GPU', d.vrm.gpu?.c, 90, 105], ['VRM da CPU', d.vrm.cpu?.c, 90, 105]] : []), ['SoC', g.soc, 80, 90], ['Cache L3', g.l3, 80, 90], ['NVMe', d.nvme_c, 65, 75], ...(d.nvme2_c != null ? [['NVMe 2', d.nvme2_c, 65, 75]] : []), ...(d.placa || []).map(x => [x.nome, x.c, 75, 90])];
  $('#temps').innerHTML = T.map(([a, v, av, cr]) => `<div class="tt" title="Limite ${cr} °C"><span>${esc(a)}</span>${barra(v == null ? 0 : v / cr * 100, VAR[nivel(v, av, cr)])}<b>${v == null ? '–' : n(v) + ' °C'}</b></div>`).join('');

  const nome = {ok: 'ativo', parado: 'desligado', falha: 'falhou', mudando: 'mudando…', ausente: 'não instalado'}, ic = {ok: 'ok', falha: 'cr', mudando: 'av'};
  if (d.servicos) $('#serv').innerHTML = d.servicos.filter(s => s.estado != 'ausente').map(s => `<li title="${esc(s.id)}${s.nota ? ': ' + esc(s.nota) : ''}"><span>${IC[ic[s.estado] || 'off']}${esc(s.nome)}</span><span>${nome[s.estado]}${s.mem ? ', ' + byt(s.mem) : ''}</span></li>`).join('');
  if (d.discos) $('#discos').innerHTML = d.discos.map(x => {
    const u = x.partes.filter(q => q.usado != null && q.ponto != '/boot'), nm = esc(x.modelo) + (x.usb ? ' (USB)' : '');
    const s = x.saude, sd = s ? `<div class="dsk sd"><p class="nota" title="${byt(s.escrito)} gravados na vida toda, ${n(s.reserva)}% de reserva, ${n(s.erros)} erros, ${n(s.bruscos)} desligamentos sem aviso"><span>${IC[ruim(s)?.[0] || 'ok']}${ruim(s) ? 'Atenção' : 'Saúde boa'}, ${n(s.gasto)}% de desgaste</span><span>${n(s.horas)} h de uso</span></p></div>` : '';
    return (u.length ? u.map(q => `<div class="dsk"><p><span>${nm}</span><span>${byt(q.livre)} livres</span></p>${barra(q.usado / q.tam * 100, q.usado / q.tam > .9 ? VAR.av : 'var(--s1)')}<p class="nota"><span>${byt(q.usado)} de ${byt(q.tam)}</span><span>${x.temp != null ? n(x.temp) + ' °C' : ''}</span></p></div>`).join('')
      : `<div class="dsk"><p><span>${nm}</span><span>${byt(x.tam)}, não montado</span></p></div>`) + sd;
  }).join('');
  const r = d.ram, us = r.total - r.livre;
  $('#ram').innerHTML = `<div class="dsk"><p><span>${gib(us)} em uso</span><span>${gib(r.livre)} livres</span></p>${barra(us / r.total * 100, r.livre < 4e8 ? VAR.av : 'var(--s1)')}<p class="nota"><span>de ${gib(r.total)}</span><span>swap ${byt(r.swap)}</span></p></div>`;
  $('#proc tbody').innerHTML = d.topo.slice(0, TELA ? 6 : 7).map(x => `<tr><td>${esc(x.nome)}${x.n > 1 ? ` <span class="nota">×${x.n}</span>` : ''}<td>${n(x.cpu)}%<td>${byt(x.mem)}</tr>`).join('');
  const ia = d.ia || {}, semIA = !ia.ligado && d.servicos?.find(s => s.id == 'bc250-ia.service')?.estado == 'ausente';
  $('#ia').hidden = $('#c-ia h2').hidden = semIA;   // quem nao roda IA na placa nao ve esse bloco
  versao(d); sis(d);
  $('#ia').innerHTML = !ia.ligado ? `<p class="nota">${IC.off}Desligado</p>` : ia.metricas
    ? `<p class="num">${n(ia.ger_s, 1)}<small>tokens/s na última resposta</small></p><p class="nota">${ia.ativos ? 'Respondendo agora.' : 'Esperando pedido.'} ${n(ia.gerados)} tokens desde que ligou.</p>`
    : `<p>${IC.ok}Respondendo</p>`;
  const w = Object.entries(d.rede).filter(([k, v]) => v.rx + v.tx > 0), tot = w.filter(([k]) => !k.startsWith('tail'));
  $('#rede-dl').innerHTML = dl([['Sinal do Wi-Fi', d.wifi != null ? `${d.wifi} dBm, ${d.wifi > -60 ? 'ótimo' : d.wifi > -70 ? 'bom' : 'fraco'}` : 'sem Wi-Fi'],
    ['Desde que ligou', tot.map(([k, v]) => `${byt(v.rx)} ↓ ${byt(v.tx)} ↑`).join(' ') || '–'],
    ['Tailscale', d.ts?.estado == 'Running' ? `${d.ts.online} de ${d.ts.total} aparelhos` : 'desconectado']]);
  if (d.partidas) $('#partidas-t').hidden = !d.partidas.length;
  if (d.partidas) $('#partidas').innerHTML = d.partidas.slice(0, TELA ? 1 : 4).map(x => `<li title="${esc(x.texto)}"><span>${esc(x.quando.slice(8, 10) + '/' + x.quando.slice(5, 7) + ' ' + x.quando.slice(11, 16))}</span><span>${IC[x.ok ? (x.nucleos == 40 ? 'ok' : 'av') : 'av']}${x.ok ? x.nucleos + ' núcleos' : 'tentativa reprovada'}</span></li>`).join('') || '<li class="nota">Sem registro</li>';
}

/* ---------- ventoinha ---------- */
let mexendo = false, aplicando = false;
const est = p => Math.round((1650 + (p - 50) * 28) / 50) * 50;
const mostraPct = () => { $('#pct-txt').textContent = `${$('#pct').value}%, cerca de ${n(est(+$('#pct').value))} RPM`; };
function vent(d) {
  const v = d.vent || {};
  $('#modo').textContent = !v.disponivel ? 'Automático da placa' : v.protecao ? 'No máximo: esquentou' : v.pct != null ? `Manual, ${v.pct}%` : 'Automático da placa';
  $('#vent').hidden = false;
  const pode = d.controle && v.disponivel;
  for (const e of ['#pct', '#aplicar']) $(e).disabled = !pode || aplicando;
  $('#auto').disabled = !pode || aplicando || v.pct == null;
  if (!mexendo && !aplicando && v.pct != null) $('#pct').value = v.pct;
  mostraPct();
  if (!aplicando) $('#vent-msg').textContent = !d.controle ? 'Este aparelho só pode olhar.' : !v.disponivel ? `Indisponível: ${v.motivo || 'sem resposta'}.` : v.erro || '';
}
async function manda(pct) {
  aplicando = true; $('#vent-msg').textContent = pct == null ? 'Voltando ao automático…' : `Aplicando ${pct}%…`; $('#aplicar').disabled = $('#auto').disabled = true;
  try {
    const r = await fetch('/api/ventoinha', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Painel': '1'}, body: JSON.stringify({pct})}), j = await r.json();
    if (ult) ult.vent = {...j};
    if (!r.ok) ult.vent = {...ult.vent, ...j, erro: j.erro || j.motivo || 'Não deu certo.'};
  } catch { if (ult) ult.vent = {...ult.vent, erro: 'Sem resposta da placa. Tente de novo.'}; }
  aplicando = mexendo = false; if (ult) vent(ult);
}
$('#pct').addEventListener('input', () => { mexendo = true; mostraPct(); });
$('#vent').addEventListener('submit', e => { e.preventDefault(); manda(+$('#pct').value); });
$('#auto').addEventListener('click', () => manda(null));

/* ---------- versao e atualizacao ---------- */
let pedindo = false;
function versao(d) {
  const nv = d.atualizacao?.estado == 'disponivel';
  $('#abre-ctl').textContent = nv ? `Versão ${d.atualizacao.nova} disponível` : 'Controles';
  const a = d.atualizacao || {}, ocupado = pedindo || a.pedido || ['procurando', 'instalando'].includes(a.estado), nova = a.nova && a.nova != d.versao && a.estado != 'em-dia';
  $('#ver').textContent = d.versao || '';
  $('#ver-auto').checked = !!a.auto;
  $('#ver-auto').disabled = $('#ver-bt').disabled = !d.controle || !a.instalado || ocupado;
  $('#ver-bt').textContent = nova ? `Instalar a ${a.nova}` : 'Procurar atualização'; $('#ver-bt').dataset.acao = nova ? 'instalar' : 'verificar';
  $('#ver-msg').textContent = a.estado == 'instalando' ? `Instalando a ${a.nova}. O painel volta sozinho.` : ocupado ? 'Procurando…' : a.texto || (a.estado == 'disponivel' ? `A versão ${a.nova} está pronta para instalar.`
    : a.estado == 'em-dia' ? `Você tem a versão mais nova. Conferido em ${new Date(a.quando * 1000).toLocaleString('pt-BR', {dateStyle: 'short', timeStyle: 'short'})}.` : a.auto ? 'Procura versão nova uma vez por dia.' : 'Atualização automática desligada.');
}
async function pede(acao) {
  pedindo = true; if (ult) versao(ult);
  try {
    const r = await fetch('/api/atualizacao', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Painel': '1'}, body: JSON.stringify({acao})}), j = await r.json();
    if (ult) ult.atualizacao = r.ok ? j : {...ult.atualizacao, texto: j.erro};
  } catch { if (ult) ult.atualizacao = {...ult.atualizacao, texto: 'Sem resposta da placa. Tente de novo.'}; }
  pedindo = false; if (ult) versao(ult);
}
$('#ver-bt').addEventListener('click', e => pede(e.target.dataset.acao));
$('#ver-auto').addEventListener('change', e => pede(e.target.checked ? 'ligar' : 'desligar'));

/* ---------- sistema: atualizar o Linux, reiniciar e desligar ---------- */
let ordem = false, aviso = '', saindo = null;   // saindo: pedi para reiniciar ou desligar, entao perder o contato e esperado
const pl = (q, um, varios) => `${n(q)} ${q == 1 ? um : varios}`;
function sis(d) {
  const s = d.sistema || {}, oc = ordem || s.ocupado, ha = s.n > 0 && s.estado != 'pronto', pode = d.manda && s.instalado;
  saindo = ['reiniciando', 'desligando'].includes(s.estado) ? s.estado : null;
  $('#sis-bt').hidden = !s.pacman; $('#sis-lista').hidden = !ha || !pode;
  for (const e of ['#sis-bt', '#sis-rei', '#sis-des']) $(e).disabled = !pode || oc;
  $('#sis-bt').textContent = ha ? `Atualizar ${pl(s.n, 'pacote', 'pacotes')}` : 'Procurar atualizações'; $('#sis-bt').dataset.acao = ha ? 'atualizar' : 'verificar';
  $('#sis-rei').classList.toggle('leve', !s.reiniciar);
  $('#sis-msg').textContent = aviso || (!d.manda ? 'Atualizar, reiniciar e desligar: só pelo monitor da placa ou pelo Tailscale do dono.' : !s.instalado ? 'Serviço não instalado.'
    : s.texto || (ordem || s.pedido ? 'Enviando o pedido…' : ha ? `${pl(s.n, 'atualização disponível', 'atualizações disponíveis')}${s.delicados ? `, ${pl(s.delicados, 'mexe', 'mexem')} na partida ou na GPU` : ''}.`
    : s.estado == 'em-dia' ? `Linux em dia. Conferido em ${new Date(s.quando * 1000).toLocaleString('pt-BR', {dateStyle: 'short', timeStyle: 'short'})}.` : 'Nada procurado desde que a placa ligou.'))
    + (d.manda && !oc && s.risco && s.estado != 'erro' ? ' A última instalação deu erro: não reinicie antes de alguém conferir.' : d.manda && !oc && s.reiniciar && s.estado != 'pronto' ? ' Falta reiniciar para concluir a última atualização.' : '');
}
const diz = t => { aviso = t; setTimeout(() => { aviso = ''; }, 15000); };
async function manda2(acao, mais) {
  ordem = true; aviso = ''; if (ult) sis(ult);
  try {
    const r = await fetch('/api/sistema', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Painel': '1'}, body: JSON.stringify({acao, ...mais})}), j = await r.json();
    if (r.ok) { if (ult) ult.sistema = j; } else diz(j.erro);
  } catch { diz('Sem resposta da placa. Tente de novo.'); }
  ordem = false; if (ult) sis(ult);
}
let aceito = null;
function confirma(titulo, texto, botao, faz) { $('#conf-t').textContent = titulo; $('#conf-p').textContent = texto; $('#conf-sim').textContent = botao; aceito = faz; $('#conf').showModal(); }
$('#conf-nao').addEventListener('click', () => $('#conf').close());
$('#conf').addEventListener('close', () => { aceito = null; });
$('#conf-sim').addEventListener('click', () => { const f = aceito; $('#conf').close(); f?.(); });
$('#sis-bt').addEventListener('click', e => {
  if (e.target.dataset.acao != 'atualizar') return manda2('verificar');
  const s = ult.sistema;
  confirma(`Atualizar ${pl(s.n, 'pacote', 'pacotes')}?`, (s.delicados ? 'Há pacotes que mexem na partida ou na GPU. Se a placa não voltar depois de reiniciar, alguém precisa estar perto dela para escolher outro kernel ou uma cópia do sistema na partida. ' : '')
    + 'Pode levar vários minutos. Não desligue a placa durante a instalação. Ela não reinicia sozinha: você escolhe a hora.', 'Atualizar agora', () => manda2('atualizar'));
});
const risco = () => ult.sistema.risco ? 'ATENÇÃO: a última atualização deu erro e a placa pode não voltar. ' : '';
$('#sis-rei').addEventListener('click', () => confirma('Reiniciar a placa?', risco() + 'O painel e tudo o que estiver rodando param e voltam em cerca de 2 minutos.', 'Reiniciar', () => manda2('reiniciar', {mesmo_assim: !!ult.sistema.risco})));
$('#sis-des').addEventListener('click', () => confirma('Desligar a placa?', risco() + 'Não dá para ligar de novo pelo painel: alguém precisa ligar a placa no local.', 'Desligar', () => manda2('desligar', {mesmo_assim: !!ult.sistema.risco})));
$('#sis-lista').addEventListener('click', async () => {
  try {
    const j = await fetch('/api/sistema').then(r => r.json());
    $('#pac ul').innerHTML = [...j.pacotes].sort((a, b) => b[3] - a[3]).map(([nm, a, b, k]) => `<li><span>${k ? IC.av : ''}${esc(nm)}</span><span>${esc(a)} → ${esc(b)}</span></li>`).join('');
    $('#pac').showModal();
  } catch {}
});
$('#fecha-pac').addEventListener('click', () => $('#pac').close());

/* ---------- graficos ---------- */
let curto = [], longo = [], ult = null, per = TELA ? 3600 : 600, foco = null;
try { per = TELA ? per : +localStorage.per || per; } catch {}
const G = [
  {id: 'g-temp', t: 'Temperaturas', f: v => n(v) + ' °C', eixo: v => n(v) + '°', min: 20, s: [[1, 'GPU', 1], [3, 'Memória pior', 2], [2, 'Processador', 3], [4, 'NVMe', 4], [15, 'VRM pior', 5]]},
  {id: 'g-uso', t: 'Processamento', f: v => n(v) + '%', max: 100, s: [[7, 'GPU', 1], [9, 'RAM', 2], [8, 'Processador', 3]]},
  {id: 'g-watts', t: 'Consumo do chip', f: v => n(v) + ' W', s: [[6, 'Consumo', 1]], area: 1},
  {id: 'g-rede', t: 'Rede', f: v => byt(v) + '/s', b: 1, s: [[11, 'Baixando', 1], [12, 'Enviando', 2]]},
  {id: 'g-disco', t: 'Discos', f: v => byt(v) + '/s', b: 1, s: [[13, 'Lendo', 1], [14, 'Gravando', 2]]}];
for (const g of G) {
  $('#' + g.id).innerHTML = `<h2>${g.t}</h2><ul class="legenda"></ul><svg role="img" aria-label="${g.t} ao longo do tempo"></svg>`;
  g.svg = $(`#${g.id} svg`); g.leg = $(`#${g.id} .legenda`);
}
function dados() {
  const fim = ult?.t || Date.now() / 1000, ini = fim - per, longa = per > 3600;
  let d = longa ? longo.concat(curto.filter(x => !longo.length || x[0] > longo.at(-1)[0] + 30)) : curto;
  d = d.filter(x => x[0] >= ini);
  const passo = Math.max(longa ? 120 : 2, per / 360), r = [];
  let bal = [], k = null;
  const fecha = () => { if (bal.length) r.push([bal.at(-1)[0], ...Array.from({length: 15}, (_, i) => { const v = bal.map(x => x[i + 1]).filter(x => x != null); return v.length ? v.reduce((a, b) => a + b) / v.length : null; })]); bal = []; };
  for (const x of d) { const q = Math.floor(x[0] / passo); if (q !== k) { fecha(); k = q; } bal.push(x); }
  fecha();
  return {d: r, ini, fim, passo: Math.max(passo, longa ? 60 : 2)};
}
function escala(mx, b) {
  if (b) { mx = Math.max(mx, 1e4); const e = 1000 ** Math.floor(Math.log10(mx) / 3), v = mx / e, t = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000].find(x => x >= v) * e; return [t, t / 2]; }
  const p = [5, 10, 20, 25, 50].find(x => mx / x <= 4) || 100; return [Math.ceil(mx / p) * p, p];
}
let D = {d: []};
function desenha() {
  D = dados();
  for (const g of G) {
    const w = g.svg.clientWidth, h = g.svg.clientHeight; if (!w || !h) continue;
    const E = g.b ? 66 : 42, B = 20, W = w - E - 8, H = h - B - 8, mn = g.min || 0;
    const mx0 = Math.max(mn + 10, ...g.s.flatMap(s => D.d.map(x => x[s[0]] ?? 0)));
    const [mx, st] = g.max ? [g.max, 50] : escala(mx0 * 1.02, g.b);
    g.px = t => E + (t - D.ini) / per * W; const py = v => 8 + H - (Math.max(v, mn) - mn) / (mx - mn) * H;
    let o = '';
    for (let v = g.min ? Math.ceil(mn / st) * st : 0; v <= mx + 1e-9; v += st) o += `<path d="M${E} ${py(v)}H${w - 8}" stroke="var(--${v == mn ? 'eixo' : 'linha'})"/><text x="${E - 7}" y="${py(v) + 4}" text-anchor="end">${v == 0 && g.b ? '0' : (g.eixo || g.f)(v)}</text>`;
    [0, .5, 1].forEach(f => { o += `<text x="${E + W * f}" y="${h - 4}" text-anchor="${f ? f == 1 ? 'end' : 'middle' : 'start'}">${hora(D.ini + per * f)}</text>`; });
    for (const [i, , c] of g.s) {
      let p = '', ant = null, x0 = null, x1;
      const fechaArea = () => { if (g.area && x0 != null) o += `<path d="${p}L${x1} ${py(mn)}L${x0} ${py(mn)}Z" fill="var(--s${c})" opacity=".12"/>`; };
      for (const x of D.d) {
        if (x[i] == null) { ant = null; continue; }
        const a = g.px(x[0]).toFixed(1), b = py(Math.min(x[i], mx)).toFixed(1), novo = ant == null || x[0] - ant > D.passo * 3.5;
        if (novo && !g.area) p += `M${a} ${b}`; else if (novo) { fechaArea(); g.p0 = (g.p0 || '') + p; p = `M${a} ${b}`; x0 = a; } else p += `L${a} ${b}`;
        ant = x[0]; x1 = a;
      }
      fechaArea(); o += `<path d="${(g.p0 || '') + p}" fill="none" stroke="var(--s${c})" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`; g.p0 = '';
    }
    if (foco != null && D.d[foco]) { const x = g.px(D.d[foco][0]); o += `<path d="M${x} 8V${8 + H}" stroke="var(--t2)"/>` + g.s.map(([i, , c]) => D.d[foco][i] == null ? '' : `<circle cx="${x}" cy="${py(Math.min(D.d[foco][i], mx))}" r="4.5" fill="var(--s${c})" stroke="var(--q)" stroke-width="2"/>`).join(''); }
    g.svg.innerHTML = o;
    g.leg.innerHTML = g.s.map(([i, nm, c]) => `<li>${g.s.length > 1 ? `<i class="k" style="--c:var(--s${c})"></i>${nm}` : 'Agora'}<b>${ult?.linha[i] == null ? '–' : g.f(ult.linha[i])}</b></li>`).join('');
  }
}
for (const g of G) {
  const some = () => { foco = null; $('#dica').hidden = true; desenha(); };
  g.svg.addEventListener('pointermove', e => {
    if (!D.d.length || !g.px) return;
    const x = e.clientX - g.svg.getBoundingClientRect().left;
    foco = D.d.reduce((m, r, i) => Math.abs(g.px(r[0]) - x) < Math.abs(g.px(D.d[m][0]) - x) ? i : m, 0);
    const r = D.d[foco], t = $('#dica'); desenha();
    t.innerHTML = `<div>${hora(r[0], per < 7200)}</div>` + g.s.map(([i, nm, c]) => `<div><i class="k" style="--c:var(--s${c})"></i>${nm}<b>${r[i] == null ? '–' : g.f(r[i])}</b></div>`).join('');
    t.hidden = false;
    t.style.left = Math.min(innerWidth - t.offsetWidth - 8, Math.max(8, e.clientX + 14)) + 'px'; t.style.top = Math.max(8, e.clientY - t.offsetHeight - 14) + 'px';
  });
  g.svg.addEventListener('pointerleave', some); g.svg.addEventListener('pointercancel', some);
}
function periodo(p) { per = p; try { localStorage.per = p; } catch {} document.querySelectorAll('[data-p]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.p == per)); foco = null; desenha(); }
document.querySelectorAll('[data-p]').forEach(b => b.addEventListener('click', () => periodo(+b.dataset.p)));
$('#ver-tab').addEventListener('click', () => {
  const cols = G.flatMap(g => g.s.map(s => [s[0], (g.s.length > 1 ? s[1] : g.t) + (g.id == 'g-uso' ? ' (uso)' : g.id == 'g-temp' ? ' (temp.)' : ''), g.f])), salto = Math.ceil(D.d.length / 120);
  $('#tab table').innerHTML = `<thead><tr><th>Hora${cols.map(c => `<th>${c[1]}`).join('')}</tr></thead><tbody>` + D.d.filter((_, i) => (D.d.length - 1 - i) % salto == 0).reverse().map(r => `<tr><td>${hora(r[0], 1)}${cols.map(c => `<td>${r[c[0]] == null ? '–' : c[2](r[c[0]])}`).join('')}</tr>`).join('') + '</tbody>';
  $('#tab').showModal();
});
$('#fecha').addEventListener('click', () => $('#tab').close());
const tamanho = new ResizeObserver(desenha); tamanho.observe($('main')); G.forEach(g => tamanho.observe(g.svg));

/* ---------- monitor da placa: ponteiro e janela de controles ---------- */
if (TELA) {
  const h = document.documentElement, ctl = $('#ctl'); let t1, t2;
  // com o mouse parado some o ponteiro (5 s) e fecha a janela esquecida aberta (2 min)
  const mexeu = () => { h.classList.remove('parado'); clearTimeout(t1); clearTimeout(t2); t1 = setTimeout(() => h.classList.add('parado'), 5000); t2 = setTimeout(() => document.querySelectorAll('dialog[open]').forEach(x => x.close()), 120000); };
  ['pointermove', 'pointerdown', 'keydown'].forEach(e => addEventListener(e, mexeu, {passive: true})); h.classList.add('parado');
  ctl.append($('#vent'), $('#faixa'), $('#c-tema'), $('#c-sis'), $('#c-ver'));
  $('#abre-ctl').hidden = false;
  $('#abre-ctl').addEventListener('click', () => { ctl.showModal(); mexeu(); });
  $('#fecha-ctl').addEventListener('click', () => ctl.close());
}

/* ---------- atalhos para outros programas da placa ---------- */
fetch('/api/atalhos').then(r => r.json()).then(l => {
  $('#atalhos').hidden = !l.length;
  $('#atalhos').replaceChildren(...l.map(x => {
    const a = document.createElement('a'); a.href = x.url; a.title = 'Abrir ' + x.nome; if (!TELA) { a.target = '_blank'; a.rel = 'noopener'; }
    if (x.icone) { const i = new Image(); i.src = x.icone; i.alt = ''; a.append(i); }
    a.append(x.nome); return a;
  }));
}).catch(() => {});

/* ---------- dados ao vivo ---------- */
let visto = 0;
function chegou(d) {
  if (!d.gpu) return;
  ult = d; visto = Date.now(); document.body.classList.remove('velho');
  if (!curto.length || d.linha[0] > curto.at(-1)[0]) { curto.push(d.linha); if (curto.length > 1800) curto.shift(); }
  if (document.hidden) return;
  placa(d); blocos(d); if (foco == null) desenha();
}
async function historico() {
  try {
    const [a, b] = await Promise.all(['curto', 'longo'].map(q => fetch('/api/historico?' + q).then(r => r.json())));
    curto = a.linhas; longo = b.linhas; desenha();
  } catch {}
}
let fonte;
function liga() {
  fonte?.close(); historico();
  fonte = new EventSource('/api/fluxo');
  fonte.onmessage = e => chegou(JSON.parse(e.data));
}
setInterval(() => {
  $('#hora').textContent = new Date().toLocaleTimeString('pt-BR', TELA ? {hour: '2-digit', minute: '2-digit'} : {});
  if (Date.now() - visto > 10000 && visto) { document.body.classList.add('velho'); $('#saude').innerHTML = saindo && Date.now() - visto < 300000 ? `${IC.off}<b>${saindo == 'desligando' ? 'Placa desligada.' : 'Reiniciando.'}</b> ${saindo == 'desligando' ? 'Para voltar, ligue no local.' : 'O painel volta sozinho em cerca de 2 minutos.'}` : `${IC.cr}<b>Sem contato com a placa</b> desde ${hora(visto / 1000, 1)}. Tentando de novo…`; if ((Date.now() - visto) % 12000 < 1000 && fonte.readyState == 2) liga(); }
}, 1000);
document.addEventListener('visibilitychange', () => { if (!document.hidden) liga(); });
setInterval(historico, 3600e3);
let guardado; try { guardado = localStorage.tema; } catch {}
vista(new URLSearchParams(location.search).get('tema') || guardado);
periodo(per); liga();
}
