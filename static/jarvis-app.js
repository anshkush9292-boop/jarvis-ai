// ── CLOCK ──
function tick(){
  const n=new Date();
  document.getElementById('clock').textContent=
    [n.getHours(),n.getMinutes(),n.getSeconds()].map(v=>String(v).padStart(2,'0')).join(':');
}
setInterval(tick,1000); tick();

// ── DYNAMIC GREETING ──
function getGreeting(){
  const h=new Date().getHours();
  if(h<5)return'Good Night';
  if(h<12)return'Good Morning';
  if(h<17)return'Good Afternoon';
  if(h<21)return'Good Evening';
  return'Good Night';
}
function updateGreeting(){document.getElementById('greeting').textContent=getGreeting()+', Anshuman';}
updateGreeting(); setInterval(updateGreeting,60000);

// ── TOAST (small on-screen notifications for actions) ──
function showToast(msg){
  let t=document.getElementById('jarvis-toast');
  if(!t){t=document.createElement('div');t.id='jarvis-toast';t.className='jarvis-toast';document.body.appendChild(t);}
  t.textContent=msg;
  t.classList.add('show');
  clearTimeout(showToast._timer);
  showToast._timer=setTimeout(()=>t.classList.remove('show'),2600);
}

// ── SYSTEM LOG (addLog — used by Live Mode, Wake Word, WebSocket, etc.) ──
function addLog(msg, type) {
  const typeColor = {
    success: '#00ff88', error: '#ff4444', warning: '#ffee00', warn: '#ffee00', info: '#00d4ff'
  };
  const color = typeColor[type] || '#00d4ff';
  console.log('[LOG][' + (type || 'info') + '] ' + msg);
  // Append to debug panel if visible
  const debugView = document.getElementById('debug-view');
  if (debugView) {
    let logBox = document.getElementById('debug-syslog');
    if (!logBox) {
      const panel = document.createElement('div');
      panel.className = 'panel';
      panel.style.padding = '14px';
      panel.innerHTML = '<div class="panel-title">📋 SYSTEM LOG</div>';
      logBox = document.createElement('div');
      logBox.id = 'debug-syslog';
      logBox.style.cssText = 'max-height:250px;overflow-y:auto;font-size:10px;line-height:1.7;';
      panel.appendChild(logBox);
      debugView.insertBefore(panel, debugView.lastElementChild);
    }
    const entry = document.createElement('div');
    entry.style.color = color;
    entry.style.borderBottom = '1px solid rgba(0,212,255,0.05)';
    entry.style.padding = '2px 0';
    entry.textContent = '[' + new Date().toLocaleTimeString() + '] ' + msg;
    logBox.appendChild(entry);
    logBox.scrollTop = logBox.scrollHeight;
  }
}

// ── QUICK ACCESS: NOTEPAD ──
// NOTE: No /api/open-app route exists in backend — left on fallback toast
async function openNotepad(){
  try{
    const res=await fetch('/api/open-app',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({app:'notepad'})});
    if(!res.ok)throw new Error('bad response');
    showToast('Opening Notepad on your PC...');
  }catch(e){
    showToast('Backend not connected — add a /api/open-app route in FastAPI to enable this.');
  }
}

// ── ADD REMINDER (wired to POST /reminders) ──
async function addReminder(){
  const text=prompt('Reminder kya add karna hai?');
  if(!text)return;
  const time=prompt('Kab tak? (e.g. Today, 09:00 PM)','Today');
  const addRow=document.querySelector('.add-rem');
  const item=document.createElement('div');
  item.className='rem-item';
  item.innerHTML='<div class="rem-chk" onclick="this.classList.toggle(\'done\')"></div><div class="rem-txt">'+text+'</div><div class="rem-time">'+(time||'')+'</div>';
  addRow.parentElement.insertBefore(item,addRow);
  try{
    await fetch('/reminders',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:text,due_time:time||null})});
    showToast('Reminder saved ✓');
  }catch(e){
    showToast('Reminder added locally (backend save failed)');
  }
}

// ── WEATHER (wired to GET /weather backend route — no API key exposed) ──
const CONFIG={weatherApiKey:'',city:'New Delhi'};
const weatherIcons={Clear:'☀',Clouds:'☁',Rain:'🌧',Drizzle:'🌦',Thunderstorm:'⛈',Snow:'❄',Mist:'🌫',Haze:'🌫',Fog:'🌫',Sunny:'☀',Partly:'⛅'};
async function fetchWeather(){
  try{
    const res=await fetch('/weather');
    const data=await res.json();
    if(data.temp){
      document.getElementById('wx-temp').textContent=data.temp;
      document.getElementById('wx-desc').textContent=data.condition||'Clear';
      document.getElementById('wx-loc').textContent=data.location||'New Delhi, IN';
      const cond=(data.condition||'').split(' ')[0];
      document.getElementById('wx-icon').textContent=weatherIcons[cond]||'🌤';
    }
  }catch(e){
    console.log('Weather fetch failed, keeping dummy data:',e.message);
  }
}
fetchWeather(); setInterval(fetchWeather,5*60*1000);

// ── SETTINGS (gear icon) ──
document.getElementById('gear-btn').addEventListener('click',()=>{
  showToast('Settings: Weather from backend · Chat via Gemini · TTS via edge-tts');
});

// Welcome msg time
function fmtTime(d){return [d.getHours(),d.getMinutes()].map(v=>String(v).padStart(2,'0')).join(':');}
document.getElementById('welcome-time').textContent=fmtTime(new Date());
document.querySelector('#chat-view .msg.jarvis .msg-bubble').textContent=getGreeting()+', sir. What can I do for you?';

