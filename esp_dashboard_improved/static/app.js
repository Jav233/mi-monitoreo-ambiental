const MIN_T = 18, MAX_T = 24;
const chartA = new Chart(document.getElementById('chartA').getContext('2d'), {
  type: 'line',
  data: {
    labels: [],
    datasets: [
      { label:'Sensor1 (°C)', data: [], borderColor: 'rgba(46,125,50,0.9)', tension:0.35, fill:'start', backgroundColor: 'rgba(46,125,50,0.08)', pointRadius:3 },
      { label:'Min', data: [], borderColor: 'rgba(33,150,243,0.4)', borderDash:[6,6], pointRadius:0, fill:false },
      { label:'Max', data: [], borderColor: 'rgba(244,67,54,0.4)', borderDash:[6,6], pointRadius:0, fill:false }
    ]
  },
  options: { animation:false, plugins:{legend:{display:false}}, scales:{ y:{ suggestedMin: 10, suggestedMax: 40 } } }
});
const chartB = new Chart(document.getElementById('chartB').getContext('2d'), {
  type: 'line',
  data: {
    labels: [],
    datasets: [
      { label:'Sensor2 (°C)', data: [], borderColor: 'rgba(33,103,217,0.9)', tension:0.35, fill:'start', backgroundColor: 'rgba(33,103,217,0.08)', pointRadius:3 },
      { label:'Min', data: [], borderColor: 'rgba(33,150,243,0.4)', borderDash:[6,6], pointRadius:0, fill:false },
      { label:'Max', data: [], borderColor: 'rgba(244,67,54,0.4)', borderDash:[6,6], pointRadius:0, fill:false }
    ]
  },
  options: { animation:false, plugins:{legend:{display:false}}, scales:{ y:{ suggestedMin: 10, suggestedMax: 40 } } }
});

async function refresh(){
  try {
    const r = await fetch('/api/latest');
    const data = await r.json();
    // fill charts and UI
    data.forEach(group=>{
      const rows = group.rows;
      const labels = rows.map(r=>new Date(r.timestamp).toLocaleTimeString());
      const temps = rows.map(r=>Number(r.temperatura));
      const mins = rows.map(_=>MIN_T);
      const maxs = rows.map(_=>MAX_T);
      if(group.sensor==='sensor1'){
        chartA.data.labels = labels;
        chartA.data.datasets[0].data = temps;
        chartA.data.datasets[1].data = mins;
        chartA.data.datasets[2].data = maxs;
        chartA.update();
        if(temps.length){
          const last = temps[temps.length-1];
          document.getElementById('t1_value').innerText = last.toFixed(1) + ' °C';
          document.getElementById('h1_value').innerText = (rows[rows.length-1].humedad||'--') + ' %';
          updateThermo('mercury1', last);
          // color change
          chartA.data.datasets[0].borderColor = (last<MIN_T||last>MAX_T)?'rgba(217,67,50,0.95)':'rgba(46,125,50,0.95)';
        }
      } else {
        chartB.data.labels = labels;
        chartB.data.datasets[0].data = temps;
        chartB.data.datasets[1].data = mins;
        chartB.data.datasets[2].data = maxs;
        chartB.update();
        if(temps.length){
          const last = temps[temps.length-1];
          document.getElementById('t2_value').innerText = last.toFixed(1) + ' °C';
          document.getElementById('h2_value').innerText = (rows[rows.length-1].humedad||'--') + ' %';
          updateThermo('mercury2', last);
          chartB.data.datasets[0].borderColor = (last<MIN_T||last>MAX_T)?'rgba(217,67,50,0.95)':'rgba(33,103,217,0.95)';
        }
      }
    });

    // build history table nicely (last 200)
    const raw = await fetch('/api/raw').then(r=>r.json());
    const tail = raw.slice(-200).reverse();
    const table = buildTable(tail);
    document.getElementById('historyTable').innerHTML = table;
  } catch(e){
    console.log('refresh err', e);
  }
}

function buildTable(rows){
  if(!rows.length) return '<div class="muted">Sin datos aún</div>';
  let html = '<table><thead><tr><th>Fecha / Hora</th><th>Sensor</th><th>Temp (°C)</th><th>Humedad (%)</th></tr></thead><tbody>';
  rows.forEach(r=>{
    let cls = (r.temperatura<MIN_T||r.temperatura>MAX_T)?'out':'in';
    html += `<tr class="${cls}"><td>${new Date(r.timestamp).toLocaleString()}</td><td>${r.sensor}</td><td>${Number(r.temperatura).toFixed(1)}</td><td>${Number(r.humedad).toFixed(1)}</td></tr>`;
  });
  html += '</tbody></table>';
  return html;
}

function updateThermo(id, temp){
  const maxh = 180;
  const minTemp = -10, maxTemp = 50;
  let h = Math.max(0, Math.min(maxh, ( (temp - minTemp) / (maxTemp - minTemp) ) * maxh ));
  const baseY = 200;
  const y = baseY - h;
  const height = h;
  const el = document.getElementById(id);
  if(el){
    el.setAttribute('y', String(y));
    el.setAttribute('height', String(height));
  }
}

function exportRange(format){
  const startEl = document.getElementById('start').value;
  const endEl = document.getElementById('end').value;
  const start = startEl ? new Date(startEl).toISOString() : '';
  const end = endEl ? new Date(endEl).toISOString() : '';
  const url = `/api/export?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}&format=${format}`;
  window.location = url;
}

setInterval(refresh, 3000);
refresh();
