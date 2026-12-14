'use strict';
// Local browser flow. The agent receives no HA access or refresh token.
const el=id=>document.getElementById(id);
const slot='simpleled-setup-v1';
const client=location.origin+'/simpleled-cloud/';
const callback=location.origin+location.pathname;
const expires=600000;
class Stop extends Error {}
function show(title,message){
 el('title').textContent=title;
 el('message').textContent=message;
 el('approve').hidden=true;
 el('home').hidden=false;
}
const encode=bytes=>btoa(String.fromCharCode(...new Uint8Array(bytes))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
const random=()=>encode(crypto.getRandomValues(new Uint8Array(32)));
function valid(at){
 return Number.isFinite(at)&&Date.now()>=at&&Date.now()-at<expires;
}
async function binding(action){
 const response=await fetch('connect/'+action,{method:'POST',headers:{'X-Cloud-Action':'connect'},
  signal:AbortSignal.timeout(6000),redirect:'error',cache:'no-store'});
 if(!response.ok)throw new Stop('Проверьте связь с кабинетом и разрешение удалённого доступа.');
 const b=await response.json();
 if(!/^172\.30\.33\.\d{1,3}$/.test(b.address)||!(/^[a-f0-9]{32}$/).test(b.generation))throw new Stop('Не удалось проверить адрес.');
 return b;
}
async function authorize(initial,mode){
 const state=random(), verifier=random();
 const challenge=encode(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier)));
 sessionStorage.setItem(slot, JSON.stringify({state,verifier,initial,mode,at:Date.now(),callback}));
 location.replace('/auth/authorize?'+new URLSearchParams({client_id:client,redirect_uri:callback,
  state,code_challenge:challenge,code_challenge_method:'S256',response_type:'code'}));
}
async function post(path,fields){
 const response=await fetch(path,{method:'POST',body:new URLSearchParams(fields),cache:'no-store',
  credentials:'omit',redirect:'error',keepalive:true,signal:AbortSignal.timeout(10000)});
 if(!response.ok)throw new Stop('Home Assistant отклонил запрос. Проверьте права администратора.');
 return response;
}
function receive(ws){
 return new Promise((resolve,reject)=>{
  const failed=()=>{clearTimeout(timer);reject(new Error());};
  const timer=setTimeout(failed,8000);
  ws.onerror=ws.onclose=failed;
  ws.onmessage=e=>{clearTimeout(timer);try{resolve(JSON.parse(e.data));}catch{failed();}};
 });
}
async function command(ws,id,type,fields={}){
 ws.send(JSON.stringify({id,type,...fields}));
 const reply=await receive(ws);
 if(reply.type!=='result'||reply.id!==id||reply.success!==true)throw new Stop('Home Assistant отклонил операцию. Проверьте права и настройки сети.');
 return reply.result;
}
const fields=new Set(('server_host server_port cors_allowed_origins use_x_forwarded_for trusted_proxies login_attempts_threshold '+
 'ip_ban_enabled ssl_profile use_x_frame_options ssl_peer_certificate_remote').split(' '));