// ── SYSTEM STATS (wired to GET /viz-data — real CPU/RAM/Battery/Uptime) ──
async function fetchSystemStats(){
  try{
    const res=await fetch('/viz-data');
    const data=await res.json();
    // CPU
    if(data.cpu && data.cpu!=='--'){
      const cpuNum=parseInt(data.cpu);
      if(!isNaN(cpuNum)){
        document.getElementById('cpu-bar').style.width=cpuNum+'%';
        document.getElementById('cpu-val').textContent=cpuNum+'%';
        document.getElementById('s-cpu').textContent=cpuNum+'%';
      }
    }
    // RAM
    if(data.ram && data.ram!=='--'){
      const rm=data.ram.match(/(\d+)%/);
      if(rm){
        const rp=parseInt(rm[1]);
        const rb=document.querySelectorAll('.stat-row')[1];
        if(rb){
          const bf=rb.querySelector('.bar-fill'); if(bf)bf.style.width=rp+'%';
          const sv=rb.querySelector('.stat-val'); if(sv)sv.textContent=data.ram;
        }
        const sr=document.querySelectorAll('.s-left > span')[1];
        if(sr)sr.innerHTML='RAM: <span class="s-val">'+data.ram+'</span>';
      }
    }
    // Battery
    if(data.battery && data.battery!=='--'){
      const bm=data.battery.match(/(\d+)%/);
      if(bm){
        const bp=parseInt(bm[1]);
        const bb=document.querySelectorAll('.stat-row')[2];
        if(bb){
          const bf=bb.querySelector('.bar-fill'); if(bf)bf.style.width=bp+'%';
          const sv=bb.querySelector('.stat-val'); if(sv)sv.textContent=data.battery;
        }
        const cl=document.querySelector('.stat-row:nth-child(3) + div');
        if(cl){
          if(data.battery.includes('Charging')){cl.textContent='CHARGING';cl.style.color='#00ff88';}
          else{cl.textContent='ON BATTERY';cl.style.color='#ffee00';}
        }
        const sb=document.querySelectorAll('.s-left > span')[2];
        if(sb)sb.innerHTML='BATTERY: <span class="s-val">'+data.battery+'</span>';
      }
    }
    // Uptime
    if(data.uptime_seconds!=null){
      const h=Math.floor(data.uptime_seconds/3600),m=Math.floor((data.uptime_seconds%3600)/60),s=data.uptime_seconds%60;
      document.getElementById('uptime').textContent=[h,m,s].map(v=>String(v).padStart(2,'0')).join(':');
    }
  }catch(e){
    console.log('System stats fetch failed:',e.message);
  }
}
fetchSystemStats(); setInterval(fetchSystemStats,5000);

// ── WAVEFORM (visual only, no change) ──
const wf=document.getElementById('waveform');
for(let i=0;i<85;i++){const b=document.createElement('div');b.className='w-bar';const mh=Math.random()*28+4;b.style.setProperty('--h',mh+'px');b.style.setProperty('--d',(Math.random()*0.7+0.35)+'s');b.style.animationDelay=(Math.random()*0.6)+'s';wf.appendChild(b);}

// ── MUSIC VIZ (visual only, no change) ──
const mv=document.getElementById('musicViz');
[6,10,18,26,32,26,18,10,7,4,11,20,28,20,11].forEach((h,i)=>{const b=document.createElement('div');b.className='m-bar';b.style.setProperty('--h',h+'px');b.style.setProperty('--d',(0.38+Math.random()*0.55)+'s');b.style.animationDelay=(i*0.04)+'s';mv.appendChild(b);});

// ── MUSIC PROGRESS (local playlist, no change) ──
let musicSec=155,playing=true,totalSec=204;
const playlist=[{title:'Believer',artist:'Imagine Dragons',dur:204},{title:'Kesariya',artist:'Arijit Singh',dur:268},{title:'Blinding Lights',artist:'The Weeknd',dur:200}];
let trackIdx=0;
function fmtDur(s){return Math.floor(s/60)+':'+String(s%60).padStart(2,'0');}
function loadTrack(i){
  trackIdx=(i+playlist.length)%playlist.length;
  const t=playlist[trackIdx];
  document.querySelector('.music-title').textContent=t.title;
  document.querySelector('.music-artist').textContent=t.artist;
  musicSec=0; totalSec=t.dur;
  document.getElementById('m-prog-fill').style.width='0%';
  document.getElementById('m-cur').textContent='0:00';
  document.getElementById('m-total').textContent=fmtDur(t.dur);
}
setInterval(()=>{if(!playing)return;musicSec=Math.min(musicSec+1,totalSec);const pct=(musicSec/totalSec)*100;document.getElementById('m-prog-fill').style.width=pct+'%';const m=Math.floor(musicSec/60),s=musicSec%60;document.getElementById('m-cur').textContent=m+':'+String(s).padStart(2,'0');},1000);
document.getElementById('play-btn').addEventListener('click',function(){playing=!playing;this.textContent=playing?'▶':'⏸';});
document.getElementById('prev-btn').addEventListener('click',()=>loadTrack(trackIdx-1));
document.getElementById('next-btn').addEventListener('click',()=>loadTrack(trackIdx+1));

// ── ACTION BUTTONS (no change) ──
document.querySelectorAll('.act-btn').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('.act-btn').forEach(x=>x.classList.remove('active'));
  b.classList.add('active');
  const action=b.textContent.trim();
  if(action==='Email')window.open('https://mail.google.com','_blank');
  else if(action==='Briefing')document.querySelector('.nav-tab[data-tab="briefing"]').click();
  else if(action==='Focus')document.querySelector('.nav-tab[data-tab="focus"]').click();
  else if(action==='Text Chat')document.querySelector('.nav-tab[data-tab="chat"]').click();
  else if(action==='Time')showToast(new Date().toLocaleTimeString());
  else if(action==='PC Health')showToast('CPU '+document.getElementById('cpu-val').textContent+' · RAM '+document.getElementById('uptime').textContent+' uptime');
}));

// ── TTS: SPEAK JARVIS REPLIES (wired to POST /speak) ──
let currentAudio = null;
let currentAudioUrl = null;

async function speakReply(text){
  try{
    // Stop any currently playing audio before starting new one
    if(currentAudio){
      currentAudio.pause();
      currentAudio.currentTime = 0;
      currentAudio.onended = null;
      currentAudio = null;
    }
    if(currentAudioUrl){
      URL.revokeObjectURL(currentAudioUrl);
      currentAudioUrl = null;
    }

    const res=await fetch('/speak',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:text})});
    if(!res.ok)return;
    const blob=await res.blob();
    const url=URL.createObjectURL(blob);
    currentAudioUrl = url;
    const audio=new Audio(url);
    currentAudio = audio;
    audio.play();
    audio.onended=()=>{
      URL.revokeObjectURL(url);
      if(currentAudio === audio) {
        currentAudio = null;
        currentAudioUrl = null;
      }
    };
  }catch(e){
    console.log('TTS playback failed:',e.message);
  }
}

