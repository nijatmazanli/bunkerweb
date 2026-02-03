async function refreshBans(){
  try{
    const res = await fetch('/plugin/full_metrics/bans');
    const json = await res.json();
    const div = document.getElementById('bansTable');
    let html = `<h3>Total Bans: ${json.total || 0}</h3>`;
    html += '<table><thead><tr><th>IP</th><th>Count</th></tr></thead><tbody>';
    (json.top||[]).forEach(r=>{ html += `<tr><td>${r.ip}</td><td>${r.count}</td></tr>`; });
    html += '</tbody></table>';
    div.innerHTML = html;
  } catch(e){ console.error('refresh bans', e); }
}

refreshBans(); setInterval(refreshBans, 5000);
