const $ = id => document.getElementById(id);
let accessToken='', authMode=false;
function notice(text, error=false){$('notice').textContent=text;$('notice').classList.toggle('error',error);}
async function api(path, method='GET', body){
  const headers={'Content-Type':'application/json'};
  if($('token').value) headers['X-Admin-Token']=$('token').value;
  if(accessToken) headers.Authorization='Bearer '+accessToken;
  const r=await fetch('/api/'+path,{method,headers,...(body?{body:JSON.stringify(body)}:{})});
  if(!r.ok){let message='HTTP '+r.status;try{const d=await r.json();message=typeof d.detail==='string'?d.detail:JSON.stringify(d.detail);}catch{}throw new Error(message);}
  return {data:r.status===204?null:await r.json(),cache:r.headers.get('X-Cache')};
}
function el(tag,text,className){const e=document.createElement(tag);e.textContent=text;if(className)e.className=className;return e;}
function button(text,action,className='secondary'){const b=el('button',text,className);b.type='button';b.onclick=()=>run(action);return b;}
async function run(fn){try{await fn();}catch(e){notice(e.message,true);}}
let currentTracks=[];
async function loadCatalog(){
  const result=await api('catalog/tracks?q='+encodeURIComponent($('query').value));currentTracks=result.data;
  $('tracks').replaceChildren();
  currentTracks.forEach((t,i)=>{
    const row=el('div','','track'),info=el('div','','track-info'),actions=el('div','','track-actions');
    info.append(el('strong',t.title),el('span',t.artist+' / '+t.genre+' / '+t.duration_seconds+' с'));
    actions.append(button('+ В плейлист',async()=>{
      const p=$('playlist-select').value;if(!p)throw new Error('Сначала создайте или выберите плейлист');
      await api(`playlists/playlists/${p}/tracks/${t.id}`,'POST');await loadMembers();
      notice('Трек добавлен в плейлист.');
    }));
    actions.append(button('Изменить',async()=>{
      const title=prompt('Название трека',t.title);if(title===null)return;
      await api('catalog/tracks/'+t.id,'PUT',{...t,title});await loadCatalog();notice('Трек изменён.');
    },'text-button'));
    actions.append(button('Удалить',async()=>{
      if(!confirm('Удалить «'+t.title+'» из каталога?'))return;
      await api('catalog/tracks/'+t.id,'DELETE');await loadCatalog();await loadStats();notice('Трек удалён из каталога.');
    },'danger'));
    row.append(el('span',String(i+1).padStart(2,'0'),'track-number'),info,actions);$('tracks').append(row);
  });
  if(!currentTracks.length)$('tracks').append(el('p','Треки не найдены.'));
}
async function loadPlaylists(){const selected=$('playlist-select').value;const {data}=await api('playlists/playlists');$('playlist-select').replaceChildren();data.forEach(p=>{const o=el('option',p.name);o.value=p.id;$('playlist-select').append(o);});if(selected)$('playlist-select').value=selected;if(!$('playlist-select').value&&data.length)$('playlist-select').value=data[0].id;await loadMembers();}
async function loadMembers(){const p=$('playlist-select').value;$('members').replaceChildren();if(!p)return;const {data}=await api(`playlists/playlists/${p}/tracks`);data.forEach(t=>{const row=el('div','','member');row.append(el('span',t.title_snapshot),button('Убрать',async()=>{await api(`playlists/playlists/${p}/tracks/${t.track_id}`,'DELETE');await loadMembers();notice('Трек убран из плейлиста.');},'danger'));$('members').append(row);});if(!data.length)$('members').append(el('p','Пока нет композиций.','hint'));}
async function loadStats(){const {data}=await api('catalog/statistics');$('statistics').replaceChildren();data.slice(0,5).forEach(t=>$('statistics').append(el('li',t.title+' — '+t.additions)));}
$('search').onsubmit=e=>{e.preventDefault();run(async()=>{await loadCatalog();notice('Каталог загружен.');});};
$('playlist-form').onsubmit=e=>{e.preventDefault();run(async()=>{const {data}=await api('playlists/playlists','POST',{name:$('playlist-name').value});await loadPlaylists();$('playlist-select').value=data.id;await loadMembers();$('playlist-form').reset();notice('Плейлист создан.');});};
$('playlist-select').onchange=()=>run(loadMembers);
$('refresh-stats').onclick=()=>run(loadStats);
$('track-form').onsubmit=e=>{e.preventDefault();run(async()=>{const d=Object.fromEntries(new FormData(e.target));d.duration_seconds=Number(d.duration_seconds);await api('catalog/tracks','POST',d);e.target.reset();await loadCatalog();notice('Трек создан.');});};
$('login-form').onsubmit=e=>{e.preventDefault();run(async()=>{
  const {data}=await api('auth/login','POST',{username:$('username').value,password:$('password').value});
  accessToken=data.access_token;$('password').value='';$('account-status').textContent=$('username').value+' · '+data.role;
  $('login-form').hidden=true;$('logout').hidden=false;
  await Promise.all([loadCatalog(),loadPlaylists()]);notice('Вход выполнен.');
});};
$('logout').onclick=()=>{accessToken='';$('login-form').hidden=false;$('logout').hidden=true;$('account-status').textContent='Вы вышли.';$('tracks').replaceChildren();$('members').replaceChildren();$('statistics').replaceChildren();};
run(async()=>{
  const response=await fetch('/api/auth/hello');authMode=response.ok && (response.headers.get('content-type')||'').includes('application/json');
  if(authMode){$('account').hidden=false;$('legacy-token').hidden=true;$('legacy-hint').textContent='Изменять каталог могут пользователи с правом catalog:write.';notice('Войдите в свою учётную запись.');}
  else{await Promise.all([loadCatalog(),loadPlaylists(),loadStats()]);notice('Готово.');}
});