// ── WAV ENCODER (for mic recording) ──
function writeString(view,offset,str){for(let i=0;i<str.length;i++)view.setUint8(offset+i,str.charCodeAt(i));}
function audioBufferToWav(buffer){
  const numCh=1,sr=buffer.sampleRate,bd=16;
  const ch=buffer.getChannelData(0),dl=ch.length*2,tl=44+dl;
  const ab=new ArrayBuffer(tl),v=new DataView(ab);
  writeString(v,0,'RIFF');v.setUint32(4,tl-8,true);writeString(v,8,'WAVE');
  writeString(v,12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);
  v.setUint16(22,numCh,true);v.setUint32(24,sr,true);
  v.setUint32(28,sr*numCh*2,true);v.setUint16(32,numCh*2,true);v.setUint16(34,bd,true);
  writeString(v,36,'data');v.setUint32(40,dl,true);
  let off=44;
  for(let i=0;i<ch.length;i++){let s=Math.max(-1,Math.min(1,ch[i]));s=s<0?s*0x8000:s*0x7FFF;v.setInt16(off,s,true);off+=2;}
  return new Blob([ab],{type:'audio/wav'});
}

// ── MIC / ORB (wired to POST /listen — real speech recognition) ──
let orbActive=false;
let mediaRecorder=null;
let audioChunks=[];

async function toggleActive(){
  const micEl = document.getElementById('mic-btn');
  if(orbActive){
    orbActive=false;
    document.getElementById('ready-text').textContent='PROCESSING...';
    document.getElementById('ready-text').style.color='#ffee00';
    // FIX 4: Switch to processing state
    micEl.className = 'mic-btn mic-processing';
    if(mediaRecorder && mediaRecorder.state==='recording') mediaRecorder.stop();
    return;
  }
  orbActive=true;
  document.getElementById('ready-text').textContent='LISTENING...';
  document.getElementById('ready-text').style.color='#00ff88';
  // FIX 4: Switch to listening state
  micEl.className = 'mic-btn mic-listening';
  // Notify backend that manual mic is active (pause wake word)
  try { fetch('/api/mic_state', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active:true})}); } catch(e){}
  audioChunks=[];
  try{
    const stream=await navigator.mediaDevices.getUserMedia({audio:{sampleRate:16000,channelCount:1}});
    mediaRecorder=new MediaRecorder(stream);
    mediaRecorder.ondataavailable=(e)=>{if(e.data.size>0)audioChunks.push(e.data);};
    mediaRecorder.onstop=async()=>{
      stream.getTracks().forEach(t=>t.stop());
      const recordedBlob=new Blob(audioChunks,{type:mediaRecorder.mimeType});
      try{
        const arrBuf=await recordedBlob.arrayBuffer();
        const audioCtx=new(window.AudioContext||window.webkitAudioContext)({sampleRate:16000});
        const audioBuf=await audioCtx.decodeAudioData(arrBuf);
        const wavBlob=audioBufferToWav(audioBuf);
        audioCtx.close();
        await sendAudioToBackend(wavBlob);
      }catch(decErr){
        console.log('WAV conversion failed, sending raw:',decErr.message);
        await sendAudioToBackend(recordedBlob);
      }
      document.getElementById('ready-text').textContent='READY';
      document.getElementById('ready-text').style.color='#00d4ff';
      // FIX 4: Back to standby state
      micEl.className = 'mic-btn mic-standby';
      orbActive=false;
      // Resume wake word
      try { fetch('/api/mic_state', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active:false})}); } catch(e){}
    };
    mediaRecorder.start();
  }catch(e){
    showToast('Mic access denied or not available.');
    document.getElementById('ready-text').textContent='READY';
    document.getElementById('ready-text').style.color='#00d4ff';
    micEl.className = 'mic-btn mic-standby';
    orbActive=false;
    try { fetch('/api/mic_state', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({active:false})}); } catch(e2){}
  }
}

async function sendAudioToBackend(blob){
  try{
    const formData=new FormData();
    formData.append('file',blob,'speech.wav');
    const res=await fetch('/listen',{method:'POST',body:formData});
    const data=await res.json();
    if(data.success && data.text){
      addMsg('user',data.text);
      chatHistory.push({role:'user',content:data.text});
      if(data.reply){
        addMsg('jarvis',data.reply);
        chatHistory.push({role:'assistant',content:data.reply});
        speakReply(data.reply);
      }
      document.querySelector('.nav-tab[data-tab="chat"]').click();
    }else{
      showToast(data.error||'Could not understand audio. Try again.');
    }
  }catch(e){
    showToast('Mic error: '+e.message);
  }
}

document.getElementById('mic-btn').addEventListener('click',toggleActive);
document.getElementById('orb').addEventListener('click',toggleActive);

// ── TAB SWITCHING (no change) ──
const views={home:'home-view',chat:'chat-view',focus:'focus-view',briefing:'briefing-view',wiz:'wiz-view',debug:'debug-view'};
document.querySelectorAll('.nav-tab').forEach(t=>{
  t.addEventListener('click',()=>{
    document.querySelectorAll('.nav-tab').forEach(x=>x.classList.remove('active'));
    t.classList.add('active');
    const tab=t.dataset.tab;
    Object.entries(views).forEach(([key,id])=>{
      const el=document.getElementById(id);
      if(!el)return;
      if(key===tab){
        el.style.display=(key==='home')?'grid':'flex';
        if(key==='chat')el.classList.add('active');
      } else {
        el.style.display='none';
        if(key==='chat')el.classList.remove('active');
      }
    });
  });
});

// ── CHAT (wired to POST /chat — Gemini backend, NOT Anthropic) ──
const chatMessages=document.getElementById('chat-messages');
const chatInput=document.getElementById('chat-input');
const sendBtn=document.getElementById('send-btn');
const typingEl=document.getElementById('typing');
let chatHistory=[];

function scrollBottom(){chatMessages.scrollTop=chatMessages.scrollHeight;}

function addMsg(role,text){
  const isUser=role==='user';
  const div=document.createElement('div');
  div.className='msg '+(isUser?'user':'jarvis');
  const now=fmtTime(new Date());
  div.innerHTML='\n    <div class="msg-avatar">'+(isUser?'A':'J')+'</div>\n    <div>\n      <div class="msg-bubble">'+text.replace(/\n/g,'<br>')+'</div>\n      <div class="msg-time">'+now+'</div>\n    </div>';
  chatMessages.appendChild(div);
  scrollBottom();
}

