const $ = (id) => document.getElementById(id);
const state = { mode: 'live', eventSource: null, sessionId: null, rows: [], lastBySensor: new Map(), anomalies: 0, toastTimer: null };
const colors = { temp: '#e5a44a', soil: '#5a9a61', air: '#65a8d0', rain: '#7aadd1' };
const terrain = { width: 100, length: 80, shape: 'rectangular', vertices: [], positions: [], placement: 'auto', action: 'view' };

function showToast(text) {
  const toast = $('toast'); toast.textContent = text; toast.classList.add('show');
  clearTimeout(state.toastTimer); state.toastTimer = setTimeout(() => toast.classList.remove('show'), 3200);
}
function setConnection(active, text) {
  $('connectionDot').classList.toggle('on', active); $('connectionText').textContent = text;
}
function config() {
  const width = Number($('terrainWidth').value), length = Number($('terrainLength').value);
  if (!(width >= 10 && width <= 5000 && length >= 10 && length <= 5000)) throw new Error('El ancho y el largo deben estar entre 10 y 5000 metros.');
  if (terrain.shape === 'poligonal' && terrain.vertices.length < 3) throw new Error('Dibuja el polígono y termina con el botón «Terminar polígono».');
  if (terrain.placement === 'manual' && !terrain.positions.length) throw new Error('Coloca al menos un sensor sobre el terreno.');
  return {
    days: Number($('days').value), interval_minutes: Number($('interval').value),
    sensors: Number($('sensors').value), altitude_m: Number($('altitude').value),
    shade_pct: Number($('shade').value), soil_capacity_pct: 55,
    scenario: $('scenario').value, seed: Number($('seed').value), start: $('start').value || new Date().toISOString().slice(0, 16),
    terrain_shape: terrain.shape, terrain_width_m: width, terrain_length_m: length,
    terrain_vertices: terrain.shape === 'poligonal' ? terrain.vertices : [], sensor_positions: terrain.positions
  };
}
function updateLabels() {
  $('daysOut').textContent = `${Number($('days').value).toLocaleString('es-CO')} días`;
  $('sensorsOut').textContent = `${terrain.placement === 'manual' ? terrain.positions.length : $('sensors').value} sensores`;
  $('altitudeOut').textContent = `${$('altitude').value} m`;
  $('shadeOut').textContent = `${$('shade').value}%`;
}
// A fresh scenario starts at the current local time unless the user changes it.
if ($('start').value === '2026-01-15T06:00') $('start').value = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
['days', 'sensors', 'altitude', 'shade'].forEach(id => $(id).addEventListener('input', updateLabels));

