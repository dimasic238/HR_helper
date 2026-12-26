const auditRoot='admin/audit/';
const roleTitles={candidate:'Кандидат',hr:'HR-менеджер',employee:'Сотрудник',admin:'Администратор'};
function directory(root){
 const roles=['','candidate','hr','employee'];
 const cards=[...root.querySelectorAll('.metrics article')];
 const view=byId('directory');
 let seq=0;
 async function choose(index){
  const n=++seq;
  cards.forEach((card,i)=>card.setAttribute('aria-pressed',String(i===index)));
  view.setAttribute("aria-live","polite");
  view.textContent='Загрузка…';
  try{
   const {users}=await hrApi('admin/users'+(index?'?role='+roles[index]:''));
   if(n!==seq)return;
   const candidate=index===1;
   view.replaceChildren(table(['Имя','Телефон','Почта',candidate?'Результаты тестов':'Роль'],users.map(u=>{
    const scores=el('div',null,'score-links');
    for(const r of u.results||[]){
     const a=el('a',r.title+' · '+r.score+' / '+r.total,'score-link');a.href='/hr/test_results/'+r.id;scores.append(a);
    }
    return [nameOf(u),u.phone,u.email,candidate?(scores.children.length?scores:'Не проходил'):roleTitles[u.role]];
   })));
  }catch(e){if(n===seq){view.replaceChildren(btn('Повторить',()=>choose(index)));showFailure(e);}}
 }
 cards.forEach((card,i)=>{
  card.tabIndex=0;card.setAttribute('role','button');card.dataset.testid='filter-'+(roles[i]||'all');
  card.onclick=()=>choose(i);
  card.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();card.click();}};
 });
 return choose(1);
}

function auditView(root,initial){
 const tabs=el('div',null,'audit-tabs'),controls=el('div',null,'audit-controls'),body=el('div');
 const pages={accounts:'Пользователи',login:'Входы',sessions:'Сеансы',events:'Действия',stats:'API за сутки',errors:'Ошибки'};
 let seq=0,mode='accounts',page=1,email='';
 root.append(tabs,controls,body);
 const labels={'auth/login':'Вход','auth/logout':'Выход','auth/register':'Регистрация','admin/users/<int:user_id>/password':'Пароль пользователя','assignments':'Назначение теста','tests/drafts':'Создание теста','results/<int:result_id>':'Оценка','admin/audit/accounts/<int:user_id>':'Доступ','admin/audit/sessions/<int:session_id>':'Завершение сеанса'};
 const format=t=>t?dateOf(t):'Нет данных';
 function change(path,payload,method){
  return mutate(auditRoot+path,payload,method,async()=>{await load();toast('Изменения сохранены');});
 }
 function historyFor(address){email=address;mode='login';page=1;load();}
 function render(data){
  if(mode==='accounts')return table(['Пользователь','Телефон','Регистрация','Последний вход','Статус','Действия'],data.users.map(u=>{
   const actions=group(btn('Входы',()=>historyFor(u),'secondary'));
   if(u.role!=='admin')actions.append(btn(u.blocked?'Разблокировать':'Заблокировать',()=>{
    if(confirm((u.blocked?'Разблокировать ':'Заблокировать и завершить все сеансы для ')+u.email+'?'))
      change('accounts/'+u.id,{blocked:!u.blocked},'PATCH');
   },u.blocked?'':'danger'));
   return [group(el('strong',nameOf(u)),el('div',u.email),el('small',roleTitles[u.role])),u.phone,format(u.registered),format(u.last_login),u.blocked?'Заблокирован':'Активен',actions];
  }));
  if(mode==='sessions')return table(['Пользователь','Телефон','IP','Браузер и ОС','Начало','Активность',''],data.sessions.map(s=>[
   s.email,s.phone,s.ip,s.device,format(s.started),format(s.seen),s.current?'Ваш сеанс':btn('Завершить',()=>{if(confirm('Завершить сеанс '+s.email+'?'))change('sessions/'+s.id,undefined,'DELETE');},'danger')]));
  if(mode==='stats'){
   const total=data.routes.reduce((a,r)=>a+r.count,0), errors=data.routes.reduce((a,r)=>a+r.errors,0);
   return group(el('h3',total+' запросов · '+errors+' с ошибкой'),table(['Метод','Адрес','Запросы','Ошибки','Среднее время'],data.routes.map(r=>[r.method,r.route,r.count,r.errors,r.ms+' мс'])));
  }
  const login=mode==='login';
  return table(['Время','Пользователь',login?'Вход':'Действие','Статус','IP','Браузер и ОС'],data.events.map(e=>[
   format(e.at),e.actor||'Не определён',login?(e.status===200?'Успешный':'Отклонён'):group(el('strong',labels[e.route.slice(8)]||''),el('div',e.method+' '+e.route.replace('/api/v1/','')),el('small',e.target)),
   el('strong',e.status,e.status>=400?'http-error':'http-ok'),e.ip,e.device]));
 }
 async function load(data){
  const token=++seq;
  for(const b of tabs.children)b.setAttribute('aria-pressed',String(b.dataset.mode===mode));
  const history=['login','events','errors'].includes(mode);
  const params=new URLSearchParams({kind:mode,page:String(page)});
  if(email)params.set('user_id',email.id);
  controls.replaceChildren();body.textContent='Загрузка…';
  try{
   data=data||await hrApi(auditRoot+(history?'events?'+params:mode));
   if(token!==seq)return;
   controls.append(btn('Обновить',()=>load(),'secondary'));
   if(history){
    if(email)controls.append(btn(email.email+' ×',()=>{email='';page=1;load();},'secondary'));
    if(page>1)controls.append(btn('← Назад',()=>{page--;load();},'secondary'));
    controls.append(el('span','Страница '+page));
    if(data.more)controls.append(btn('Далее →',()=>{page++;load();},'secondary'));
   }
   body.replaceChildren(render(data));
  }catch(e){if(token===seq){body.replaceChildren(btn('Повторить',()=>load()));showFailure(e);}}
 }
 for(const [key,title] of Object.entries(pages)){
  const tab=btn(title,()=>{mode=key;page=1;email='';load();},'secondary');tab.dataset.mode=key;tabs.append(tab);
 }
 return load(initial);
}