async function handlePcCommand(cmd) {
  let endpoint = '';
  let payload = {};
  
  if (cmd.action === 'open_app') {
    endpoint = '/pc/open-app';
    payload = { app: cmd.params.app };
    addLog('Opening ' + cmd.params.app + '...', 'info');
  } else if (cmd.action === 'set_volume' || cmd.action === 'mute' || cmd.action === 'unmute') {
    endpoint = '/pc/volume';
    let act = cmd.action === 'set_volume' ? 'set' : cmd.action;
    payload = { action: act, level: cmd.params.level || 50 };
    addLog('Adjusting volume...', 'info');
  } else if (cmd.action === 'lock_screen') {
    endpoint = '/pc/lock';
    addLog('Locking screen...', 'warn');
  } else if (cmd.action === 'sleep') {
    endpoint = '/pc/sleep';
    addLog('Putting PC to sleep...', 'warn');
  } else if (cmd.action === 'shutdown') {
    endpoint = '/pc/shutdown';
    payload = { confirm: true };
    addLog('Shutting down PC...', 'error');
  } else if (cmd.action === 'set_brightness') {
    endpoint = '/pc/brightness';
    payload = { level: cmd.params.level || 70 };
    addLog('Setting brightness...', 'info');
  }
  
  if (!endpoint) return false;
  
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (data.success) {
      addLog('[Success] ' + data.message, 'success');
      speakReply("Done, Master. " + data.message);
    } else {
      addLog('[Error] ' + data.error, 'error');
      speakReply("I encountered an issue, Master. " + data.error);
    }
  } catch (e) {
    addLog('[Error] PC command failed', 'error');
  }
  return true;
}


let chatSocket = null;
let currentStreamingBubble = null;
let currentStreamingText = "";
let wsReconnectAttempts = 0;

function connectWebSocket() {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const wsUrl = `${wsProtocol}//${window.location.host}/ws/chat`;
  chatSocket = new WebSocket(wsUrl);
  
  chatSocket.onopen = () => {
    wsReconnectAttempts = 0;
    addLog('[System] WebSocket connected.', 'success');
  };
  
  chatSocket.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      if (data.type === 'live_response') {
        const text = data.text;
        if (text) {
            if (!currentStreamingBubble) {
                currentStreamingBubble = addMsg('jarvis', text);
                currentStreamingText = text;
            } else {
                currentStreamingText += " " + text;
                currentStreamingBubble.innerHTML = parseMarkdown(currentStreamingText);
            }
            scrollBottom();
        }
      } else if (data.type === 'token') {
        if (!currentStreamingBubble) {
          const div = document.createElement('div');
          div.className = 'msg jarvis';
          const now = fmtTime(new Date());
          div.innerHTML = `
            <div class="msg-avatar">J</div>
            <div>
              <div class="msg-bubble streaming-bubble"></div>
              <div class="msg-time">${now}</div>
            </div>`;
          // Insert right before the typing indicator
          if (typingEl.parentNode === chatMessages) {
            chatMessages.insertBefore(div, typingEl);
          } else {
            chatMessages.appendChild(div);
          }
          currentStreamingBubble = div.querySelector('.streaming-bubble');
          currentStreamingText = "";
        }
        currentStreamingText += data.content;
        currentStreamingBubble.innerHTML = currentStreamingText.replace(/\\n/g, '<br>');
        scrollBottom();
      } else if (data.type === 'done') {
        if (currentStreamingBubble) {
          currentStreamingBubble.classList.remove('streaming-bubble');
          let reply = currentStreamingText;
          
          try {
            let jsonStart = reply.indexOf('{');
            let jsonEnd = reply.lastIndexOf('}');
            if (jsonStart !== -1 && jsonEnd !== -1) {
              let jsonStr = reply.substring(jsonStart, jsonEnd + 1);
              let cmd = JSON.parse(jsonStr);
              if (cmd.type === 'pc_command') {
                reply = reply.substring(0, jsonStart) + reply.substring(jsonEnd + 1);
                reply = reply.trim();
                handlePcCommand(cmd);
                if (!reply) {
                   currentStreamingBubble.closest('.msg.jarvis').style.display = 'none';
                } else {
                   currentStreamingBubble.innerHTML = reply.replace(/\\n/g, '<br>');
                }
              }
            }
          } catch (e) {}

          if (reply) {
            chatHistory.push({role: 'assistant', content: reply});
            speakReply(reply);
          }
        }
        typingEl.classList.remove('show');
        sendBtn.disabled = false;
        chatInput.focus();
        currentStreamingBubble = null;
        currentStreamingText = "";
      } else if (data.type === 'error') {
        typingEl.classList.remove('show');
        addMsg('jarvis', 'Apologies, sir. ' + data.message);
        sendBtn.disabled = false;
        chatInput.focus();
        currentStreamingBubble = null;
        // Back to standby after error
        document.getElementById('mic-btn').className = 'mic-btn mic-standby';
      } else if (data.type === 'startup_greeting') {
        // FIX 1: Play startup greeting directly from audio URL
        console.log('[STARTUP] Greeting received:', data.audio_url || data.text);
        if (data.audio_url) {
          setTimeout(() => {
              const audio = new Audio(data.audio_url);
              audio.volume = 1.0;
              audio.play().then(() => {
                console.log('[STARTUP] Greeting playing successfully');
              }).catch(err => {
                console.error('[STARTUP] Greeting autoplay blocked:', err);
                // Fallback: try speakReply on first user interaction
                document.addEventListener('click', function _playGreeting() {
                  speakReply(data.text || 'Good day Master. All systems online.');
                  document.removeEventListener('click', _playGreeting);
                }, { once: true });
              });
          }, 500);
        } else if (data.text) {
          speakReply(data.text);
        }
        addLog('[System] ' + (data.text || 'Startup greeting played'), 'success');
      } else if (data.type === 'wake_word' && data.command) {
        // FIX 4: Wake word detected — send command through chat
        console.log('[WAKE WORD] Command received from backend:', data.command);
        addLog('[Wake] Heard: ' + data.command, 'info');
        // Inject into chat input and send via WebSocket
        chatInput.value = data.command;
        sendMessage();
      } else if (data.type === 'wake_word_state') {
        // Visual feedback for wake word states
        const micBtn = document.getElementById('mic-btn');
        const readyText = document.querySelector('.ready');
        if (data.state === 'listening') {
            if (readyText) readyText.innerText = 'LISTENING';
            if (micBtn) {
                micBtn.classList.remove('mic-standby');
                micBtn.classList.add('mic-listening');
            }
        } else if (data.state === 'standby') {
            if (readyText) readyText.innerText = 'READY';
            if (micBtn) {
                micBtn.classList.remove('mic-listening');
                micBtn.classList.add('mic-standby');
            }
        }
      }
    } catch (e) {
      console.error('WS parse error:', e);
    }
  };
  
  chatSocket.onclose = () => {
    if (wsReconnectAttempts < 5) {
      wsReconnectAttempts++;
      addLog(`[System] Reconnecting WS... (${wsReconnectAttempts}/5)`, 'warning');
      setTimeout(connectWebSocket, 3000);
    } else {
      addLog('[System] WebSocket offline. Using HTTP fallback.', 'error');
    }
  };
}