function terrainPolygon() { return terrain.shape === 'poligonal' ? terrain.vertices : [[0,0],[terrain.width,0],[terrain.width,terrain.length],[0,terrain.length]]; }
function pointInside(point, polygon) {
  let inside=false;
  for(let i=0,j=polygon.length-1;i<polygon.length;j=i++) { const a=polygon[i],b=polygon[j]; if(((a[1]>point[1])!==(b[1]>point[1]))&&(point[0]<(b[0]-a[0])*(point[1]-a[1])/((b[1]-a[1])||1e-12)+a[0])) inside=!inside; }
  return inside;
}
function updateMapCount(){ $('mapSensorCount').textContent=`${terrain.positions.length} sensores ${terrain.placement==='manual'?'manuales':'automáticos'}`;$('sensorsOut').textContent=`${terrain.placement==='manual'?terrain.positions.length:$('sensors').value} sensores`; }
function autoPlace() {
  const polygon=terrainPolygon(); if(polygon.length<3) return;
  const count=Number($('sensors').value), candidates=[], grid=35;
  for(let ix=0;ix<grid;ix++) for(let iy=0;iy<grid;iy++){const p=[(ix+.5)*terrain.width/grid,(iy+.5)*terrain.length/grid];if(pointInside(p,polygon))candidates.push(p);}
  if(candidates.length<count){showToast('El terreno no tiene espacio suficiente para distribuir tantos sensores.');return;}
  let seed=(Number($('seed').value)||42)>>>0; const random=()=>{seed=(1664525*seed+1013904223)>>>0;return seed/4294967296;};
  const selected=[candidates.splice(Math.floor(random()*candidates.length),1)[0]];
  while(selected.length<count){let best=0,bestD=-1;for(let i=0;i<candidates.length;i++){const p=candidates[i];let minD=Infinity;for(const q of selected)minD=Math.min(minD,(p[0]-q[0])**2+(p[1]-q[1])**2);if(minD>bestD){best=i;bestD=minD;}}selected.push(candidates.splice(best,1)[0]);}
  terrain.positions=selected;terrain.placement='auto';terrain.action='view';$('mapWrap').classList.remove('drawing');$('mapHint').textContent=`Distribución automática · ${count} sensores espaciados por el terreno`;$('mapBadge').textContent='Distribución automática';updateMapCount();drawTerrain();
}
function drawTerrain() {
  const canvas=$('terrainCanvas'),rect=canvas.getBoundingClientRect(),dpr=window.devicePixelRatio||1;if(!rect.width||!rect.height)return;
  canvas.width=rect.width*dpr;canvas.height=rect.height*dpr;const ctx=canvas.getContext('2d');ctx.scale(dpr,dpr);
  const w=rect.width,h=rect.height,pad=28,s=Math.min((w-2*pad)/terrain.width,(h-2*pad)/terrain.length),plotW=terrain.width*s,plotH=terrain.length*s,left=(w-plotW)/2,top=(h-plotH)/2,polygon=terrainPolygon();
  ctx.clearRect(0,0,w,h);ctx.fillStyle='#f8faf6';ctx.fillRect(0,0,w,h);
  // Show the full coordinate work area, especially before the first polygon vertex is placed.
  ctx.fillStyle=terrain.action==='draw'?'#f0f6ed':'#f4f8f2';ctx.fillRect(left,top,plotW,plotH);
  ctx.save();ctx.beginPath();ctx.rect(left,top,plotW,plotH);ctx.clip();
  const gridX=Math.max(1,Math.ceil(terrain.width/10)),gridY=Math.max(1,Math.ceil(terrain.length/10));ctx.strokeStyle='#dfe9dc';ctx.lineWidth=1;ctx.setLineDash([]);
  for(let i=1;i<gridX;i++){const x=left+plotW*i/gridX;ctx.beginPath();ctx.moveTo(x,top);ctx.lineTo(x,top+plotH);ctx.stroke();}
  for(let i=1;i<gridY;i++){const y=top+plotH*i/gridY;ctx.beginPath();ctx.moveTo(left,y);ctx.lineTo(left+plotW,y);ctx.stroke();}ctx.restore();
  ctx.strokeStyle=terrain.action==='draw'?'#648d65':'#91b18f';ctx.lineWidth=terrain.action==='draw'?2:1.5;ctx.setLineDash(terrain.action==='draw'?[6,4]:[]);ctx.strokeRect(left,top,plotW,plotH);ctx.setLineDash([]);
  ctx.fillStyle='#eaf2e7';ctx.strokeStyle='#75a075';ctx.lineWidth=2;ctx.beginPath();polygon.forEach((p,i)=>{const x=left+p[0]*s,y=top+plotH-p[1]*s;i?ctx.lineTo(x,y):ctx.moveTo(x,y)});if(terrain.shape!=='poligonal'||terrain.action!=='draw')ctx.closePath();if(terrain.shape!=='poligonal'||terrain.action!=='draw')ctx.fill();ctx.stroke();
  ctx.save();ctx.beginPath();polygon.forEach((p,i)=>{const x=left+p[0]*s,y=top+plotH-p[1]*s;i?ctx.lineTo(x,y):ctx.moveTo(x,y)});if(terrain.shape!=='poligonal'||terrain.action!=='draw')ctx.closePath();ctx.clip();
  const zones=Math.min(4,terrain.placement==='manual'?Math.max(1,terrain.positions.length):Number($('sensors').value));for(let z=0;z<zones;z++){ctx.fillStyle=z%2?'#e7efe3':'#f0f5ed';ctx.fillRect(left+plotW*z/zones,top,plotW/zones,plotH);ctx.fillStyle='#96ad95';ctx.font='9px DM Sans';ctx.fillText(`Zona ${z+1}`,left+plotW*(z+.5)/zones-14,top+13);}ctx.restore();
  ctx.strokeStyle='#91b18f';ctx.lineWidth=1.5;ctx.beginPath();polygon.forEach((p,i)=>{const x=left+p[0]*s,y=top+plotH-p[1]*s;i?ctx.lineTo(x,y):ctx.moveTo(x,y)});if(terrain.shape!=='poligonal'||terrain.action!=='draw')ctx.closePath();ctx.stroke();
  terrain.vertices.forEach(p=>{if(terrain.shape==='poligonal'){ctx.fillStyle='#567c55';ctx.beginPath();ctx.arc(left+p[0]*s,top+plotH-p[1]*s,3,0,2*Math.PI);ctx.fill();}});
  terrain.positions.forEach((p,i)=>{const x=left+p[0]*s,y=top+plotH-p[1]*s;ctx.fillStyle='#33704a';ctx.beginPath();ctx.arc(x,y,5,0,2*Math.PI);ctx.fill();ctx.strokeStyle='white';ctx.lineWidth=1.5;ctx.stroke();ctx.fillStyle='#34583c';ctx.font='8px DM Sans';ctx.fillText(`S${String(i+1).padStart(2,'0')}`,x+6,y-5);});
  ctx.fillStyle='#758477';ctx.font='10px DM Sans';ctx.fillText('0 m',left,top+plotH+17);ctx.fillText(`${terrain.width} m`,left+plotW-38,top+plotH+17);ctx.fillText(`${terrain.length} m`,left-27,top+9);ctx.fillText('ÁREA DE DIBUJO',left+7,top+15);
}
function canvasPoint(event){const rect=$('terrainCanvas').getBoundingClientRect(),pad=28,s=Math.min((rect.width-2*pad)/terrain.width,(rect.height-2*pad)/terrain.length),plotW=terrain.width*s,plotH=terrain.length*s,left=(rect.width-plotW)/2,top=(rect.height-plotH)/2;return [(event.clientX-rect.left-left)/s,terrain.length-(event.clientY-rect.top-top)/s];}
$('terrainCanvas').addEventListener('click',event=>{const p=canvasPoint(event);if(p[0]<0||p[1]<0||p[0]>terrain.width||p[1]>terrain.length)return;if(terrain.action==='draw'){terrain.vertices.push(p);drawTerrain();$('mapHint').textContent=`Vértice ${terrain.vertices.length} · marca al menos tres y termina el polígono`;return;}if(terrain.action==='manual'){if(terrain.shape==='poligonal'&&!pointInside(p,terrain.vertices)){showToast('Coloca el sensor dentro del polígono del cafetal.');return;}if(terrain.positions.length>=100){showToast('El máximo es 100 sensores.');return;}terrain.positions.push(p);terrain.placement='manual';updateMapCount();drawTerrain();}});
$('terrainWidth').addEventListener('change',()=>{terrain.width=Number($('terrainWidth').value)||100;if(terrain.shape==='rectangular')autoPlace();else drawTerrain();});
$('terrainLength').addEventListener('change',()=>{terrain.length=Number($('terrainLength').value)||80;if(terrain.shape==='rectangular')autoPlace();else drawTerrain();});
$('terrainShape').addEventListener('change',()=>{terrain.shape=$('terrainShape').value;terrain.vertices=[];terrain.positions=[];terrain.placement='auto';terrain.action='view';$('mapWrap').classList.remove('drawing');if(terrain.shape==='rectangular')autoPlace();else{$('mapBadge').textContent='Polígono sin definir';$('mapHint').textContent='Pulsa «Dibujar polígono» y marca sus vértices';updateMapCount();drawTerrain();}});
$('drawPolygonBtn').addEventListener('click',()=>{if(terrain.action==='draw'&&terrain.vertices.length>=3){terrain.action='view';terrain.shape='poligonal';$('terrainShape').value='poligonal';$('drawPolygonBtn').textContent='Editar polígono';$('mapBadge').textContent='Terreno poligonal';$('mapWrap').classList.remove('drawing');autoPlace();}else{terrain.shape='poligonal';$('terrainShape').value='poligonal';terrain.vertices=[];terrain.positions=[];terrain.action='draw';$('mapWrap').classList.add('drawing');$('drawPolygonBtn').textContent='Terminar polígono';$('mapBadge').textContent='Dibujando terreno';$('mapHint').textContent='Haz clic dentro del marco para marcar vértices; mínimo tres';updateMapCount();drawTerrain();}});
$('manualSensorsBtn').addEventListener('click',()=>{if(terrain.shape==='poligonal'&&terrain.vertices.length<3){showToast('Primero dibuja el polígono del terreno.');return;}terrain.positions=[];terrain.placement='manual';terrain.action='manual';$('mapBadge').textContent='Colocación manual';$('mapHint').textContent='Haz clic dentro del terreno para colocar sensores';updateMapCount();drawTerrain();});
$('undoMapBtn').addEventListener('click',()=>{if(terrain.action==='draw')terrain.vertices.pop();else if(terrain.action==='manual')terrain.positions.pop();updateMapCount();drawTerrain();});
$('autoSensorsBtn').addEventListener('click',()=>{terrain.action='view';if(terrain.shape==='poligonal'&&terrain.vertices.length<3){showToast('Primero dibuja y termina el polígono.');return;}autoPlace();});
$('sensors').addEventListener('input',()=>{if(terrain.placement==='auto')autoPlace();});window.addEventListener('resize',drawTerrain);

