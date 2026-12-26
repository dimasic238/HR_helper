// All JSON operations share authentication, timeouts and error reporting.
async function hrApi(path, body, method = body === undefined ? 'GET' : 'POST') {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 20000);
    const headers = {Accept:'application/json'};

    if (body !== undefined && !(body instanceof FormData)) {
        headers['Content-Type']='application/json';
        body=JSON.stringify(body);
    }
    try {
        const response=await fetch('/api/v1/'+path,{method,headers,body,credentials:'same-origin',cache:'no-store',signal:controller.signal});
        const data=await response.json();
        if (!response.ok || !data.success) {
            if(response.status===401 && !path.startsWith('auth/')) location.replace('/login');
            throw Object.assign(new Error(data.error || 'Ошибка запроса'),{status:response.status,code:data.code,requestId:data.request_id});
        }
        return data;
    } catch (e) {
        if(e.name==='AbortError') throw new Error('Время ожидания истекло. Проверьте результат перед повтором.');
        if(e instanceof TypeError) throw new Error('Не удалось связаться с сервером');
        throw e;
    } finally {clearTimeout(timeout);}
}
let toastTimer;
function toast(message,error=false){
    let box=document.getElementById('api-error');
    if(!box){
        box=document.createElement('div');box.id='api-error';box.dataset.testid='api-error';
        document.body.append(box);box.onclick=()=>box.hidden=true;
    }
    clearTimeout(toastTimer);
    box.role=error?'alert':'status';box.dataset.kind=error?'error':'success';
    box.textContent=message;box.hidden=false;
    toastTimer=setTimeout(()=>box.hidden=true,4000);
}
function showFailureMessage(text){toast(text,true);}
function showFailure(error){toast(error.message||'Ошибка запроса',true);}
function saved(url=homePath()){
    sessionStorage.setItem('saved','1');
    location.assign(url);
}
function resetPasswords(){
    document.querySelectorAll('.pw-toggle[aria-pressed=true]').forEach(n=>n.click());
}
document.addEventListener('DOMContentLoaded',()=>{
    for(const input of document.querySelectorAll('input[type=password]')){
        const wrap=document.createElement('div');wrap.className='pw-wrap';
        const button=document.createElement('button');button.type='button';button.className='pw-toggle';
        button.setAttribute('aria-controls',input.id);
        function update(){
            const visible=input.type==='text';
            button.textContent=visible?'Скрыть':'Показать';
            button.setAttribute('aria-label',button.textContent+' пароль');
            button.setAttribute('aria-pressed',String(visible));
        }
        button.onclick=()=>{input.type=input.type==='password'?'text':'password';update();};
        update();input.before(wrap);wrap.append(input,button);
    }
    if(sessionStorage.getItem('saved')){
        sessionStorage.removeItem('saved');toast('Изменения сохранены');
    }
});
document.addEventListener('submit',async e=>{
    const f=e.target;
    if(!f.dataset.api || e.defaultPrevented)return;
    e.preventDefault();
    if(f.dataset.pending)return;
    const input=new FormData(f);
    let payload=input;
    if(f.dataset.api==='auth/login')payload=Object.fromEntries(input);
    if(f.dataset.api==='tests/drafts')payload={num_questions:Number(input.get('num_questions'))};
    f.dataset.pending='true';
    const button=f.querySelector('[type=submit]');
    if(button)button.disabled=true;
    try {
        const data=await hrApi(f.dataset.api,payload);
        location.assign(f.dataset.api==='auth/login'?'/'+data.user.role:f.dataset.api==='tests/drafts'?'/edit_test?test_id='+data.test_id:'/');
    }catch(error){showFailure(error);}
    finally{delete f.dataset.pending;if(button)button.disabled=false;}
});
document.addEventListener('click',async e=>{
    const link=e.target.closest('a[href="/logout"]');
    if(!link)return;
    e.preventDefault();
    try {const response=await hrApi('auth/logout',{});location.replace('/');}
    catch(error){showFailure(error);}
});
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});

async function showMaps(grid,manage){
    try{
        await identityReady;const {maps}=await hrApi('maps');
        if(!maps.length)grid.textContent='Доступных карт пока нет';
        for(const m of maps){
            const card=document.createElement('article');card.className='map-card';
            const name=document.createElement('h3');name.textContent=m.name;
            const image=document.createElement('img');image.alt=m.name;image.className='map-image';image.style.maxWidth='100%';
            const actions=document.createElement('div');actions.className='map-actions';
            function control(title,href,cls=''){
                const node=document.createElement(href?'a':'button');node.className='button '+cls;node.dataset.mapId=m.id;
                node.textContent=title;if(href)node.href=href;actions.append(node);
            }
            if(manage && ['hr','admin'].includes(document.body.dataset.role))control('Редактировать','/edit_map/'+m.id);
            control('Просмотр','/view_map/'+m.id);
            if(manage && document.body.dataset.role==='hr'){
                control('Доступ',null,'manage-access');control('Удалить',null,'delete-map');
            }
            card.append(name,image,actions);grid.append(card);
            const observer=new IntersectionObserver(entries=>{
                if(!entries.some(entry=>entry.isIntersecting))return;
                observer.disconnect();
                hrApi('maps/'+m.id).then(data=>image.src=data.map.image_data).catch(showFailure);
            });
            observer.observe(card);
        }
    }catch(error){showFailure(error);}
}

