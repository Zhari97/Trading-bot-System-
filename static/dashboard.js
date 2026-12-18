const esc=v=>String(v??'—').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const date=v=>v?new Date(v).toLocaleString('it-IT'):'—';
const num=v=>v==null?'—':Number(v).toFixed(2);
const pct=v=>v==null?'—':Number(v).toFixed(2)+'%';
const badge=v=>`<span class="badge ${String(v??'WATCH').replace(' ','-')}">${esc(v??'WATCH')}</span>`;
const getJson=async u=>{const r=await fetch(u,{cache:'no-store'});if(!r.ok)throw Error(`${u}: ${r.status}`);return r.json()};

function card(m){return `<article class="market"><div class="card-head"><h3>${esc(m.pair)}</h3>${badge(m.classification)}</div><div class="price">${esc(m.price)}</div><div>${esc(m.direction)} · <span class="score">Score ${esc(m.score)}/100</span></div><div class="market-meta">Confluenza ${esc(m.confluence)}% · RSI ${esc(m.rsi)} · Trend ${esc(m.categories?.trend)} · Momentum ${esc(m.categories?.momentum)}</div></article>`}
function graph(h){if(!Array.isArray(h)||!h.length)return;const p=h.slice(-70),min=Math.min(...p.map(x=>Number(x.score)||0)),max=Math.max(...p.map(x=>Number(x.score)||0)),span=Math.max(1,max-min);document.querySelector('#chart').innerHTML=`<polyline class="line" points="${p.map((x,i)=>`${i*(760/Math.max(1,p.length-1))},${205-((Number(x.score)||0)-min)*185/span}`).join(' ')}"/>`}
function event(text,tag='SYSTEM'){const box=document.querySelector('#events');if(box.querySelector('.muted'))box.innerHTML='';const d=document.createElement('div');d.className='event';d.innerHTML=`<span class="event-time">${new Date().toLocaleTimeString()}</span><span class="event-tag">${esc(tag)}</span> ${text}`;box.prepend(d);while(box.children.length>28)box.lastChild.remove()}
function setPipeline(q){const regime=q?.classification||q?.categories?.trend||'—',signal=q?.direction||'—',score=q?.score??'—',risk=q?.guard_rail?.status||'—';document.querySelector('#pipe-regime').textContent=regime;document.querySelector('#pipe-signal').textContent=signal;document.querySelector('#pipe-score').textContent=score;document.querySelector('#pipe-risk').textContent=risk;document.querySelector('#pipe-decision').textContent=q?.classification||'WATCH';}

function breakdownRows(groups){
 return Object.entries(groups||{}).map(([name,v])=>`<tr><td><b>${esc(name)}</b></td><td>${esc(v.signals)}</td><td>${esc(v.ready_1h)}</td><td>${esc(v.positive_1h)}</td><td>${pct(v.positive_rate_1h_pct)}</td><td>${pct(v.mean_return_1h_pct)}</td></tr>`).join('')||'<tr><td colspan="6">Nessun outcome pronto.</td></tr>';
}
function compactRows(groups){
 return Object.entries(groups||{}).sort((a,b)=>(b[1].ready_1h||0)-(a[1].ready_1h||0)).slice(0,12).map(([name,v])=>`<tr><td><b>${esc(name)}</b></td><td>${esc(v.ready_1h)}</td><td>${pct(v.positive_rate_1h_pct)}</td><td>${pct(v.mean_return_1h_pct)}</td></tr>`).join('')||'<tr><td colspan="4">Nessun outcome pronto.</td></tr>';
}