function setMode(mode) {
  if (state.sessionId && mode !== state.mode) stopLive();
  state.mode = mode;
  document.querySelectorAll('[data-mode]').forEach(el => el.classList.toggle('active', el.dataset.mode === mode));
  const live = mode === 'live';
  $('chartTitle').textContent = live ? 'Lecturas en tiempo real' : 'Vista de datos generados';
  $('liveTag').style.display = live ? 'flex' : 'none';
  $('primaryBtn').innerHTML = live ? '▶ &nbsp;Iniciar simulación' : '✦ &nbsp;Generar JSON';
  $('chartRange').textContent = live ? 'Se mostrarán las lecturas más recientes' : 'Se descargará un archivo con el periodo configurado';
}
document.querySelectorAll('[data-mode]').forEach(el => el.addEventListener('click', () => setMode(el.dataset.mode)));

function appendReading(row) {
  state.rows.push(row); if (state.rows.length > 250) state.rows.shift();
  state.lastBySensor.set(row.sensor_id, row);
  if (row.is_injected_anomaly) state.anomalies++;
  render();
}
function render() {
  const rows = state.rows;
  $('emptyState').style.display = rows.length ? 'none' : 'flex';
  $('readingCount').textContent = `${rows.length} lecturas visibles`;
  $('tableCount').textContent = `${Math.min(rows.length, 8)} registros`;
  $('activeSensors').textContent = state.lastBySensor.size ? `${state.lastBySensor.size} conectados` : '—';
  $('scenarioLabel').textContent = $('scenario').value;
  $('anomalyCount').textContent = String(state.anomalies);
  const latest = rows.at(-1);
  if (latest) {
    $('tempValue').textContent = Number(latest.air_temperature_c).toFixed(1);
    $('airValue').textContent = Math.round(latest.relative_humidity_pct);
    $('soilValue').textContent = Math.round(latest.soil_moisture_pct);
    $('rainValue').textContent = Number(latest.precipitation_mm).toFixed(1);
    $('sourceLabel').textContent = latest.source === 'external' ? 'Sensor externo' : 'Simulación';
    const before = rows.at(-2);
    [['tempTrend', 'air_temperature_c'], ['airTrend', 'relative_humidity_pct'], ['soilTrend', 'soil_moisture_pct']].forEach(([el, key]) => {
      $(el).textContent = before ? `${Number(latest[key]) >= Number(before[key]) ? '↑' : '↓'} ${Math.abs(latest[key] - before[key]).toFixed(1)}` : '●';
    });
  }
  const body = $('rows');
  if (!rows.length) body.innerHTML = '<tr class="placeholder"><td colspan="6">Todavía no hay lecturas. Inicia una simulación.</td></tr>';
  else body.innerHTML = rows.slice(-8).reverse().map(r => `<tr><td>${escapeHtml((r.timestamp || '').replace('T', ' ').slice(5, 16))}</td><td><span class="sensor-pill">${escapeHtml(r.sensor_id)}</span>${r.is_injected_anomaly ? '<span class="anomaly-pill">EVENTO</span>' : ''}</td><td>${Number(r.air_temperature_c).toFixed(1)} °C</td><td>${Number(r.relative_humidity_pct).toFixed(0)}%</td><td>${Number(r.soil_moisture_pct).toFixed(0)}%</td><td>${Number(r.precipitation_mm).toFixed(1)} mm</td></tr>`).join('');
  drawChart();
  sparkline('sparkTemp', rows.map(r => r.air_temperature_c), colors.temp);
  sparkline('sparkAir', rows.map(r => r.relative_humidity_pct), colors.air);
  sparkline('sparkSoil', rows.map(r => r.soil_moisture_pct), colors.soil);
  sparkline('sparkRain', rows.map(r => r.precipitation_mm), colors.rain);
}
function escapeHtml(text) { return String(text).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

function drawChart() {
  const canvas = $('chart'), rect = canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
  if (!rect.width || !rect.height) return;
  canvas.width = rect.width * dpr; canvas.height = rect.height * dpr;
  const ctx = canvas.getContext('2d'); ctx.scale(dpr, dpr);
  const w = rect.width, h = rect.height, pad = {l: 42, r: 35, t: 12, b: 25}, plotW = w-pad.l-pad.r, plotH = h-pad.t-pad.b;
  ctx.clearRect(0, 0, w, h); ctx.font = '9px DM Sans, sans-serif'; ctx.strokeStyle = '#eef1ed'; ctx.fillStyle = '#9aa49c'; ctx.lineWidth = 1;
  for (let i=0; i<=4; i++) { const y=pad.t+plotH*i/4; ctx.beginPath(); ctx.moveTo(pad.l,y); ctx.lineTo(w-pad.r,y); ctx.stroke(); ctx.fillText(String(40-i*10), 8, y+3); ctx.fillText(String(100-i*25), w-pad.r+6, y+3); }
  ctx.fillStyle = '#a0aaa2'; ctx.fillText('°C', 8, 10); ctx.fillText('%', w-pad.r+7, 10);
  const rows = state.rows.slice(-36); if (!rows.length) return;
  const series = [
    {key:'air_temperature_c', color:colors.temp, min:0, max:40},
    {key:'soil_moisture_pct', color:colors.soil, min:0, max:100},
    {key:'relative_humidity_pct', color:colors.air, min:0, max:100}
  ];
  series.forEach(s => { ctx.beginPath(); ctx.strokeStyle=s.color; ctx.lineWidth=1.8; rows.forEach((r,i) => { const x=pad.l+(rows.length===1?plotW:i*plotW/(rows.length-1)); const y=pad.t+plotH*(1-(Number(r[s.key])-s.min)/(s.max-s.min)); i?ctx.lineTo(x,y):ctx.moveTo(x,y); }); ctx.stroke(); });
  ctx.fillStyle='#9aa49c'; const first=(rows[0].timestamp||'').slice(11,16), last=(rows.at(-1).timestamp||'').slice(11,16); ctx.fillText(first,pad.l,h-4); ctx.fillText(last,w-pad.r-29,h-4);
}
function sparkline(id, values, color) {
  const el=$(id), data=values.slice(-30); if(data.length<2){el.innerHTML='';return;}
  const min=Math.min(...data), max=Math.max(...data), span=max-min||1;
  const pts=data.map((v,i)=>`${i/(data.length-1)*100},${17-(v-min)/span*14}`).join(' ');
  el.innerHTML=`<svg viewBox="0 0 100 19" preserveAspectRatio="none"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="1.7" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
}
window.addEventListener('resize', drawChart);

async function startLive() {
  if (state.sessionId) return;
  resetData();
  try {
    const response = await fetch('/api/live/start', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...config(),speed_ms:1500})});
    const result = await response.json(); if (!response.ok) throw new Error(result.error || 'No se pudo iniciar.');
    state.sessionId = result.session_id; state.eventSource = new EventSource('/api/stream');
    state.eventSource.onopen = () => setConnection(true, 'Simulando en tiempo real');
    state.eventSource.onmessage = event => { try { appendReading(JSON.parse(event.data)); } catch {} };
    state.eventSource.addEventListener('complete', () => {
      state.eventSource?.close(); state.eventSource = null; state.sessionId = null;
      const stopped = event.data.includes('"reason": "stopped"') || event.data.includes('"reason":"stopped"');
      setConnection(false, stopped ? 'Simulación detenida' : 'Simulación completada'); $('primaryBtn').innerHTML = '▶ &nbsp;Iniciar simulación';
      showToast(stopped ? 'La simulación fue detenida.' : 'Terminó el periodo configurado.');
    });
    state.eventSource.onerror = () => setConnection(false, 'Reconectando flujo…');
    $('primaryBtn').innerHTML = '■ &nbsp;Detener simulación'; $('sourceLabel').textContent = 'Simulación';
    showToast('Simulación en vivo iniciada');
  } catch (err) { showToast(err.message); }
}
async function stopLive() {
  if (state.eventSource) { state.eventSource.close(); state.eventSource = null; }
  if (state.sessionId) { try { await fetch('/api/live/stop',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:state.sessionId})}); } catch {} state.sessionId=null; }
  setConnection(false,'Simulación detenida'); $('primaryBtn').innerHTML = state.mode === 'live' ? '▶ &nbsp;Iniciar simulación' : '✦ &nbsp;Generar JSON';
}
function resetData() { state.rows=[]; state.lastBySensor.clear(); state.anomalies=0; render(); setConnection(false,'Listo para iniciar'); }
async function generateJson() {
  const button=$('primaryBtn'); button.disabled=true; button.textContent='Generando datos…';
  try {
    const response=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(config())});
    if(!response.ok){const err=await response.json();throw new Error(err.error||'No se pudo generar el archivo.');}
    const data=await response.json(); const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});
    const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`agrosense_${$('scenario').value.replaceAll(' ','_')}_${new Date().toISOString().slice(0,10)}.json`;a.click();URL.revokeObjectURL(a.href);
    showToast(`${data.metadata.record_count.toLocaleString('es-CO')} lecturas guardadas en JSON`);
    $('sourceLabel').textContent='JSON generado'; $('activeSensors').textContent=`${config().sensors} sensores`; $('scenarioLabel').textContent=config().scenario;
  } catch(err){showToast(err.message)} finally {button.disabled=false;button.innerHTML='✦ &nbsp;Generar JSON';}
}
$('primaryBtn').addEventListener('click', () => state.mode === 'live' ? (state.sessionId ? stopLive() : startLive()) : generateJson());
$('resetBtn').addEventListener('click', async () => { if(state.sessionId) await stopLive(); resetData(); $('sourceLabel').textContent='Sin iniciar';$('scenarioLabel').textContent='—';$('activeSensors').textContent='—';$('anomalyCount').textContent='0';showToast('Vista restablecida'); });
updateLabels(); render(); terrain.width=Number($('terrainWidth').value);terrain.length=Number($('terrainLength').value);autoPlace();
