const POLL_MS = 5000;

async function fetchJson(path){
  const r = await fetch(path);
  if(!r.ok) throw new Error('fetch failed');
  return r.json();
}

function tsLabel(min){ return new Date(min*60*1000).toISOString().substr(11,8); }

let rpmChart, statusChart, modChart, crowdChart;

async function render(){
  try{
    const end = new Date().toISOString();
    const start = new Date(Date.now()-5*60*1000).toISOString();
    const rpm = await fetchJson(`/plugin/full_metrics/traffic?metric=requests_per_minute&start=${start}&end=${end}`);
    const labels = rpm.series.map(s=>tsLabel(s.minute));
    const data = rpm.series.map(s=>s.count);
    if(!rpmChart){
      const ctx = document.getElementById('rpmChart').getContext('2d');
      rpmChart = new Chart(ctx, { type:'line', data:{labels, datasets:[{label:'requests/min', data}]}});
    } else { rpmChart.data.labels=labels; rpmChart.data.datasets[0].data=data; rpmChart.update(); }

    const status2 = await fetchJson(`/plugin/full_metrics/traffic?metric=status_2xx&start=${start}&end=${end}`);
    const status3 = await fetchJson(`/plugin/full_metrics/traffic?metric=status_3xx&start=${start}&end=${end}`);
    const status4 = await fetchJson(`/plugin/full_metrics/traffic?metric=status_4xx&start=${start}&end=${end}`);
    const status5 = await fetchJson(`/plugin/full_metrics/traffic?metric=status_5xx&start=${start}&end=${end}`);
    const sum2 = status2.series.reduce((a,s)=>a+s.count,0);
    const sum3 = status3.series.reduce((a,s)=>a+s.count,0);
    const sum4 = status4.series.reduce((a,s)=>a+s.count,0);
    const sum5 = status5.series.reduce((a,s)=>a+s.count,0);
    if(!statusChart){
      const ctx2 = document.getElementById('statusChart').getContext('2d');
      statusChart = new Chart(ctx2, { type:'bar', data:{labels:['2xx','3xx','4xx','5xx'], datasets:[{label:'count', data:[sum2,sum3,sum4,sum5]}]}});
    } else { statusChart.data.datasets[0].data=[sum2,sum3,sum4,sum5]; statusChart.update(); }

    // ModSecurity and CrowdSec charts (simple single value bars based on totals)
    const mod = await fetchJson(`/plugin/full_metrics/modsecurity?start=${start}&end=${end}`);
    const modTotal = mod.series.reduce((a,s)=>a+s.count,0);
    if(!modChart){ const ctx3=document.getElementById('modChart').getContext('2d'); modChart=new Chart(ctx3,{type:'bar',data:{labels:['modsec'],datasets:[{data:[modTotal]}]}});} else { modChart.data.datasets[0].data=[modTotal]; modChart.update(); }

    const crowd = await fetchJson(`/plugin/full_metrics/crowdsec?start=${start}&end=${end}`);
    const crowdTotal = crowd.series.reduce((a,s)=>a+s.count,0);
    if(!crowdChart){ const ctx4=document.getElementById('crowdChart').getContext('2d'); crowdChart=new Chart(ctx4,{type:'bar',data:{labels:['crowdsec'],datasets:[{data:[crowdTotal]}]}});} else { crowdChart.data.datasets[0].data=[crowdTotal]; crowdChart.update(); }

  } catch(e){ console.error('render', e); }
}

render(); setInterval(render, POLL_MS);