async function sendMessage(){
  const text=chatInput.value.trim();
  if(!text||sendBtn.disabled)return;
  chatInput.value='';
  chatInput.style.height='42px';
  addMsg('user',text);
  chatHistory.push({role:'user',content:text});
  sendBtn.disabled=true;
  typingEl.classList.add('show');
  chatMessages.appendChild(typingEl);
  scrollBottom();
  
  if (chatSocket && chatSocket.readyState === WebSocket.OPEN) {
    console.log('[SEND MESSAGE] Sending via WebSocket:', text);
    chatSocket.send(JSON.stringify({message: text}));
  } else {
    // HTTP Fallback
    try{
      const res=await fetch('/chat',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body:JSON.stringify({message:text})
      });
      const data=await res.json();
      let reply=data.reply||'My apologies, sir. I encountered an issue processing that request.';
      try {
        let jsonStart = reply.indexOf('{');
        let jsonEnd = reply.lastIndexOf('}');
        if (jsonStart !== -1 && jsonEnd !== -1) {
          let jsonStr = reply.substring(jsonStart, jsonEnd + 1);
          let cmd = JSON.parse(jsonStr);
          if (cmd.type === 'pc_command') {
            reply = reply.substring(0, jsonStart) + reply.substring(jsonEnd + 1);
            reply = reply.trim();
            handlePcCommand(cmd);
            if(!reply) {
              typingEl.classList.remove('show');
              sendBtn.disabled=false;
              return;
            }
          }
        }
      } catch (e) {}
      
      chatHistory.push({role:'assistant',content:reply});
      typingEl.classList.remove('show');
      addMsg('jarvis',reply);
      speakReply(reply);
    }catch(e){
      typingEl.classList.remove('show');
      addMsg('jarvis','Apologies, sir. A network error occurred. Please check the connection.');
    }
    sendBtn.disabled=false;
    chatInput.focus();
  }
}

function clearChat(){
  chatHistory=[];
  chatMessages.innerHTML='';
  const welcome=document.createElement('div');
  welcome.className='msg jarvis';
  welcome.innerHTML='<div class="msg-avatar">J</div><div><div class="msg-bubble">Memory cleared. Ready for a fresh session, sir.</div><div class="msg-time">'+fmtTime(new Date())+'</div></div>';
  chatMessages.appendChild(welcome);
  fetch('/memory?action=clear_chat',{method:'POST'}).catch(()=>{});
}

chatInput.addEventListener('keydown',e=>{
  if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();sendMessage();}
});
chatInput.addEventListener('input',function(){
  this.style.height='42px';
  this.style.height=Math.min(this.scrollHeight,100)+'px';
});

// ── LOAD CHAT HISTORY ON PAGE LOAD ──
async function loadChatHistory(){
  try{
    const res=await fetch('/chat-history');
    const data=await res.json();
    if(data.history && Array.isArray(data.history)){
      data.history.forEach(msg=>{
        if(msg.role==='user'){
          addMsg('user',msg.message||msg.content||msg.text||'');
          chatHistory.push({role:'user',content:msg.message||msg.content||msg.text||''});
        }else if(msg.role==='jarvis'||msg.role==='assistant'||msg.role==='model'){
          addMsg('jarvis',msg.message||msg.content||msg.text||'');
          chatHistory.push({role:'assistant',content:msg.message||msg.content||msg.text||''});
        }
      });
    }
  }catch(e){console.log('Chat history load failed:',e.message);}
}
loadChatHistory();

// ── CALENDAR EVENTS (wired to GET /calendar/events) ──
async function fetchCalendarEvents(){
  try{
    const res=await fetch('/calendar/events');
    const events=await res.json();
    const panels=document.querySelectorAll('.right .panel');
    const container=panels[0];
    if(!container)return;
    const title=container.querySelector('.panel-title');
    const viewLink=container.querySelector('.view-link');
    
    if(Array.isArray(events)&&events.length>0){
      container.innerHTML='';
      container.appendChild(title);
      const dotColors=['#ffee00','#00d4ff','#aa44ff','#00ff88','#ff6688'];
      events.forEach((ev,i)=>{
        const item=document.createElement('div');
        item.className='ev-item';
        if(i===events.length-1)item.style.border='none';
        const c=dotColors[i%dotColors.length];
        item.innerHTML='<div class="ev-dot" style="background:'+c+';box-shadow:0 0 5px '+c+'"></div><div><div class="ev-title">'+ev.summary+'</div><div class="ev-time">'+ev.time+'</div></div>';
        container.appendChild(item);
      });
      if(viewLink)container.appendChild(viewLink);
    } else {
      container.innerHTML='';
      container.appendChild(title);
      const item=document.createElement('div');
      item.className='ev-item';
      item.style.border='none';
      item.innerHTML='<div class="ev-dot" style="background:rgba(255,255,255,0.2);"></div><div><div class="ev-title" style="color:rgba(255,255,255,0.5);">No upcoming events scheduled</div></div>';
      container.appendChild(item);
      if(viewLink)container.appendChild(viewLink);
    }
  }catch(e){console.log('Calendar fetch failed, keeping demo data:',e.message);}
}
fetchCalendarEvents();

// ── NEWS (wired to GET /news/latest) ──
async function fetchNews(){
  try{
    const res=await fetch('/news/latest');
    const news=await res.json();
    if(Array.isArray(news)&&news.length>0&&!news[0].title.includes('No Serper')){
      const panels=document.querySelectorAll('.right .panel');
      const newsPanel=panels[1];
      if(!newsPanel)return;
      const title=newsPanel.querySelector('.panel-title');
      const viewLink=newsPanel.querySelector('.view-link');
      newsPanel.innerHTML='';
      newsPanel.appendChild(title);
      news.forEach((item,i)=>{
        const div=document.createElement('div');
        div.className='news-item';
        if(i===news.length-1)div.style.border='none';
        div.innerHTML='<div class="news-txt">'+item.title+'</div><div class="news-ago">'+item.time+'</div>';
        newsPanel.appendChild(div);
      });
      if(viewLink)newsPanel.appendChild(viewLink);
    }
  }catch(e){console.log('News fetch failed, keeping demo data:',e.message);}
}
fetchNews(); setInterval(fetchNews,30*60*1000);