const euro = new Intl.NumberFormat('it-IT', {style:'currency',currency:'EUR',useGrouping:'always'});
function showPaper(summary) {
 const el = key => document.getElementById('paper-' + key);
 const p = summary?.paper;
 el('panel').hidden = !p;
 if (!p) {
  el('asof').textContent = 'Registro non disponibile';
  return;
 }
 const age = Date.now() - Date.parse(summary.evaluated_at_utc);
 el('asof').textContent = (age > 6 * 3600000 ? 'Dati da aggiornare · ' : 'Aggiornato il ') + date(summary.evaluated_at_utc);
 el('balance').textContent = euro.format(p.balance_eur);
 el('net').textContent = euro.format(p.net_eur);
 el('win').textContent = pct(p.win_rate_pct);
 el('pf').textContent = num(p.profit_factor);
 el('dd').textContent = pct(p.max_drawdown_pct);
 el('progress').max = p.target;
 el('progress').value = Math.min(p.closed, p.target);
 el('count').textContent = p.closed + ' / ' + p.target + ' chiusure · ' +
   (p.closed < p.target ? 'Campione in raccolta' : 'Campione da valutare');
 const names = {TP:'Target',SL:'Stop',TIMEOUT:'Scadenza 24 h',PENDING:'In attesa',
   OPEN:'Aperte',NO_FILL:'Fuori zona',DATA_GAP:'Dati incompleti',INVALID:'Piano errato',
   AMBIGUOUS:'Ordine incerto',SKIPPED:'Escluse per esposizione'};
 el('states').textContent = p.plans ?
   Object.entries(p.counts).map(([k,n]) => (names[k] || k) + ' ' + n).join(' · ') :
   'Nessun segnale FORTE idoneo dall’avvio della simulazione.';
 el('log').hidden = !p.recent.length;
 el('rows').replaceChildren();
 for (const t of p.recent) {
  const tr = el('rows').insertRow();
  for (const value of [date(t.timestamp_utc), t.pair, t.direction, names[t.status] || t.status,
                       t.pnl_eur == null ? '—' : euro.format(t.pnl_eur)]) {
   tr.insertCell().textContent = value;
  }
 }
 el('model').textContent = 'Avvio ' + date(p.started_at) + ' con ' + euro.format(p.initial_eur) +
   '. Fino al ' + pct(p.allocation_pct) + ' del saldo per posizione. Costi ipotizzati per andata e ritorno ' +
   pct(p.cost_pct) + ' (commissioni, spread e slittamento). Costi sulle chiusure ' + euro.format(p.costs_eur) + '.';
}