function plan(snapshot,address){
 if(snapshot.active_config_type!=='stable'||snapshot.pending!==null||snapshot.revert_at!=null||
    !snapshot.stable||snapshot.stable.error||snapshot.stable.error_message)
  throw new Stop('Проверьте незавершённые изменения сети в Home Assistant.');
 const config={...snapshot.stable};
 delete config.created_at;
 delete config.error;
 delete config.error_message;
 const proxies=config.trusted_proxies===undefined?[]:config.trusted_proxies;
 if(config.server_port!==8123)throw new Stop('Автоматическая настройка поддерживает только порт 8123.');
 if(Object.hasOwn(config,'ssl_peer_certificate_remote')&&config.ssl_peer_certificate_remote!==false)
  throw new Stop('Проверьте настройки клиентских сертификатов в Home Assistant. Изменения не внесены.');
 if(Object.keys(config).some(k=>!fields.has(k)))
  throw new Stop('Обнаружены дополнительные параметры HTTP. Автоматическая настройка остановлена.');
 if(
    !Array.isArray(proxies)||proxies.some(p=>typeof p!=='string')||
    (config.use_x_forwarded_for!==undefined&&typeof config.use_x_forwarded_for!=='boolean')||
    (proxies.length&&!config.use_x_forwarded_for))throw new Stop('Эта конфигурация требует отдельной проверки.');
 for(const proxy of proxies){
  if(proxy.includes(':'))continue;
  const [ip,bits='32']=proxy.split('/');
  const number=value=>value.split('.').reduce((n,octet)=>n*256+Number(octet),0);
  const size=2**(32-Number(bits));
  if(Math.floor(number(ip)/size)===Math.floor(number(address)/size))return null;
 }
 return {...config,use_x_forwarded_for:true,trusted_proxies:[...proxies,address+'/32']};
}
function verifyLog(log,address){
 const rows=log.filter(row=>row.name==='homeassistant.components.http.forwarded'&&
  row.message.some(line=>line.includes('untrusted proxy'))).sort((a,b)=>b.timestamp-a.timestamp);
 const row=rows[0];
 if(!row||!valid(row.timestamp*1000)||row.message.length!==1||
    row.message[0]!=='Received X-Forwarded-For header from an untrusted proxy '+address)
  throw new Stop('Нет свежего подтверждения ошибки для этого адреса. Откройте ссылку из кабинета. Если она работает, настройка не нужна.');
}
const after='Проверьте прежний вход и ссылку simpleLED Cloud. Если оба работают, подтвердите изменения в Home Assistant за 5 минут. Иначе дождитесь отката.';
async function configure(ws,flow,send){
 const before=await command(ws,1,'http/config');
 const config=plan(before,flow.initial.address);
 if(flow.mode==='check'){
  const now=await binding('check');
  if(!valid(flow.at)||now.address!==flow.initial.address||now.name!==flow.initial.name||
     now.generation!==flow.initial.generation)throw new Stop('Подключение изменилось. Повторите проверку.');
  return show(config?'Адрес ещё не добавлен':'Адрес уже разрешён',
   now.name+' · '+now.address+'/32. Проверка завершена без изменений и перезапуска.');
 }
 if(flow.mode!=='apply')throw new Stop('Начните проверку заново.');
 if(!config)return show('Настройка не нужна','Адрес уже разрешён. Перезапуска не будет.');
 verifyLog(await command(ws,2,'system_log/list'),flow.initial.address);
 const current=await command(ws,3,'http/config');
 const now=await binding('check');
 if(!valid(flow.at)||JSON.stringify(current)!==JSON.stringify(before)||
    now.address!==flow.initial.address||now.name!==flow.initial.name||now.generation!==flow.initial.generation)
  throw new Stop('Настройки или подключение изменились. Начните заново.');
 send();
 const result=await command(ws,4,'http/config/configure',{config});
 show(result.restart?'Запрошен перезапуск':'Проверьте настройки сети',after);
}
async function finish(params){
 const saved=sessionStorage.getItem(slot);
 sessionStorage.removeItem(slot);
 const flow=JSON.parse(saved||'null');
 if(!flow||!['check','apply'].includes(flow.mode)||!valid(flow.at)||flow.callback!==callback||!flow.state||flow.state!==params.get('state')||!params.get('code'))
  throw new Stop('Вход отменён или время истекло. Настройки не изменены.');
 const response=await post('/auth/token',{grant_type:'authorization_code',code:params.get('code'),client_id:client,code_verifier:flow.verifier});
 const auth=await response.json();
 let ws,sent=false;
 try{
  if(!auth.access_token||!auth.refresh_token)throw new Error();
  el('warning').textContent='Не закрывайте вкладку до завершения проверки и отзыва сессии.';
  ws=new WebSocket('wss://'+location.host+'/api/websocket');
  const hello=await receive(ws);
  if(hello.type!=='auth_required'||!/^2026\.12\.\d+$/.test(hello.ha_version))throw new Stop('Версия Home Assistant не поддерживается.');
  ws.send(JSON.stringify({type:'auth',access_token:auth.access_token}));
  if((await receive(ws)).type!=='auth_ok')throw new Stop('Home Assistant не подтвердил вход.');
  await configure(ws,flow,()=>{sent=true;});
 }catch(error){
  if(sent)show('Не повторяйте запрос',after);
  else throw error;
 }finally{
  ws?.close();
  try{
   if(!auth.refresh_token)throw new Error();
   await post('/auth/revoke',{token:auth.refresh_token});
   el('warning').textContent='';
  }catch{
   el('warning').textContent='Отзыв сессии не подтверждён. После входа удалите сессию simpleled-cloud в профиле Home Assistant → Безопасность.';
  }
 }
}
function failure(error){
 show('Настройка остановлена',error instanceof Stop?error.message:'Не удалось завершить проверку. Проверьте доступность Home Assistant.');
}
async function start(){
 const params=new URLSearchParams(location.search);
 if(location.search)history.replaceState(null,'',location.pathname);
 if(location.protocol!=='https:'||window.top!==window||!/^\/api\/hassio_ingress\/[^/]+\/connect\.html$/.test(location.pathname))
  throw new Stop('Откройте приложение через защищённый вход Home Assistant в браузере.');
 if(params.size)return finish(params);
 const initial=await binding('start');
 show('Удалённый доступ · '+initial.name,'Адрес приложения '+initial.address+'/32. Проверка покажет, доверяет ли ему Home Assistant.');
 el('approve').hidden=false;
 for(const [id,mode] of [['check','check'],['go','apply']]){
  el(id).onclick=()=>{
   el('check').disabled=el('go').disabled=true;
   return authorize(initial,mode).catch(failure);
  };
 }
}
start().catch(failure);