// ── REMINDERS (wired to GET /reminders) ──
async function fetchReminders(){
  try{
    const res=await fetch('/reminders');
    const reminders=await res.json();
    if(Array.isArray(reminders)&&reminders.length>0){
      const panels=document.querySelectorAll('.right .panel');
      const remPanel=panels[2];
      if(!remPanel)return;
      const title=remPanel.querySelector('.panel-title');
      const addBtn=remPanel.querySelector('.add-rem');
      remPanel.innerHTML='';
      remPanel.appendChild(title);
      reminders.forEach((rem,i)=>{
        const item=document.createElement('div');
        item.className='rem-item';
        if(i===reminders.length-1)item.style.border='none';
        item.innerHTML='<div class="rem-chk" onclick="this.classList.toggle(\'done\')"></div><div class="rem-txt">'+(rem.text||rem.message||'')+'</div><div class="rem-time">'+(rem.due_time||rem.time||'')+'</div>';
        remPanel.appendChild(item);
      });
      if(addBtn)remPanel.appendChild(addBtn);
    }
  }catch(e){console.log('Reminders fetch failed, keeping demo data:',e.message);}
}
fetchReminders(); setInterval(fetchReminders,10000);



// ── FILE ATTACHMENT ──
let attachedFile = null;
function handleFileSelection(event){
  const file = event.target.files[0];
  if(!file) return;
  attachedFile = file;
  const preview = document.getElementById('filePreview');
  preview.style.display = 'flex';
  preview.innerHTML = '📎 ' + file.name + ' <span onclick="clearAttachedFile()" style="cursor:pointer;color:#ff6b6b;font-weight:bold;">&times;</span>';
}
function clearAttachedFile(){
  attachedFile = null;
  document.getElementById('fileUploadInput').value = '';
  document.getElementById('filePreview').style.display = 'none';
}

