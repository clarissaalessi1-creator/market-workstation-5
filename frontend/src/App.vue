<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue';
import { createChart, CandlestickSeries, HistogramSeries, LineSeries, createSeriesMarkers } from 'lightweight-charts';

const chartContainer = ref(null);
const status = ref('Connecting');
const source = ref('Yahoo Finance');
const receivedAt = ref('—');
const latestBar = ref('—');
const age = ref('—');
const count = ref(0);
const message = ref('');
const mode = ref('Connecting to Yahoo Finance…');
const backtest = ref(null);
const backtestError = ref('');
const shortWindow = ref(10);
const longWindow = ref(30);
const apiBase = 'http://127.0.0.1:8001';
const replay = ref(false);
const replayIndex = ref(0);
const replayTotal = ref(0);
let replayRows = [], replayTimer, quoteSocket, cachedRows = [];
const replayError = ref('');
const quoteStatus = ref('Connecting');
const quotePrice = ref('—');
const quoteReceived = ref('—');
let shortSeries, longSeries, signalMarkers;
let chart, candleSeries, volumeSeries, socket, timer, resizeObserver;

async function runSimulation() {
  if (replay.value) return;
  try {
    const response = await fetch(`${apiBase}/api/backtest?short=${shortWindow.value}&long=${longWindow.value}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'Backtest failed');
    if (replay.value) return;
    backtest.value = data;
    backtestError.value = '';
    const toPoints = (key) => data.indicators.filter(r => r[key] !== null).map(r => ({time:Math.floor(new Date(r.time).getTime()/1000),value:r[key]}));
    shortSeries?.setData(toPoints('short_sma'));
    longSeries?.setData(toPoints('long_sma'));
    signalMarkers?.setMarkers(data.indicators.filter(r => r.signal !== 'HOLD').map(r => ({time:Math.floor(new Date(r.time).getTime()/1000), position:r.signal === 'BUY' ? 'belowBar' : 'aboveBar', shape:r.signal === 'BUY' ? 'arrowUp' : 'arrowDown', color:r.signal === 'BUY' ? '#22c55e' : '#ef4444', text:r.signal})));
  } catch (error) { backtestError.value = error.message; }
}

function showCandles(rows) {
  if (!candleSeries || !volumeSeries) return;
  const valid = rows.map(r => ({...r, timestamp: Math.floor(new Date(r.candle_time ?? r.time).getTime() / 1000)}))
    .filter(r => Number.isFinite(r.timestamp) && Number.isFinite(Number(r.close)))
    .sort((a, b) => a.timestamp - b.timestamp);
  const deduped = [...new Map(valid.map(r => [r.timestamp, r])).values()];
  candleSeries.setData(deduped.map(r => ({time:r.timestamp,open:+r.open,high:+r.high,low:+r.low,close:+r.close})));
  volumeSeries.setData(deduped.map(r => ({time:r.timestamp,value:+r.volume,color:+r.close >= +r.open ? '#22c55e88' : '#ef444488'})));
  count.value = deduped.length;
  latestBar.value = deduped.length ? new Date(deduped.at(-1).timestamp * 1000).toLocaleString() : '—';
  const lastTime = deduped.at(-1)?.timestamp;
  age.value = lastTime ? `${Math.max(0, Math.floor(Date.now()/1000-lastTime))} seconds` : '—';
  if (deduped.length) chart.timeScale().fitContent();
  if (!replay.value) runSimulation();
}

function pauseReplay() { clearInterval(replayTimer); }
function stepReplay() {
  if (replayIndex.value >= replayTotal.value) { pauseReplay(); return; }
  replayIndex.value++;
  showCandles(replayRows.slice(0,replayIndex.value));
  if (replayIndex.value >= replayTotal.value) pauseReplay();
}
async function startReplay() {
  pauseReplay();
  replayError.value = '';
  try {
    let rows = cachedRows;
    if (!rows.length) {
      const response = await fetch(`${apiBase}/api/candles`);
      if (!response.ok) throw new Error('Unable to load recording: HTTP '+response.status);
      rows = (await response.json()).candles;
    }
    replayRows = rows.filter(r => Number(r.is_complete) === 1 || r.is_complete === true).sort((a,b)=>Date.parse(a.candle_time ?? a.time)-Date.parse(b.candle_time ?? b.time));
    if (!replayRows.length) throw new Error('No recorded completed candles available');
    replay.value = true; replayIndex.value = 0; replayTotal.value = replayRows.length;
    backtest.value = null; signalMarkers?.setMarkers([]); shortSeries.setData([]); longSeries.setData([]);
    mode.value = 'Recorded candle playback'; status.value = 'Playback'; message.value = '';
    showCandles([]); stepReplay(); resumeReplay();
  } catch (error) { replayError.value = error.message; pauseReplay(); }
}
function resumeReplay() { pauseReplay(); if (replay.value) replayTimer = setInterval(stepReplay, 200); }
function stopReplay() { pauseReplay(); replay.value = false; loadStored(); }
async function loadStored() {
  if (replay.value) return;
  try {
    const response = await fetch(`${apiBase}/api/candles`);
    if (!response.ok) throw new Error('Unable to retrieve stored candles');
    const data = await response.json();
    cachedRows = data.candles;
    showCandles(data.candles);
    mode.value = 'Stored observations loaded (snapshot)';
  } catch (error) { message.value = error.message; }
}

function connectQuotes() {
  quoteSocket = new WebSocket('ws://127.0.0.1:8001/ws/quotes');
  quoteSocket.onmessage = event => {
    const data = JSON.parse(event.data);
    quoteStatus.value = data.status === 'streaming' ? 'Receiving Yahoo quotes' : data.status === 'subscribed' ? 'Subscribed — awaiting quote' : (data.message || data.status);
    if (data.quote) {
      quotePrice.value = Number(data.quote.price).toFixed(2);
      quoteReceived.value = new Date(data.received_at).toLocaleString();
    }
  };
  quoteSocket.onerror = () => { quoteStatus.value = 'Quote connection error'; };
  quoteSocket.onclose = () => { quoteStatus.value = 'Quote stream disconnected'; };
}
function connect() {
  socket = new WebSocket('ws://127.0.0.1:8001/ws/market');
  socket.onopen = () => { status.value = 'Connected to backend'; message.value = ''; };
  socket.onmessage = event => {
    if (replay.value) return;
    const data = JSON.parse(event.data);
    status.value = data.status;
    source.value = data.source ?? 'Yahoo Finance';
    receivedAt.value = data.received_at ? new Date(data.received_at).toLocaleString() : '—';
    message.value = data.message ?? '';
    cachedRows = data.candles ?? [];
    showCandles(cachedRows);
    mode.value = data.status === 'receiving' ? 'Yahoo Finance polling (not a verified tick stream)' : 'Stored-data fallback';
  };
  socket.onerror = () => { if (replay.value) return; status.value = 'WebSocket error'; };
  socket.onclose = () => { if (replay.value) return; status.value = 'Disconnected'; mode.value = 'Stored-data fallback'; };
}

onMounted(() => {
  chart = createChart(chartContainer.value, {
    autoSize:true, layout:{background:{color:'#0b1023'},textColor:'#aab8df'},
    grid:{vertLines:{color:'#202a4c'},horzLines:{color:'#202a4c'}},
    timeScale:{timeVisible:true,secondsVisible:false}
  });
  candleSeries = chart.addSeries(CandlestickSeries, {upColor:'#22c55e',downColor:'#ef4444',borderVisible:false,wickUpColor:'#22c55e',wickDownColor:'#ef4444',priceScaleId:'right'});
  signalMarkers = createSeriesMarkers(candleSeries, []);
  shortSeries = chart.addSeries(LineSeries, {color:'#a78bfa',lineWidth:2,priceScaleId:'right',title:'Short SMA'});
  longSeries = chart.addSeries(LineSeries, {color:'#44d5ff',lineWidth:2,priceScaleId:'right',title:'Long SMA'});
  volumeSeries = chart.addSeries(HistogramSeries, {priceFormat:{type:'volume'},priceScaleId:'volume'});
  chart.priceScale('right').applyOptions({scaleMargins:{top:0.08,bottom:0.27}});
  chart.priceScale('volume').applyOptions({scaleMargins:{top:0.78,bottom:0}});
  loadStored().then(connect);
  connectQuotes();
  timer = setInterval(() => {
    if (latestBar.value !== '—') {
      const match = latestBar.value;
      // Age is refreshed from the latest stored candle timestamp on each data update.
    }
  }, 1000);
});
onUnmounted(() => {pauseReplay(); quoteSocket?.close(); socket?.close(); clearInterval(timer); chart?.remove(); resizeObserver?.disconnect();});

const aiResult=ref(null), aiError=ref(''), aiBusy=ref(false), autoBot=ref(false);
const question=ref('What do the current indicators mean?'), chatAnswer=ref(''), visionAnswer=ref('');
const voiceStatus=ref('Disconnected'), voiceText=ref(''), audioElement=ref(null);
let botTimer, peer, mic, voiceTimer;
async function aiPost(path, body={}) {
  const response=await fetch(apiBase+'/api/ai/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const data=await response.json();
  if(!response.ok) throw new Error(data.detail || 'AI request failed');
  return data;
}
async function decide(){
  if(aiBusy.value || replay.value) return;
  aiBusy.value=true; aiError.value='';
  try { aiResult.value=await aiPost('decision?short='+shortWindow.value+'&long='+longWindow.value); }
  catch(e){aiError.value=e.message; autoBot.value=false;}
  finally{aiBusy.value=false;}
}
watch(autoBot, enabled=>{clearInterval(botTimer); if(enabled){decide();botTimer=setInterval(decide,20000);}});
watch(replay, enabled=>{if(enabled)autoBot.value=false;});
async function askChat(){try{aiError.value='';chatAnswer.value='Waiting…';chatAnswer.value=(await aiPost('chat',{question:question.value})).answer;}catch(e){chatAnswer.value='';aiError.value=e.message;}}
async function analyzeChart(){try{aiError.value='';visionAnswer.value='Waiting…';visionAnswer.value=(await aiPost('vision',{image:chart.takeScreenshot().toDataURL('image/png')})).answer;}catch(e){visionAnswer.value='';aiError.value=e.message;}}
function stopVoice(status='Disconnected'){
  clearTimeout(voiceTimer); const old=peer;peer=null;if(old)old.close();
  mic?.getTracks().forEach(t=>t.stop());mic=null;
  if(audioElement.value)audioElement.value.srcObject=null;
  voiceStatus.value=status;
}
async function startVoice(){
  stopVoice();voiceStatus.value='Connecting';voiceText.value='';
  try{
    const p=new RTCPeerConnection();peer=p;
    const stream=await navigator.mediaDevices.getUserMedia({audio:true});
    if(peer!==p){stream.getTracks().forEach(t=>t.stop());return;}
    mic=stream;stream.getTracks().forEach(t=>p.addTrack(t,stream));
    p.ontrack=e=>{if(audioElement.value)audioElement.value.srcObject=e.streams[0];};
    p.onconnectionstatechange=()=>{if(peer!==p)return;if(['failed','disconnected','closed'].includes(p.connectionState))stopVoice('Audio connection failed');};
    const dc=p.createDataChannel('oai-events');
    dc.onopen=()=>{if(peer===p){clearTimeout(voiceTimer);voiceStatus.value='Connected — speak now';}};
    dc.onmessage=e=>{if(peer!==p)return;const event=JSON.parse(e.data);if(event.type==='error')stopVoice('Audio session error');if(event.type==='response.output_audio_transcript.delta')voiceText.value+=event.delta;};
    voiceTimer=setTimeout(()=>{if(peer===p)stopVoice('Audio connection timed out');},45000);
    await p.setLocalDescription(await p.createOffer());
    const answer=await aiPost('audio',{sdp:p.localDescription.sdp});
    if(peer===p)await p.setRemoteDescription({type:'answer',sdp:answer.sdp});
  }catch(e){stopVoice('Audio failed: '+e.message);}
}
onUnmounted(()=>{clearInterval(botTimer);stopVoice();});
</script>

<template>
  <main>
    <nav class="topbar"><div class="brand-mark">✦</div><div class="brand-name">NOVA<span>TERMINAL</span></div><div class="nav-divider"></div><span class="nav-caption">MARKET INTELLIGENCE / WORKSTATION</span><div class="nav-spacer"></div><span class="market-chip"><span class="live-dot"></span> AAPL · NASDAQ</span><span class="nav-version">v 4.3</span></nav>
    <header><div><p class="eyebrow">/ STRATEGY OPERATIONS CENTER &nbsp;·&nbsp; ASSIGNMENT 4.3</p><h1>Trade smarter<span class="headline-period">.</span><br/><span class="gradient-title">See further.</span></h1><p>Apple Inc. <span class="header-separator">/</span> NASDAQ: AAPL <span class="header-separator">/</span> 1-minute market observations</p></div><span class="pill">{{ status }}</span></header>
    <div class="section-label"><span>01</span> MARKET TELEMETRY <div class="section-rule"></div> <span class="section-meta">LIVE WORKSPACE</span></div>
    <section class="panel"><h2>Yahoo quote stream</h2><p>{{ quoteStatus }} · Last price: {{ quotePrice }} · Received: {{ quoteReceived }}</p><p>Quote stream is separate from historical OHLCV polling.</p></section><section class="metrics">
      <div><label>DATA SOURCE</label><strong>{{ source }}</strong></div>
      <div><label>FEED MODE</label><strong>{{ mode }}</strong></div>
      <div><label>LAST RECEIVED</label><strong>{{ receivedAt }}</strong></div>
      <div><label>NEWEST BAR / AGE</label><strong>{{ latestBar }} · {{ age }}</strong></div>
      <div><label>STORED CANDLES</label><strong>{{ count }}</strong></div>
    </section>
    <div class="section-label"><span>02</span> PRICE ACTION <div class="section-rule"></div><span class="section-meta">OHLCV / SMA OVERLAY</span></div>
    <section class="panel chart-panel"><div class="panel-title"><div><span class="mini-label">CHART / 01</span><h2>AAPL <span class="muted-heading">/ Candlesticks & Volume</span></h2></div><button @click="loadStored">↻ &nbsp; Load stored data</button></div><div class="settings"><button @click="startReplay">Start recorded playback</button><template v-if="replay"><button @click="pauseReplay">Pause</button><button @click="resumeReplay">Resume</button><button @click="stepReplay">Step</button><button @click="stopReplay">Exit playback</button><span>{{ replayIndex }} / {{ replayTotal }} recorded candles</span></template></div><p v-if="replayError" class="notice">Playback error: {{ replayError }}</p><div ref="chartContainer" class="chart"></div></section>
    <div class="section-label"><span>03</span> STRATEGY ENGINE <div class="section-rule"></div><span class="section-meta">SIMULATION / BACKTEST</span></div>
    <section class="panel simulation">
      <div class="panel-title"><div><span class="mini-label">STRATEGY / 01</span><h2>SMA crossover <span class="muted-heading">/ Backtesting Lab</span></h2></div><button @click="runSimulation">▶ &nbsp; Run backtest</button></div>
      <div class="settings"><label>Short SMA <input type="number" min="1" v-model.number="shortWindow" /></label><label>Long SMA <input type="number" min="2" v-model.number="longWindow" /></label></div>
      <p class="notice" v-if="backtestError">{{ backtestError }}</p>
      <template v-if="backtest">
        <p>{{ backtest.assumptions }}</p>
        <p>Completed candles analyzed: {{ backtest.bars_used }} · Crossovers: {{ backtest.indicators.filter(i => i.signal !== 'HOLD').length }}</p>
        <div class="metrics account">
          <div><label>CASH</label><strong>${{ backtest.account.cash.toLocaleString() }}</strong></div>
          <div><label>POSITION</label><strong>{{ backtest.account.shares }} AAPL</strong></div>
          <div><label>REALIZED P/L</label><strong>${{ backtest.account.realized_pnl.toLocaleString() }}</strong></div>
          <div><label>UNREALIZED P/L</label><strong>${{ backtest.account.unrealized_pnl.toLocaleString() }}</strong></div>
          <div><label>EQUITY / RETURN</label><strong>${{ backtest.account.total_equity.toLocaleString() }} / {{ backtest.account.total_return_pct }}%</strong></div>
          <div><label>MAX DRAWDOWN</label><strong>{{ backtest.account.max_drawdown_pct }}%</strong></div>
        </div>
        <h3>Simulated order history</h3>
        <div class="table-scroll"><table><thead><tr><th>Signal time</th><th>Side</th><th>Status</th><th>Fill time</th></tr></thead><tbody><tr v-for="(order,i) in backtest.orders || []" :key="i"><td>{{ new Date(order.signal_time).toLocaleString() }}</td><td>{{ order.side }}</td><td>{{ order.status }}</td><td>{{ order.fill_time ? new Date(order.fill_time).toLocaleString() : '—' }}</td></tr></tbody></table></div>
        <h3><span class="subsection-index">01 /</span> Trade history <small>Next-bar open fills</small></h3>
        <div class="table-scroll"><table><thead><tr><th>Time</th><th>Side</th><th>Shares</th><th>Fill price</th><th>Fee</th><th>Realized P/L</th><th>Cash after</th></tr></thead>
          <tbody><tr v-for="(trade, i) in backtest.trades" :key="i"><td>{{ new Date(trade.time).toLocaleString() }}</td><td>{{ trade.side }}</td><td>{{ trade.quantity }}</td><td>${{ trade.price.toFixed(2) }}</td><td>${{ trade.fee.toFixed(2) }}</td><td>${{ trade.realized_pnl.toFixed(2) }}</td><td>${{ trade.cash_after.toFixed(2) }}</td></tr></tbody></table></div>
        <p v-if="!backtest.trades.length">No fills occurred for these parameters and completed candles.</p>
        <h3><span class="subsection-index">02 /</span> Equity over time</h3>
        <div class="table-scroll"><table><thead><tr><th>Timestamp</th><th>Equity</th></tr></thead><tbody><tr v-for="(point, i) in backtest.equity_curve.filter((_,i) => i % Math.max(1,Math.ceil(backtest.equity_curve.length/15)) === 0 || i === backtest.equity_curve.length-1)" :key="i"><td>{{ new Date(point.time).toLocaleString() }}</td><td>${{ point.equity.toLocaleString() }}</td></tr></tbody></table></div>
      </template>
    </section>
    <div class="section-label"><span>04</span> AI OPERATIONS <div class="section-rule"></div> PAPER ONLY</div>
    <section class="panel"><h2>AI trading bot</h2><p>Stored completed candles · separate simulated account · one share per entry · $1 fee</p>
      <div class="settings"><button @click="decide" :disabled="aiBusy || replay">Check AI decision</button><button @click="autoBot=!autoBot" :disabled="replay">{{autoBot?'Stop automatic bot':'Start automatic bot'}}</button></div>
      <p v-if="aiBusy">Requesting model decision…</p>
      <template v-if="aiResult"><h3>{{aiResult.decision}} · {{aiResult.action}}</h3><p>{{aiResult.explanation}}</p><p v-if="aiResult.indicator">SMA signal: {{aiResult.indicator.signal}} · {{aiResult.indicator.time}}</p>
      <div class="metrics account"><div v-for="(value,key) in aiResult.account" :key="key"><label>{{key}}</label><strong>{{Number(value).toFixed(2)}}</strong></div></div>
      <h3>AI activity</h3><div class="table-scroll"><table><thead><tr><th>Time</th><th>Decision</th><th>Action</th><th>Explanation</th></tr></thead><tbody><tr v-for="(entry,i) in aiResult.history" :key="i"><td>{{entry.time}}</td><td>{{entry.decision}}</td><td>{{entry.action}}</td><td>{{entry.explanation}}</td></tr></tbody></table></div></template>
      <p v-if="aiError" class="notice">{{aiError}}</p>
    </section>
    <section class="panel"><h2>AI workstation chat</h2><div class="settings"><input v-model="question" aria-label="Ask AI" style="width:70%"/><button @click="askChat">Ask AI</button></div><p style="white-space:pre-wrap">{{chatAnswer}}</p></section>
    <section class="panel"><h2>Chart vision</h2><button @click="analyzeChart">Analyze chart image</button><p style="white-space:pre-wrap">{{visionAnswer}}</p></section>
    <section class="panel"><h2>Live voice</h2><p>{{voiceStatus}}</p><button @click="startVoice" :disabled="voiceStatus==='Connecting' || voiceStatus.startsWith('Connected')">Start live voice</button> <button @click="stopVoice()">End voice</button><audio ref="audioElement" autoplay controls></audio><p>{{voiceText}}</p></section>
    <p class="notice" v-if="message">Feed notice: {{ message }}</p>
    <p class="footer">Educational dashboard · Not investment advice · Yahoo Finance intraday data may be delayed or unavailable. A WebSocket from the backend does not prove a live Yahoo tick stream.</p>
  </main>
</template>

<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');
:root{font-family:'DM Sans',system-ui,sans-serif;color:#eaf0ff;background:#080d1c;font-synthesis:none}*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse 70% 25% at 80% 0%,#28215c77,transparent 75%),radial-gradient(ellipse 45% 24% at 0% 36%,#0d315277,transparent 80%),#080d1c;color:#eaf0ff}main{max-width:1510px;margin:auto;padding:0 40px 45px}.topbar{display:flex;align-items:center;gap:15px;height:82px;border-bottom:1px solid #ffffff14;margin-bottom:49px}.brand-mark{display:grid;place-items:center;background:linear-gradient(135deg,#715bff,#35c8ff);border-radius:12px;width:38px;height:38px;font-size:23px;box-shadow:0 0 28px #7760ff66}.brand-name{font:700 18px 'Space Grotesk',sans-serif;letter-spacing:1.1px}.brand-name span{color:#9588ff}.nav-divider{height:23px;width:1px;background:#ffffff2b;margin:0 8px}.nav-caption,.nav-version{font-size:10px;color:#8292ba;letter-spacing:1.6px}.nav-spacer{flex:1}.market-chip{border:1px solid #3c4773;background:#151e3c;border-radius:20px;padding:10px 14px;font-size:11px;font-weight:700;letter-spacing:.7px}.live-dot{display:inline-block;width:7px;height:7px;background:#26e2c2;border-radius:50%;box-shadow:0 0 12px #26e2c2;margin-right:7px}header{display:flex;align-items:flex-start;justify-content:space-between;gap:20px;margin-bottom:42px}h1,h2,h3{font-family:'Space Grotesk',sans-serif}h1{font-size:clamp(37px,4.3vw,64px);line-height:1.08;letter-spacing:-2.6px;margin:16px 0 18px;font-weight:700}.headline-period{color:#8c7cff}.gradient-title{background:linear-gradient(100deg,#a38aff,#51c7ff);color:transparent;background-clip:text}header p{color:#96a5c7;font-size:13px;margin:0}.header-separator{color:#566588;margin:0 8px}.eyebrow{font-size:11px;letter-spacing:2.4px;color:#8f84ff;font-weight:700}.pill{padding:11px 16px;border:1px solid #3a4771;border-radius:25px;background:#151e3b;color:#a8f8e8;font-size:12px;text-transform:uppercase;letter-spacing:1px;font-weight:700}.section-label{display:flex;align-items:center;gap:13px;color:#c3cae6;font-size:10px;letter-spacing:2px;font-weight:700;margin:26px 0 15px}.section-label>span:first-child{color:#9b87ff}.section-rule{height:1px;background:#2b3455;flex:1}.section-meta{color:#68769b}.metrics{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:13px;margin-bottom:29px}.metrics>div,.panel{background:linear-gradient(145deg,#141d37,#10172d);border:1px solid #2b3659;border-radius:16px;box-shadow:0 12px 34px #00000025}.metrics>div{padding:21px 18px;min-width:0;position:relative;overflow:hidden}.metrics>div:before{content:'';position:absolute;top:0;left:18px;right:18px;height:2px;background:linear-gradient(90deg,#8c76ff,#3abcfb,transparent);opacity:.8}.metrics label{display:block;color:#8797bb;font-size:10px;letter-spacing:1.6px;margin-bottom:14px;font-weight:700}.metrics strong{font:600 13px 'Space Grotesk',sans-serif;overflow-wrap:anywhere;line-height:1.55}.panel{padding:23px 25px;margin-bottom:28px}.panel-title{display:flex;align-items:center;justify-content:space-between;gap:15px;margin-bottom:20px}.panel h2{font-size:20px;letter-spacing:-.4px;margin:6px 0}.mini-label{color:#8c83b6;font-size:10px;letter-spacing:1.7px;font-weight:700}.muted-heading{color:#9aabd1;font-weight:400}.panel button{background:linear-gradient(110deg,#7760fa,#4d7ef8);color:white;border:1px solid #9b92ff66;border-radius:10px;padding:12px 17px;font-weight:700;font-size:12px;cursor:pointer;box-shadow:0 7px 25px #6658f82b}.panel button:hover{filter:brightness(1.16)}.chart{height:510px;width:100%;border:1px solid #293252;border-radius:9px;overflow:hidden}.simulation{margin-top:0}.settings{display:flex;gap:18px;flex-wrap:wrap;margin:16px 0 22px}.settings label{color:#a7b5d7;font-size:12px;font-weight:600}.settings input{display:block;background:#0b1329;color:white;border:1px solid #44517a;padding:10px 12px;border-radius:9px;width:125px;margin-top:8px;font:600 14px 'Space Grotesk',sans-serif;outline:none}.settings input:focus{border-color:#9b88ff;box-shadow:0 0 0 3px #8c76ff22}.account{grid-template-columns:repeat(3,minmax(0,1fr));margin:20px 0 32px}.simulation h3{font-size:17px;margin:28px 0 14px}.simulation h3 small{font:400 12px 'DM Sans',sans-serif;color:#8d9ec1;margin-left:8px}.subsection-index{color:#9884ff;font-size:12px}.table-scroll{overflow:auto;border:1px solid #2d395d;border-radius:10px}table{border-collapse:collapse;width:100%;font-size:12px}td,th{padding:13px 14px;border-bottom:1px solid #293554;text-align:left;white-space:nowrap}th{background:#1a2545;color:#aab8df;letter-spacing:.6px;font-size:10px}td{color:#d3def6}tbody tr:hover{background:#1b2644}.simulation p{color:#a8b8d8;line-height:1.7;font-size:13px}.notice{color:#ffcc7c}.footer{font-size:11px;color:#7788ac;margin-top:30px;border-top:1px solid #273251;padding-top:22px;line-height:1.6}@media(max-width:1050px){.metrics{grid-template-columns:repeat(3,minmax(0,1fr))}.account{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:650px){main{padding:0 16px 25px}.topbar{height:68px;margin-bottom:30px}.nav-caption,.nav-divider,.nav-version{display:none}header{flex-direction:column;margin-bottom:30px}h1{letter-spacing:-1.4px}.metrics,.account{grid-template-columns:repeat(2,minmax(0,1fr))}.panel{padding:16px}.panel-title{align-items:flex-start;flex-direction:column}.chart{height:390px}.section-meta{display:none}}
</style>