const rails={"admin": "<aside class=\"rail\" data-testid=\"sidebar\">\n<a href=\"/admin\" class=\"brand\"><i>H</i>HR Helper</a>\n<small>Рабочее пространство</small>\n<a data-section=\"overview\" data-testid=\"nav-overview\" href=\"/admin#overview\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z\"/></svg>Обзор</a>\n<a data-section=\"people\" data-testid=\"nav-people\" href=\"/admin#people\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M16 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q6 3 0 7 M18 14q4 1 4 6\"/></svg>Пользователи</a>\n<a data-section=\"teams\" data-testid=\"nav-teams\" href=\"/admin#teams\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M16 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q6 3 0 7 M18 14q4 1 4 6\"/></svg>HR и кандидаты</a>\n<a data-section=\"history\" data-testid=\"nav-history\" href=\"/admin#history\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M5 4h14v17H5z M9 2h6v4H9z M8 13l3 3 5-6\"/></svg>Тесты и резюме</a>\n<a data-section=\"candidates\" data-testid=\"nav-candidates\" href=\"/admin#candidates\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M16 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q6 3 0 7 M18 14q4 1 4 6\"/></svg>Мои кандидаты</a>\n<a data-section=\"resumes\" data-testid=\"nav-resumes\" href=\"/admin#resumes\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M5 4h14v17H5z M9 2h6v4H9z M8 13l3 3 5-6\"/></svg>Анкеты кандидатов</a>\n<a data-section=\"tests\" data-testid=\"nav-tests\" href=\"/admin#tests\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M5 4h14v17H5z M9 2h6v4H9z M8 13l3 3 5-6\"/></svg>Тесты</a>\n<a data-section=\"results\" data-testid=\"nav-results\" href=\"/admin#results\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M4 20V10 M12 20V4 M20 20v-7\"/></svg>Результаты</a>\n<a data-section=\"maps\" data-testid=\"nav-maps\" href=\"/admin#maps\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15\"/></svg>Карты офиса</a>\n<a data-section=\"audit\" data-testid=\"nav-audit\" href=\"/admin#audit\"><svg width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\"><path d=\"M12 2 3 6v6q0 6 9 10 9-4 9-10V6Z M8 12l3 3 5-6\"/></svg>Аудит и безопасность</a>\n<div class=\"account\"><strong></strong><a data-testid=\"logout\" href=\"/logout\">Выйти из аккаунта</a></div>\n</aside>", "hr": "<aside class=\"rail\" data-testid=\"sidebar\">\n<a href=\"/hr\" class=\"brand\"><i>H</i>HR Helper</a>\n<small>Рабочее пространство</small>\n\n<a data-section=\"candidates\" data-testid=\"nav-candidates\" href=\"/hr#candidates\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M16 21v-2a5 5 0 0 0-5-5H8a5 5 0 0 0-5 5v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q6 3 0 7 M18 14q4 1 4 6\"/></svg>Мои кандидаты</a>\n<a data-section=\"resumes\" data-testid=\"nav-resumes\" href=\"/hr#resumes\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M5 4h14v17H5z M9 2h6v4H9z M8 13l3 3 5-6\"/></svg>Анкеты кандидатов</a>\n<a data-section=\"tests\" data-testid=\"nav-tests\" href=\"/hr#tests\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M5 4h14v17H5z M9 2h6v4H9z M8 13l3 3 5-6\"/></svg>Тесты</a>\n<a data-section=\"results\" data-testid=\"nav-results\" href=\"/hr#results\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M4 20V10 M12 20V4 M20 20v-7\"/></svg>Результаты</a>\n<a data-section=\"maps\" data-testid=\"nav-maps\" href=\"/hr#maps\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3z M9 3v15 M15 6v15\"/></svg>Карты офиса</a><a data-section=\"reports\" data-testid=\"nav-reports\" href=\"/hr#reports\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M4 20V10 M12 20V4 M20 20v-7\"/></svg>Отчёты</a>\n<a data-section=\"notes\" data-testid=\"nav-notes\" href=\"/hr#notes\"><svg aria-hidden=\"true\" width=\"18\" height=\"18\" viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.7\" stroke-linejoin=\"round\"><path d=\"M5 4h14v17H5z M9 2h6v4H9z M8 13l3 3 5-6\"/></svg>Заметки</a>\n<div class=\"account\"><strong></strong><a data-testid=\"logout\" href=\"/logout\">Выйти из аккаунта</a></div>\n</aside>"};

const rawId=new URLSearchParams(location.search).get('test_id') || location.pathname.match(/\/(\d+)$/)?.[1];
const resourceId=/^\d+$/.test(rawId)?rawId:'';
function homePath(){return '/'+(document.body.dataset.role||'');}
const identityReady=(async()=>{
 if(['/','/login','/register','/logout'].includes(location.pathname))return;
 try{
  const {user}=await hrApi('auth/me');
  if(document.readyState==='loading')await new Promise(r=>document.addEventListener('DOMContentLoaded',r,{once:true}));
  document.body.dataset.role=user.role;
  if(['/admin','/hr','/employee','/candidate'].includes(location.pathname)&&location.pathname!==homePath())return location.replace(homePath());
  const nav=document.getElementById('navigation');
  if(nav && rails[user.role])nav.outerHTML=rails[user.role];
  document.querySelectorAll('.account strong,.user-name').forEach(n=>n.textContent=[user.name,user.surname,user.phone].filter(Boolean).join(' '));
  document.querySelectorAll('[data-home],.back-home').forEach(n=>n.href=homePath());
 }catch(e){if(e.status===401)location.replace('/login');else showFailure(e);}
})();
function bytesOf(s){return Uint8Array.from(atob(s),x=>x.charCodeAt(0));}
async function downloadFile(path){
 const {file}=await hrApi(path);
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([bytesOf(file.base64)],{type:file.mime}));
 a.download=file.name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);
}
