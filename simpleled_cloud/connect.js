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

}
const encode=bytes=>btoa(String.fromCharCode(...new Uint8Array(bytes))).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
const random=()=>encode(crypto.getRandomValues(new Uint8Array(32)));
function valid(at){
 return Number.isFinite(at)&&Date.now()>=at&&Date.now()-at<expires;
}
async function binding(action){
 const response=await fetch('connect/'+action,{method:'POST',headers:{'X-Cloud-Action':'connect'},
  signal:AbortSignal.timeout(6000),redirect:'error',cache:'no-store'});
 if(!response.ok)throw new Stop('Check your dashboard connection and remote access permission.');
 const b=await response.json();
 if(!/^172\.30\.33\.\d{1,3}$/.test(b.address)||!(/^[a-f0-9]{32}$/).test(b.generation))throw new Stop('Could not verify the address.');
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
 if(!response.ok)throw new Stop('Home Assistant rejected the request. Check your administrator permissions.');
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
 if(reply.type!=='result'||reply.id!==id||reply.success!==true)throw new Stop('Home Assistant rejected the operation. Check your permissions and network settings.');
 return reply.result;
}
const fields=new Set(('server_host server_port cors_allowed_origins use_x_forwarded_for trusted_proxies login_attempts_threshold '+
 'ip_ban_enabled ssl_profile use_x_frame_options ssl_peer_certificate_remote').split(' '));
function plan(snapshot,address){
 if(snapshot.active_config_type!=='stable'||snapshot.pending!==null||snapshot.revert_at!=null||
    !snapshot.stable||snapshot.stable.error||snapshot.stable.error_message)
  throw new Stop('Check for pending network changes in Home Assistant.');
 const config={...snapshot.stable};
 delete config.created_at;
 delete config.error;
 delete config.error_message;
 const proxies=config.trusted_proxies===undefined?[]:config.trusted_proxies;
 if(![80,8123].includes(config.server_port))throw new Stop('Automatic setup supports HTTP ports 80 and 8123 only.');
 if(Object.hasOwn(config,'ssl_peer_certificate_remote')&&config.ssl_peer_certificate_remote!==false)
  throw new Stop('Check client certificate settings in Home Assistant. No changes were made.');
 if(Object.keys(config).some(k=>!fields.has(k)))
  throw new Stop('Additional HTTP settings detected. Automatic setup has stopped.');
 if(
    !Array.isArray(proxies)||proxies.some(p=>typeof p!=='string')||
    (config.use_x_forwarded_for!==undefined&&typeof config.use_x_forwarded_for!=='boolean')||
    (proxies.length&&!config.use_x_forwarded_for))throw new Stop('This configuration needs a separate review.');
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
  throw new Stop('No recent matching error was found. Open the dashboard link. If it works, no setup is needed.');
}
const after='Test your original login and the simpleLED Cloud link. If both work, confirm the changes in Home Assistant within five minutes. Otherwise wait for rollback.';
async function configure(ws,flow,send){
 const before=await command(ws,1,'http/config');
 const config=plan(before,flow.initial.address);
 if(flow.mode==='check'){
  const now=await binding('check');
  if(!valid(flow.at)||now.address!==flow.initial.address||now.name!==flow.initial.name||
     now.generation!==flow.initial.generation)throw new Stop('The connection changed. Run the check again.');
  return show(config?'Address not yet trusted':'Address already trusted',
   now.name+' · '+now.address+'/32. Check complete. No changes or restart.');
 }
 if(flow.mode!=='apply')throw new Stop('Start the check again.');
 if(!config)return show('No setup needed','The address is already trusted. Home Assistant will not restart.');
 verifyLog(await command(ws,2,'system_log/list'),flow.initial.address);
 const current=await command(ws,3,'http/config');
 const now=await binding('check');
 if(!valid(flow.at)||JSON.stringify(current)!==JSON.stringify(before)||
    now.address!==flow.initial.address||now.name!==flow.initial.name||now.generation!==flow.initial.generation)
  throw new Stop('The settings or connection changed. Start again.');
 send();
 const result=await command(ws,4,'http/config/configure',{config});
 show(result.restart?'Restart requested':'Check network settings',after);
}
async function finish(params){
 const saved=sessionStorage.getItem(slot);
 sessionStorage.removeItem(slot);
 const flow=JSON.parse(saved||'null');
 if(!flow||!['check','apply'].includes(flow.mode)||!valid(flow.at)||flow.callback!==callback||!flow.state||flow.state!==params.get('state')||!params.get('code'))
  throw new Stop('Sign-in was cancelled or timed out. No settings were changed.');
 const response=await post('/auth/token',{grant_type:'authorization_code',code:params.get('code'),client_id:client,code_verifier:flow.verifier});
 const auth=await response.json();
 let ws,sent=false;
 try{
  if(!auth.access_token||!auth.refresh_token)throw new Error();
  el('warning').textContent='Keep this window open until the check and session revocation finish.';
  ws=new WebSocket('wss://'+location.host+'/api/websocket');
  const hello=await receive(ws);
  if(hello.type!=='auth_required'||!/^2026\.12\.\d+$/.test(hello.ha_version))throw new Stop('Unsupported Home Assistant version.');
  ws.send(JSON.stringify({type:'auth',access_token:auth.access_token}));
  if((await receive(ws)).type!=='auth_ok')throw new Stop('Home Assistant did not confirm sign-in.');
  await configure(ws,flow,()=>{sent=true;});
 }catch(error){
  if(sent)show('Do not repeat the request',after);
  else throw error;
 }finally{
  ws?.close();
  try{
   if(!auth.refresh_token)throw new Error();
   await post('/auth/revoke',{token:auth.refresh_token});
   el('warning').textContent='';
  }catch{
   el('warning').textContent='Session revocation could not be confirmed. Remove the simpleled-cloud session in your Home Assistant profile under Security.';
  }
 }
}
function failure(error){
 show('Setup stopped',error instanceof Stop?error.message:'Could not complete the check. Make sure Home Assistant is available.');
}
async function start(){
 const params=new URLSearchParams(location.search);
 if(location.search)history.replaceState(null,'',location.pathname);
 if(location.protocol!=='https:'||window.top!==window||!/^\/api\/hassio_ingress\/[^/]+\/connect\.html$/.test(location.pathname))
  throw new Stop('Open simpleLED Cloud from Home Assistant over HTTPS, then select Set up access.');
 if(params.size)return finish(params);
 const initial=await binding('start');
 show('Remote access · '+initial.name,'App address '+initial.address+'/32. Check whether Home Assistant trusts this address.');
 el('approve').hidden=false;
 for(const [id,mode] of [['check','check'],['go','apply']]){
  el(id).onclick=()=>{
   el('check').disabled=el('go').disabled=true;
   return authorize(initial,mode).catch(failure);
  };
 }
}
start().catch(failure).finally(()=>{el('home').hidden=false;});