// ── FOCUS MODE (wired to /focus/start, /focus/stop, /focus/status) ──
let focusInterval = null;
async function startFocusMode(){
  const mins = parseInt(document.getElementById('focus-duration').value);
  try{
    const res = await fetch('/focus/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({duration_minutes:mins,block_websites:true})});
    const data = await res.json();
    document.getElementById('focus-start-btn').style.display='none';
    document.getElementById('focus-duration').parentElement.style.display='none';
    document.getElementById('focus-timer').style.display='block';
    document.getElementById('focus-stop-btn').style.display='block';
    document.getElementById('focus-status-text').textContent='Distracting sites blocked · Stay focused, sir.';
    showToast('Focus mode started: '+mins+' minutes');
    speakReply('Focus mode activated for '+mins+' minutes. Distracting websites are now blocked. Stay focused, sir.');
    startFocusTimer(mins*60);
  }catch(e){showToast('Failed to start focus mode');}
}
function startFocusTimer(totalSecs){
  let remaining = totalSecs;
  function update(){
    const m=Math.floor(remaining/60),s=remaining%60;
    document.getElementById('focus-timer').textContent=[m,s].map(v=>String(v).padStart(2,'0')).join(':');
    if(remaining<=0){clearInterval(focusInterval);stopFocusMode();return;}
    remaining--;
  }
  update();
  focusInterval=setInterval(update,1000);
}
async function stopFocusMode(){
  clearInterval(focusInterval);
  try{await fetch('/focus/stop',{method:'POST'});}catch(e){}
  document.getElementById('focus-start-btn').style.display='';
  document.getElementById('focus-duration').parentElement.style.display='';
  document.getElementById('focus-timer').style.display='none';
  document.getElementById('focus-stop-btn').style.display='none';
  document.getElementById('focus-status-text').textContent='Session ended. Well done!';
  showToast('Focus session ended ✓');
}

// ── BRIEFING (loads real data from backend) ──
async function loadBriefing(){
  document.getElementById('briefing-time').textContent=new Date().toLocaleDateString('en-IN',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
  try{
    const wr=await fetch('/weather');const wd=await wr.json();
    document.getElementById('brief-weather').innerHTML=(wd.temp||'--')+' · '+(wd.condition||'--')+'<br><span style="font-size:10px;color:rgba(0,212,255,0.45);">'+(wd.location||'')+'</span>';
  }catch(e){document.getElementById('brief-weather').textContent='Could not load weather.';}
  try{
    const cr=await fetch('/calendar/events');const cd=await cr.json();
    if(Array.isArray(cd)&&cd.length>0){
      document.getElementById('brief-calendar').innerHTML=cd.map(ev=>'• '+ev.summary+' <span style="color:rgba(0,212,255,0.45);">'+ev.time+'</span>').join('<br>');
    }else{document.getElementById('brief-calendar').textContent='No events scheduled today.';}
  }catch(e){document.getElementById('brief-calendar').textContent='Could not load calendar.';}
  try{
    const nr=await fetch('/news/latest');const nd=await nr.json();
    if(Array.isArray(nd)&&nd.length>0){
      document.getElementById('brief-news').innerHTML=nd.map(n=>'• '+n.title).join('<br>');
    }else{document.getElementById('brief-news').textContent='No news available.';}
  }catch(e){document.getElementById('brief-news').textContent='Could not load news.';}
  try{
    const rr=await fetch('/reminders');const rd=await rr.json();
    if(Array.isArray(rd)&&rd.length>0){
      document.getElementById('brief-reminders').innerHTML=rd.map(r=>'• '+(r.text||r.message||'')).join('<br>');
    }else{document.getElementById('brief-reminders').textContent='No active reminders.';}
  }catch(e){document.getElementById('brief-reminders').textContent='Could not load reminders.';}
}
async function speakBriefing(){
  const w=document.getElementById('brief-weather').textContent;
  const c=document.getElementById('brief-calendar').textContent;
  const n=document.getElementById('brief-news').textContent;
  const r=document.getElementById('brief-reminders').textContent;
  const text='Here is your daily briefing sir. Weather: '+w+'. Schedule: '+c+'. Top news: '+n+'. Reminders: '+r;
  speakReply(text);
  showToast('Reading briefing aloud...');
}

// ── WIZ (System Visualization) ──
async function loadWizData(){
  try{
    const res=await fetch('/viz-data');const d=await res.json();
    if(d.uptime_seconds!=null){const h=Math.floor(d.uptime_seconds/3600),m=Math.floor((d.uptime_seconds%3600)/60),s=d.uptime_seconds%60;document.getElementById('wiz-uptime').textContent=[h,m,s].map(v=>String(v).padStart(2,'0')).join(':');}
    document.getElementById('wiz-messages').textContent=d.session_messages||0;
    document.getElementById('wiz-avg-resp').textContent=(d.avg_response_ms||0)+' ms';
    document.getElementById('wiz-gemini').textContent=d.gemini_status==='ok'?'Connected ✓':'Disconnected ✗';
    document.getElementById('wiz-gemini').style.color=d.gemini_status==='ok'?'#00ff88':'#ff4444';
    document.getElementById('wiz-mode').textContent=(d.mode||'--').toUpperCase();
    document.getElementById('wiz-tts').textContent=d.tts_voice||'--';
    document.getElementById('wiz-cache').textContent=(d.tts_cache_count||0)+' files';
    document.getElementById('wiz-memory').textContent=(d.memory_facts_count||0)+' facts';
    // Response time chart
    const chart=document.getElementById('wiz-chart');
    chart.innerHTML='';
    const times=d.response_times_ms||[];
    const maxT=Math.max(...times,100);
    times.forEach(t=>{
      const bar=document.createElement('div');
      const h=Math.max(4,(t/maxT)*70);
      bar.style.cssText='width:14px;height:'+h+'px;background:linear-gradient(to top,rgba(0,212,255,0.3),#00d4ff);border-radius:2px;';
      bar.title=t+'ms';
      chart.appendChild(bar);
    });
  }catch(e){console.log('Wiz data failed:',e.message);}
}

// ── DEBUG ──
async function refreshDebug(){
  try{
    const er=await fetch('/debug-last-error');const ed=await er.json();
    document.getElementById('debug-error').textContent=ed.last_error||'No errors logged.';
  }catch(e){document.getElementById('debug-error').textContent='Could not fetch error log.';}
  try{
    const dr=await fetch('/diagnostics');const dd=await dr.json();
    let html='';
    const items=[['Server','server'],['Gemini','gemini'],['Memory','memory'],['Commands','commands']];
    items.forEach(([label,key])=>{
      const ok=dd[key]==='ok';
      html+='<div>'+label+': <span style="color:'+(ok?'#00ff88':'#ff4444')+';">'+(ok?'✓ Connected':'✗ Failed')+'</span></div>';
    });
    document.getElementById('debug-connections').innerHTML=html;
  }catch(e){document.getElementById('debug-connections').textContent='Could not fetch diagnostics.';}
  try{
    const cr=await fetch('/commands');const cd=await cr.json();
    const cmds=cd.loaded_commands||[];
    document.getElementById('debug-commands').innerHTML=cmds.length>0?cmds.map(c=>'<span style="display:inline-block;padding:2px 8px;margin:2px;background:rgba(0,212,255,0.1);border:1px solid rgba(0,212,255,0.2);border-radius:3px;font-size:10px;">'+c+'</span>').join(''):'No command modules loaded.';
  }catch(e){document.getElementById('debug-commands').textContent='Could not fetch commands.';}
}
async function testSTT(){
  showToast('Testing STT engine...');
  try{
    const res=await fetch('/stt-test');const data=await res.json();
    if(data.success)showToast('STT test passed ✓ '+(data.note||''));
    else showToast('STT test failed: '+(data.error||'unknown'));
  }catch(e){showToast('STT test error: '+e.message);}
}

// ── TAB LOAD HOOKS ──
const _origTabClick = document.querySelectorAll('.nav-tab');
_origTabClick.forEach(t=>{
  t.addEventListener('click',()=>{
    const tab=t.dataset.tab;
    if(tab==='briefing')loadBriefing();
    if(tab==='wiz'){loadWizData();setInterval(loadWizData,5000);}
    if(tab==='debug')refreshDebug();
  });
});

// ── INTERACTIVE CLICKS (Change 6) ──
async function askJarvisAbout(topic){
  let query='';
  if(topic==='weather') query='Tell me about the current weather in detail';
  else if(topic==='briefing') query='Give me a quick daily briefing';
  else query='Tell me about '+topic;
  showToast('Asking Jarvis...');
  try{
    const res=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:query})});
    const data=await res.json();
    if(data.reply){
      let reply = data.reply;
      try {
        let jsonStart = reply.indexOf('{');
        let jsonEnd = reply.lastIndexOf('}');
        if (jsonStart !== -1 && jsonEnd !== -1) {
          let jsonStr = reply.substring(jsonStart, jsonEnd + 1);
          let cmd = JSON.parse(jsonStr);
          if (cmd.type === 'pc_command') {
            reply = reply.substring(0, jsonStart) + reply.substring(jsonEnd + 1);
            reply = reply.trim();
            handlePcCommand(cmd);
            if(!reply) return;
          }
        }
      } catch (e) {}
      speakReply(reply);
      showToast(reply.substring(0,80)+'...');
    }
  }catch(e){showToast('Could not reach Jarvis.');}
}

