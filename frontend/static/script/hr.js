const byId=id=>document.getElementById(id);
const role=document.body.dataset.role;
const routes={audit:'admin/audit/accounts',overview:'dashboard?counts=1',people:'admin/users',teams:'admin/teams',history:'admin/assessments',candidates:'candidates',resumes:'candidates/resumes',tests:'tests',results:'results',notes:'notes',reports:'reports',maps:'maps'};
let generation=0;
function element(tag,text,cls){
    const node=document.createElement(tag);node.textContent=text;if(cls)node.className=cls;return node;
}
function action(text,fn){
    const button=element('button',text,'button');button.onclick=fn;return button;
}
function renderOverview(data){
    const body=byId('content');
    body.append(byId('overview-layout').content.cloneNode(true));
    for(const node of body.querySelectorAll('[data-stat]')) node.textContent=data.stats[node.dataset.stat];
    return directory(body);
}
async function loadSection(){
    const token=++generation;
    let key=location.hash.slice(1)|| (role==='admin' && location.pathname==='/admin'?'overview':'candidates');
    if(key==='scores')key='results';
    if(key==='office-guide')key='maps';
    if(!Object.hasOwn(routes,key))key=role==='admin'?'overview':'candidates';
    const body=byId('content');
    document.querySelectorAll('.rail a[data-section]').forEach(a=>{
        const active=a.dataset.section===key;
        a.classList.toggle('active',active);
        if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
    });
    byId('title').textContent=document.querySelector('.rail a.active')?.textContent.trim() || 'Обзор найма';
    document.querySelector('.quick a[href="/create_test"]').hidden=key==='maps';
    if(key==='overview')byId('title').textContent='Обзор найма';
    delete body.dataset.ready;body.setAttribute('aria-busy','true');body.dataset.section=key;body.textContent='Загрузка…';
    window.scrollTo(0,0);
    if(byId('api-error'))byId('api-error').hidden=true;
    try{
        const data=await hrApi(routes[key]);
        if(token!==generation)return;
        body.replaceChildren();
        if(key==='overview')await renderOverview(data);
        else if(key==='audit')await auditView(body,data);
        else if(key==='notes')renderNotes(data.notes);
        else if(key==='maps')renderMaps(data.maps);
        else {
            body.append(sectionView(key,data));
            if(key==='reports')bindReports();
        }
        if(token===generation)body.dataset.ready=key;
    }catch(error){
        if(token!==generation)return;
        body.replaceChildren(element('p',error.message),action('Повторить',loadSection));showFailure(error);
    }finally{if(token===generation)body.setAttribute('aria-busy','false');}
}
const pendingMutations = new Set();
async function mutate(path,data,method='POST',done=loadSection){
    const key=method+' '+path;
    if(pendingMutations.has(key))return;
    pendingMutations.add(key);
    const button=document.activeElement?.closest?.('button');
    if(button)button.disabled=true;
    try{const response=await hrApi(path,data,method);await done(response);}
    catch(error){showFailure(error);}
    finally{pendingMutations.delete(key);if(button?.isConnected)button.disabled=false;}
}
function searchTable(input,id){
    const needle=byId(input).value.toLowerCase();
    for(const row of byId(id).tBodies[0].rows)row.hidden=!row.textContent.toLowerCase().includes(needle);
}
function showChangePasswordModal(id,name){
    resetPasswords();
    byId('password-modal-username').textContent=name;byId('password-modal-user-id').value=id;
    byId('new-password').value=byId('confirm-password').value='';
    byId('change-password-modal').style.display='block';
}
function closePasswordModal(){resetPasswords();byId('new-password').value=byId('confirm-password').value='';byId('change-password-modal').style.display='none';}
function changePassword(){
    const value=byId('new-password').value;
    if(value.length<6 || value!==byId('confirm-password').value)return showFailure(new Error('Пароли должны совпадать и содержать не менее 6 символов'));
    mutate('admin/users/'+byId('password-modal-user-id').value+'/password',{new_password:value},'PUT',()=>{closePasswordModal();loadSection();toast('Пароль изменён');});
}
function deleteUser(id){if(confirm('Удалить пользователя и его данные?'))mutate('admin/users/'+id,undefined,'DELETE');}
function showReassignModal(id,name,phone){
    byId('current-candidate-id').value=id;byId('modal-candidate-name').textContent=name;byId('modal-current-hr').textContent=phone;
    byId('new-hr-search').value=byId('selected-hr-id').value='';byId('hr-search-results').replaceChildren();byId('reassign-modal').style.display='block';
}
function closeModal(){document.querySelectorAll('.modal').forEach(m=>m.style.display='none');}
let searchTimer;
function searchHr(term){
    clearTimeout(searchTimer);
    const box=byId('hr-search-results');box.replaceChildren();byId('selected-hr-id').value='';
    if(term.length<2)return;
    searchTimer=setTimeout(async()=>{
        try{
            const data=await hrApi('admin/recruiters?term='+encodeURIComponent(term));
            if(byId('new-hr-search').value!==term)return;
            if(!data.items.length)box.textContent='HR не найдены';
            for(const h of data.items)box.append(action(h.name+' '+h.phone,()=>{byId('selected-hr-id').value=h.id;box.textContent=h.name;}));
        }catch(e){showFailure(e);}
    },250);
}
function reassignCandidate(){
    const id=byId('current-candidate-id').value;
    const new_hr_id=Number(byId('selected-hr-id').value);
    if(!new_hr_id)return showFailure(new Error('Выберите HR'));
    mutate('admin/candidates/'+id+'/recruiter',{new_hr_id},'PATCH',()=>{closeModal();loadSection();});
}
function assignResumeTest(test_id,candidate_id){
    if(!candidate_id)return showFailure(new Error('Выберите кандидата'));
    mutate('assignments',{test_id:Number(test_id),candidate_id:Number(candidate_id)},'POST',()=>{location.hash='results';});
}
function assignTest(id){assignResumeTest(id,byId('candidate_'+id).value);}
function deleteTest(id){if(confirm('Удалить тест?'))mutate('tests/'+id,undefined,'DELETE');}
function hireCandidate(id){
    byId('evaluationForm').reset();byId('candidateId').value=id;byId('evaluationModal').style.display='block';
}
function rejectCandidate(id){if(confirm('Отклонить кандидата и удалить его учётную запись?'))mutate('candidates/'+id+'/reject',{});}
if(byId('evaluationForm')){
    byId('evaluationModal').querySelector('.close').onclick=closeModal;
    byId('evaluationForm').onsubmit=e=>{
        e.preventDefault();
        const fields=Object.fromEntries([...e.target.querySelectorAll('input:not([type=hidden])')].map(el=>[el.id,el.value]));
        mutate('candidates/'+byId('candidateId').value+'/hire',fields,'POST',()=>{closeModal();loadSection();});
    };
}
function renderNotes(notes){
    byId('content').append(byId('notes-layout').content.cloneNode(true));
    const edit=n=>{
        byId('modalTitle').textContent=n.id?'Изменить заметку':'Новая заметка';
        byId('noteId').value=n.id||'';byId('noteTitleInput').value=n.title||'';byId('noteContentInput').value=n.content||'';
        byId('noteModal').style.display='block';
    };
    byId('addNoteBtn').onclick=()=>edit({});
    byId('cancelNoteBtn').onclick=document.querySelector('.close-modal').onclick=closeModal;
    for(const n of notes){
        const card=element('article','','box');
        card.append(element('h3',n.title),element('p',n.content),action('Изменить',()=>edit(n)),action('Удалить',()=>{if(confirm('Удалить заметку?'))mutate('notes/'+n.id,undefined,'DELETE');}));
        byId('notesContainer').append(card);
    }
    byId('noteForm').onsubmit=e=>{
        e.preventDefault();const id=byId('noteId').value;
        mutate(id?'notes/'+id:'notes',{title:byId('noteTitleInput').value,content:byId('noteContentInput').value},id?'PUT':'POST');
    };
}
function bindReports(){
    const input=document.createElement('input');input.type='file';input.accept='.pdf,.doc,.docx';
    input.onchange=()=>{if(!input.files.length)return;const data=new FormData();data.append('report',input.files[0]);mutate('reports/uploads',data);};
    byId('reports').append(action('Загрузить отчёт',()=>input.click()));
}
function deleteReport(id){if(confirm('Удалить отчёт?'))mutate('reports/'+id,undefined,'DELETE');}
function renderMaps(maps){
    const box=element('section','','box');
    for(const m of maps){const a=element('a',m.name,'button');a.href='/edit_map/'+m.id;box.append(a);}
    if(!maps.length)box.append(element('p','Карты пока не созданы'));
    const manage=element('a','Загрузка и управление картами →');manage.href='/maps';box.append(manage);byId('content').append(box);
}
window.addEventListener('hashchange',loadSection);
loadSection();
