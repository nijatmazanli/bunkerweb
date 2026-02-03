/* Simple UI polling script that fetches metrics and renders Chart.js charts.
   Auto-refreshes every 5 seconds. */

const POLL_INTERVAL_MS = 5000;

async function fetchJson(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error('Network response not ok');
  return res.json();
}

function tsToLabel(minute_ts) {
  const d = new Date(minute_ts * 60 * 1000);
  return d.toISOString().substr(11, 8);
}

let rpmChart, statusChart;

async function render() {
  try {
    const end = new Date().toISOString();
    const start = new Date(Date.now() - 5 * 60 * 1000).toISOString();

    // requests per minute
    const rpm = await fetchJson(`/plugin/graph_metrics/metrics/history?metric=requests_per_minute&start=${start}&end=${end}&resolution=minute`);
    const labels = rpm.series.map(s => tsToLabel(s.minute_ts));
    const data = rpm.series.map(s => s.count);
    if (!rpmChart) {
      const ctx = document.getElementById('rpmChart').getContext('2d');
      rpmChart = new Chart(ctx, {
        type: 'line',
        data: { labels, datasets: [{ label: 'requests/min', data, borderColor: 'blue', tension: 0.3 }] },
        options: { responsive: true }
      });
    } else {
      rpmChart.data.labels = labels;
      rpmChart.data.datasets[0].data = data;
      rpmChart.update();
    }

    // status codes (2xx,4xx,5xx)
    const s2 = await fetchJson(`/plugin/graph_metrics/metrics/history?metric=status_2xx&start=${start}&end=${end}&resolution=minute`);
    const s4 = await fetchJson(`/plugin/graph_metrics/metrics/history?metric=status_4xx&start=${start}&end=${end}&resolution=minute`);
    const s5 = await fetchJson(`/plugin/graph_metrics/metrics/history?metric=status_5xx&start=${start}&end=${end}&resolution=minute`);
    const sum2 = s2.series.reduce((acc, x) => acc + x.count, 0);
    const sum4 = s4.series.reduce((acc, x) => acc + x.count, 0);
    const sum5 = s5.series.reduce((acc, x) => acc + x.count, 0);

    if (!statusChart) {
      const ctx2 = document.getElementById('statusChart').getContext('2d');
      statusChart = new Chart(ctx2, {
        type: 'bar',
        data: { labels: ['2xx','4xx','5xx'], datasets: [{ label: 'count', data: [sum2,sum4,sum5], backgroundColor: ['#4caf50','#ff9800','#f44336'] }] },
        options: { responsive: true }
      });
    } else {
      statusChart.data.datasets[0].data = [sum2,sum4,sum5];
      statusChart.update();
    }

    // Top IPs: we fetch several IP metrics (not ideal, but simple)
    // In a full implementation we'd have a sorted set; here we try a few common keys.
    const ips = ['client_ip_127.0.0.1','client_ip_::1'];
    const ipCounts = [];
    for (const ip of ips) {
      try {
        const res = await fetchJson(`/plugin/graph_metrics/metrics/history?metric=${ip}&start=${start}&end=${end}&resolution=minute`);
        const total = res.series.reduce((a,x)=>a+x.count,0);
        ipCounts.push({ ip: ip.replace('client_ip_',''), count: total });
      } catch (e) {
        // ignore
      }
    }
    const tbody = document.querySelector('#topIps tbody');
    tbody.innerHTML = '';
    ipCounts.sort((a,b)=>b.count-a.count).forEach(row=>{
      const tr = document.createElement('tr');
      tr.innerHTML = `<td>${row.ip}</td><td>${row.count}</td>`;
      tbody.appendChild(tr);
    });

  } catch (err) {
    console.error('Failed to render graphs', err);
  }
}

render();
setInterval(render, POLL_INTERVAL_MS);