// ── BOOT SEQUENCE (Safe Swap) ──
(function(){
  const canvas = document.getElementById('matrix');
  const ctx = canvas.getContext('2d');
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;
  const cols = Math.floor(canvas.width / 14);
  const drops = Array(cols).fill(1);
  const chars = '01アイウエオカキクケコサシスセソタチツテトナニヌネノ!@#$%<>[]{}';
  function drawMatrix(){
    ctx.fillStyle='rgba(0,0,0,0.05)';
    ctx.fillRect(0,0,canvas.width,canvas.height);
    drops.forEach((y,i)=>{
      const char=chars[Math.floor(Math.random()*chars.length)];
      ctx.fillStyle=Math.random()>0.95?'#ffffff':'#00ff41';
      ctx.globalAlpha=Math.random()*0.5+0.5;
      ctx.font='13px Courier New';
      ctx.fillText(char,i*14,y*14);
      ctx.globalAlpha=1;
      if(y*14>canvas.height&&Math.random()>0.975)drops[i]=0;
      drops[i]++;
    });
  }
  setInterval(drawMatrix,45);

  const lines=[
    {text:'> INITIALIZING JARVIS CORE SYSTEM...',ok:false,delay:300},
    {text:'> LOADING NEURAL ENGINE',ok:true,delay:500},
    {text:'> CONNECTING TO GEMINI API',ok:true,delay:600},
    {text:'> MEMORY BANKS LOADED',ok:true,delay:500},
    {text:'> SPEECH ENGINE ONLINE',ok:true,delay:500},
    {text:'> VOICE SYNTHESIZER CALIBRATED',ok:true,delay:550},
    {text:'> ALL SYSTEMS OPERATIONAL',ok:false,delay:400},
    {text:'> WELCOME BACK, MASTER.',ok:false,delay:600},
  ];

  const terminal=document.getElementById('boot-terminal');
  const bar=document.getElementById('boot-progress-bar');
  const statusEl=document.getElementById('boot-status');
  const bootRoot=document.getElementById('boot-root');
  let lineIdx=0;
  let backendReady=false;
  let animDone=false;

  function pollHealth(){
    fetch('/health')
      .then(r=>r.json())
      .then(d=>{if(d.status==='ready'){backendReady=true;tryFinish();}else{setTimeout(pollHealth,800);}})
      .catch(()=>setTimeout(pollHealth,1000));
  }
  pollHealth();

  function tryFinish(){
    if(backendReady&&animDone) finishBoot();
  }

  function finishBoot(){
    let f=0;
    const fk=setInterval(()=>{
      bootRoot.style.opacity=f%2===0?'0':'1';
      f++;
      if(f>6){clearInterval(fk);bootRoot.style.display='none';connectWebSocket();}
    },90);
  }

  function typeLine(lineObj,onDone){
    const span=document.createElement('span');
    span.className='t-line';
    terminal.insertBefore(span,terminal.querySelector('.boot-cursor'));
    const full=lineObj.ok?lineObj.text+' ............':lineObj.text;
    let i=0;
    const iv=setInterval(()=>{
      span.textContent=full.slice(0,i+1);
      i++;
      if(i>=full.length){
        clearInterval(iv);
        if(lineObj.ok){const ok=document.createElement('span');ok.className='t-ok';ok.textContent='[OK]';span.appendChild(ok);}
        setTimeout(onDone,80);
      }
    },22);
  }

  function nextLine(){
    if(lineIdx>=lines.length){
      statusEl.textContent='AWAITING BACKEND...';
      if(!backendReady){
        const waitSpan=document.createElement('span');
        waitSpan.className='t-line t-wait';
        waitSpan.textContent='> AWAITING BACKEND CONNECTION...';
        terminal.insertBefore(waitSpan,terminal.querySelector('.boot-cursor'));
      }
      animDone=true;
      tryFinish();
      return;
    }
    const p=Math.round(((lineIdx+1)/lines.length)*100);
    bar.style.width=p+'%';
    statusEl.textContent='LOADING '+p+'%';
    setTimeout(()=>{
      typeLine(lines[lineIdx],()=>{lineIdx++;nextLine();});
    },lines[lineIdx].delay);
  }

  setTimeout(()=>nextLine(),500);
})();

// ── LIVE MODE ──
let isLiveMode = false;
window.addEventListener('load', () => {
    // FIX 4: Set mic-standby class on page load
    const micBtn = document.getElementById('mic-btn');
    if (micBtn) {
        micBtn.classList.add('mic-standby');

        // FIX 1: Create Live Mode button with proper error handling
        const liveBtn = document.createElement('button');
        liveBtn.id = 'live-mode-btn';
        liveBtn.innerText = 'LIVE MODE: OFF';
        liveBtn.style.marginLeft = '10px';
        liveBtn.style.background = 'transparent';
        liveBtn.style.color = '#00d4ff';
        liveBtn.style.border = '1px solid #00d4ff';
        liveBtn.style.cursor = 'pointer';
        liveBtn.style.fontWeight = 'bold';
        
        liveBtn.onclick = async () => {
            console.log('[LIVE MODE] Button clicked, isLiveMode =', isLiveMode);
            try {
                if (!isLiveMode) {
                    liveBtn.innerText = 'CONNECTING...';
                    liveBtn.style.color = '#ffee00';
                    liveBtn.style.borderColor = '#ffee00';
                    const response = await fetch('/live-audio/start', { method: 'POST' });
                    const data = await response.json();
                    console.log('[LIVE MODE] Server response:', data);
                    if (data.success) {
                        isLiveMode = true;
                        liveBtn.innerText = 'LIVE MODE: ON';
                        liveBtn.style.background = 'rgba(0, 255, 65, 0.15)';
                        liveBtn.style.color = '#00ff41';
                        liveBtn.style.borderColor = '#00ff41';
                        showToast('Gemini Live Audio activated!');
                        addLog('[Live] Gemini Live Audio session started', 'success');
                    } else {
                        liveBtn.innerText = 'LIVE MODE: OFF';
                        liveBtn.style.color = '#ff4444';
                        liveBtn.style.borderColor = '#ff4444';
                        liveBtn.style.background = 'transparent';
                        showToast('Live Mode failed: ' + (data.error || 'Unknown error'));
                        addLog('[Live] Failed: ' + (data.error || 'Unknown error'), 'error');
                        // Reset color after 3 seconds
                        setTimeout(() => {
                            liveBtn.style.color = '#00d4ff';
                            liveBtn.style.borderColor = '#00d4ff';
                        }, 3000);
                    }
                } else {
                    const response = await fetch('/live-audio/stop', { method: 'POST' });
                    const data = await response.json();
                    console.log('[LIVE MODE] Stop response:', data);
                    isLiveMode = false;
                    liveBtn.innerText = 'LIVE MODE: OFF';
                    liveBtn.style.background = 'transparent';
                    liveBtn.style.color = '#00d4ff';
                    liveBtn.style.borderColor = '#00d4ff';
                    showToast('Gemini Live Audio stopped');
                    addLog('[Live] Session stopped', 'info');
                }
            } catch (err) {
                console.error('[LIVE MODE] Error:', err);
                liveBtn.innerText = 'LIVE MODE: OFF';
                liveBtn.style.color = '#ff4444';
                liveBtn.style.borderColor = '#ff4444';
                liveBtn.style.background = 'transparent';
                showToast('Live Mode error: ' + err.message);
                addLog('[Live] Error: ' + err.message, 'error');
                setTimeout(() => {
                    liveBtn.style.color = '#00d4ff';
                    liveBtn.style.borderColor = '#00d4ff';
                }, 3000);
            }
        };
        
        micBtn.parentNode.insertBefore(liveBtn, micBtn.nextSibling);
    }
});
