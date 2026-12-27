// Fill size and sha256 only after publishing the final installer.
const RELEASE = {
  version: '1.3.0',
  download_url: 'https://github.com/ReisFurkaen/zerotouch-releases/releases/download/v1.3.0/ZeroTouch_Setup.exe',
  size: 0, sha256: '',
  notes: {
    tr: 'ZeroTouch artık açık kaynaklı. Tek ve çift el kontrolü, jest editörü, uygulama profilleri, işlem tekerleği ve sanal klavye herkese açık.',
    en: 'ZeroTouch is now open source. Everyone can use one or two hands, the gesture editor, app profiles, quick wheel and on-screen keyboard.'
  }
};
const headers = {'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'};
const reply = (data,status=200) => new Response(JSON.stringify(data),{status,headers});

export default {async fetch(request,env) {
  const {pathname} = new URL(request.url);
  if (!['/','/health','/version'].includes(pathname)) return reply({error:'Not found'},404);
  if (request.method !== 'GET') return new Response(null,{status:405,headers:{Allow:'GET'}});
  if (pathname !== '/version') return reply({status:'ZeroTouch Updates Online'});
  if (!Number.isSafeInteger(RELEASE.size) || RELEASE.size<=0 || !/^[0-9a-f]{64}$/.test(RELEASE.sha256))
    return reply({update_available:false});
  const manifest_json=JSON.stringify({purpose:'zerotouch-update-v1',...RELEASE});
  try {
    const signature=await sign(manifest_json,env.ED25519_PRIVATE_KEY_HEX);
    return reply({version:RELEASE.version,download_url:RELEASE.download_url,manifest_json,signature});
  } catch {
    return reply({error:'Update signing unavailable'},503);
  }
}};
async function sign(text,hex) {
  if(typeof hex!=='string'||!/^[0-9a-f]{64}$/i.test(hex))throw new Error('Invalid signing configuration');
  const prefix=new Uint8Array([0x30,0x2e,0x02,0x01,0x00,0x30,0x05,0x06,0x03,0x2b,0x65,0x70,0x04,0x22,0x04,0x20]);
  const raw=Uint8Array.from(hex.match(/.{2}/g),s=>parseInt(s,16));const bytes=new Uint8Array(48);bytes.set(prefix);bytes.set(raw,16);
  const key=await crypto.subtle.importKey('pkcs8',bytes,{name:'Ed25519'},false,['sign']);
  const sig=await crypto.subtle.sign('Ed25519',key,new TextEncoder().encode(text));
  return Array.from(new Uint8Array(sig),b=>b.toString(16).padStart(2,'0')).join('');
}