async function refresh(){
 const [s,m,h,x,r,o]=await Promise.all([getJson('/api/status'),getJson('/api/markets'),getJson('/api/history'),getJson('/api/signals'),getJson('/api/research'),getJson('/api/outcomes').catch(()=>null)]);
 showPaper(o);
 const markets=Array.isArray(m)?m:(m?.markets&&typeof m.markets==='object'?m.markets:m);const history=Array.isArray(h)?h:(Array.isArray(h?.history)?h.history:[]);const signals=Array.isArray(x)?x:(Array.isArray(x?.signals)?x.signals:[]);const a=Object.values(markets||{});const last=history.at(-1);const q=a[0]||signals[0];
 document.querySelector('#timeframe').textContent=s?.timeframe_minutes!=null?`${s.timeframe_minutes}m`:'15m';const updatedAt=s?.updated_at||last?.timestamp;const ageMs=updatedAt?Date.now()-new Date(updatedAt).getTime():Infinity;const fresh=a.length>0&&Number.isFinite(ageMs)&&ageMs<=30*60*1000;document.querySelector('#updated').textContent=date(updatedAt);document.querySelector('#status').textContent='● '+(fresh?'ONLINE':a.length?'STALE DATA':'NO DATA');document.querySelector('#engine-state').textContent=fresh?'ACTIVE':a.length?'STALE':'WAITING';document.querySelector('#engine-detail').textContent=updatedAt?`${date(updatedAt)} · ${ageMs<=30*60*1000?'fresh':'check scheduled run'}`:'waiting for telemetry';
 document.querySelector('#markets').innerHTML=a.map(card).join('')||'<div class="muted">Nessuna analisi persistita.</div>';
 if(q){setPipeline(q);document.querySelector('#live-summary').innerHTML=`<strong>${esc(q.pair||'MARKET')}</strong><br>${esc(q.direction||'NEUTRO')} · <span class="score">Score ${esc(q.score??'—')}/100</span><br><small>Guard-rail: ${esc(q.guard_rail?.status||'—')} · Confluenza: ${esc(q.confluence??'—')}%</small>`;event(`${esc(q.pair||'MARKET')} · ${esc(q.direction||'—')} · score ${esc(q.score??'—')}`,q.classification||'SIGNAL')}
 document.querySelector('#signals').innerHTML=signals.map(q=>`<tr><td>${date(q.timestamp)}</td><td>${esc(q.pair)}</td><td>${badge(q.classification)}</td><td>${esc(q.direction)}</td><td>${esc(q.score)}</td><td>${esc(q.confluence)}%</td><td>${esc(q.guard_rail?.status)}</td><td>${esc(q.telegram)}</td></tr>`).join('')||'<tr><td colspan="8">Nessun dato persistito.</td></tr>';
 graph(history);
 const tf=r?.timeframes||{},rows=Object.entries(tf),one=tf['1h'];document.querySelector('#research-meta').textContent=r?.generated_at?`Generato: ${date(r.generated_at)} · ${esc(r.symbol)} · ${esc(r.history_days)} giorni · allocazione ${num(r.allocation_pct)}%`:'Nessun risultato pubblicato.';document.querySelector('#research-rows').innerHTML=rows.map(([name,v])=>{const o=v.oos||{};return `<tr><td><b>${esc(name)}</b></td><td>${esc(o.signals)}</td><td>${pct(o.win_rate_pct)}</td><td>${num(o.profit_factor)}</td><td>${pct(o.expectancy_pct)}</td><td>${pct(o.max_drawdown_pct)}</td></tr>`}).join('')||'<tr><td colspan="6">Nessun risultato pubblicato.</td></tr>';
 document.querySelector('#research-chart').innerHTML=rows.map(([name,v])=>{const value=Number(v.oos?.portfolio_return_pct??v.oos?.return_pct??0),height=Math.max(8,Math.min(85,Math.abs(value)*20));return `<div class="research-bar ${value<0?'negative':''}" title="${esc(name)}: ${value.toFixed(2)}%" style="height:${height}px"></div>`}).join('');
 if(one){document.querySelector('#oos-return').textContent=pct(one.oos?.portfolio_return_pct??one.oos?.return_pct);document.querySelector('#oos-pf').textContent=num(one.oos?.profit_factor);document.querySelector('#research-state').textContent=one.signal_relationship||one.stability?.signal_relationship||'—';}
 const h1=o?.ready_by_horizon?.['1h']||{},h4=o?.ready_by_horizon?.['4h']||{};document.querySelector('#live-1h-hit').textContent=h1.count?((100*h1.positive_count/h1.count).toFixed(1)+'%'):'—';document.querySelector('#live-1h-meta').textContent=h1.count?(h1.count+' ready · mean '+pct(h1.mean_return_pct)):'outcome tracker waiting';document.querySelector('#live-4h-return').textContent=h4.count?pct(h4.mean_return_pct):'—';
 document.querySelector('#live-1h-coverage').textContent=pct(h1.coverage_pct);document.querySelector('#live-1h-coverage-meta').textContent=h1.count?(h1.count+' ready · '+(h1.pending_count??0)+' pending'):'no ready outcomes';
 document.querySelector('#live-4h-coverage').textContent=pct(h4.coverage_pct);document.querySelector('#live-4h-coverage-meta').textContent=h4.count?(h4.count+' ready · '+(h4.pending_count??0)+' pending'):'no ready outcomes';
 document.querySelector('#live-1h-mfe').textContent=pct(h1.mean_mfe_pct);document.querySelector('#live-1h-mae').textContent=pct(h1.mean_mae_pct);
 document.querySelector('#outcome-errors').textContent=o?.outcome_errors??'—';document.querySelector('#outcome-errors-meta').textContent=o?.latest_signal_timestamp_utc?('latest signal '+date(o.latest_signal_timestamp_utc)):'tracker quality';
 document.querySelector('#outcome-score-rows').innerHTML=breakdownRows(o?.by_score_bucket);
 document.querySelector('#outcome-direction-rows').innerHTML=compactRows(o?.by_direction);
 document.querySelector('#outcome-level-rows').innerHTML=compactRows(o?.by_level);
 document.querySelector('#outcome-pair-rows').innerHTML=compactRows(o?.by_pair);
}
async function safeRefresh(){try{await refresh()}catch(e){console.error(e);document.querySelector('#status').textContent='● DATA ERROR';document.querySelector('#status').className='bad'}}
safeRefresh();setInterval(safeRefresh,30000);
