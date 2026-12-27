// Presentation layer. All user values go through textContent or DOM properties.
function el(tag,text,cls){
 const n=document.createElement(tag);
 if(text!=null)n.textContent=text;
 if(cls)n.className=cls;
 return n;
}
function link(label,url){const a=el('a',label,'button secondary');a.href=url;return a;}
function btn(label,fn,kind=''){const b=el('button',label,'button '+kind);b.type='button';b.onclick=fn;return b;}
function nameOf(u){return u?[u.surname,u.name].filter(Boolean).join(' '):'—';}
function contact(u){return [nameOf(u),u?.phone].filter(Boolean).join(' · ');}
function dateOf(value){return value?new Date(value).toLocaleString('ru-RU'):'—';}
function group(...nodes){const n=el('div');n.append(...nodes);return n;}
function table(labels,rows){
 const box=el('section',null,'box'), wrap=el('div',null,'table-container'), t=el('table');
 const search=el('input');search.type='search';search.placeholder='Поиск по таблице';search.setAttribute('aria-label',search.placeholder);
 const head=t.createTHead().insertRow();
 for(const label of labels)head.append(el('th',label));
 const body=t.createTBody();
 for(const row of rows){
   const tr=body.insertRow();
   for(const [index,v] of row.entries()){const cell=tr.insertCell();cell.dataset.label=labels[index];cell.append(v??'—');}
 }
 search.oninput=()=>{for(const r of body.rows)r.hidden=!r.textContent.toLowerCase().includes(search.value.toLowerCase());};
 wrap.append(t);
 if(rows.length)box.append(search,wrap);else box.append(el('p','Записей пока нет'));
 return box;
}
const downloadButton=(text,url)=>btn(text,()=>downloadFile(url).catch(showFailure),'secondary');
function sectionView(key,d){
 const admin=document.body.dataset.role==='admin';
 switch(key){
 case 'people':return table(['ID','Имя','Роль','Почта','Телефон','Действия'],d.users.map(u=>[
    u.id,nameOf(u),({candidate:'Кандидат',hr:'HR',employee:'Сотрудник'})[u.role],u.email,u.phone,
    group(btn('Сменить пароль',()=>showChangePasswordModal(u.id,nameOf(u))),btn('Удалить',()=>deleteUser(u.id),'danger'))]));
 case 'teams':return table(['HR','Телефон HR','Кандидат','Телефон','Вакансия','Действия'],d.teams.flatMap(h=>h.candidates.map(c=>[
    nameOf(h.hr_info),h.hr_info.phone,nameOf(c),c.phone,c.status,btn('Переназначить',()=>showReassignModal(c.id,nameOf(c),h.hr_info.phone))])));
 case 'history':return table(['Кандидат','Тест','Статус','Баллы','Резюме','Дата'],d.items.map(r=>[
    contact(r),r.test_name,r.completed?'Пройден':'Ожидает',r.score==null?'—':r.score+' / '+r.max_score,
    r.resume_filename?(r.owner===d.current_hr_id?downloadButton('Скачать','candidates/'+r.candidate_id+'/resume'):'Есть у HR'):'—',dateOf(r.application_date)]));
 case 'candidates':return table(['Имя','Вакансия','Почта','Телефон','Резюме','Действия'],d.candidates.map(c=>[
    nameOf(c.user),c.vacancy,c.user.email,c.phone,c.resume?downloadButton(c.resume,'candidates/'+c.id+'/resume'):'—',
    admin?link('К тестам','#tests'):group(btn('Нанять',()=>hireCandidate(c.id)),btn('Отклонить',()=>rejectCandidate(c.id),'danger'))]));
 case 'resumes':{
    const box=table(['Кандидат','Вакансия','Анкета','Действие'],d.candidates.map(c=>{
      const a=d.assignments.find(x=>x.candidate_id===c.id);
      return [contact(c),c.vacancy,a?.completed?'Заполнена':a?'Назначена':'Не назначена',
       a?.result_id?link('Результат','/hr/test_results/'+a.result_id):d.test_id&&!a?btn('Назначить',()=>assignResumeTest(d.test_id,c.id)):'—'];
    }));
    if(!d.test_id)box.prepend(el('p','Создайте тест «Резюме», чтобы назначать анкеты.'));
    else if(!admin)box.append(link('Сравнить кандидатов','/hr/compare_candidates'));
    return box;
 }
 case 'tests':{
    const box=el('section',null,'tests-list');
    for(const t of d.tests){
        const card=el('article',null,'test-card');card.dataset.testid='test-'+t.id;
        card.append(el('h3',t.name),el('p',t.description),el('small','Вопросов — '+t.questions),
        group(link('Редактировать','/edit_test?test_id='+t.id),btn('Удалить',()=>deleteTest(t.id),'danger')));
        const select=el('select');select.id='candidate_'+t.id;select.setAttribute('aria-label','Выбор кандидата');
        for(const c of d.candidates)select.add(new Option(contact(c),c.id));
        const assign=btn('Назначить',()=>assignTest(t.id));assign.dataset.testid='assign-'+t.id;
        assign.disabled=!d.candidates.length;
        if(!d.candidates.length)select.add(new Option('Нет кандидатов',''));
        const form=group(select,assign);form.className='assign-test-form';card.append(form);box.append(card);
    }
    if(!d.tests.length)box.append(el('p','Тестов пока нет'));
    return box;
 }
 case 'results':return table(['Кандидат','Тест','Статус','Баллы','Завершён','Ответы'],d.assignments.map(a=>[[a.candidate,a.phone].filter(Boolean).join(' · '),a.name,a.completed?'Пройден':'Ожидает',a.completed?a.score+' / '+a.max_score:'—',dateOf(a.completed_at),a.result_id?link('Просмотр','/hr/test_results/'+a.result_id):'—']));
 case 'reports':{
    const box=table(['Название','Создан','Действия'],d.reports.map(r=>[
        r.name,dateOf(r.created_at),group(link('Просмотр','/reports/'+r.id),...reportControls(r),btn('Удалить',()=>deleteReport(r.id),'danger'))]));
    box.id='reports';box.append(link('Создать отчёт','/hr/report_editor'));return box;
 }
 case 'mine':return table(['Тест','Статус','Результат'],d.assignments.map(a=>[a.name,a.completed?'Пройден':'Назначен',a.result_id?link(a.score+' / '+a.max_score,'/test_result/'+a.result_id):link('Пройти тест','/take_test/'+a.id)]));
 default:throw new Error('Раздел не найден');
 }
}
function reportControls(r){
 const path='reports/'+r.id+'/';
 return r.is_binary?[downloadButton('Оригинал',path+'file')]:[downloadButton('PDF',path+'export/pdf'),downloadButton('Word',path+'export/word')];
}
function editView(root,data){
 const t=data.test;
 root.innerHTML='<div class="container"><h1>Редактирование теста</h1><form id="testForm"><input type="hidden" id="testId"><label>Название теста<input type="text" id="testName" required></label><label>Описание<textarea id="testDescription"></textarea></label><div id="questionsContainer"></div><div class="form-actions"><button type="button" class="button" id="add-question">Добавить вопрос</button><button type="submit" class="button primary">Сохранить тест</button></div></form></div>';
 const get=id=>document.getElementById(id);
 get('testId').value=t.id;get('testName').value=t.name;get('testDescription').value=t.description||'';
 get('add-question').onclick=addQuestion;
 if(data.new_version){
    get('testForm').prepend(el('p','Изменения будут сохранены в новой версии. Прежние результаты останутся доступны.'));
    get('testForm').querySelector('[type=submit]').textContent='Сохранить новую версию';
 }
 for(const q of t.questions){
    addQuestion();
    const card=get('questionsContainer').lastElementChild;
    card.querySelector('.question-text').value=q.text;
    card.querySelector('.question-points').value=q.points;
    const type=card.querySelector('.question-type');type.value=q.type;
    if(q.type!=='text'){
        changeQuestionType(type);
        card.querySelector('.question-options').value=q.options.join('\n');
        $(card).find('.correct-answer-fields').data('keys',q.correct_answer);
    }
 }
}
function takeView(root,d){
 const form=el('form');form.id='testForm';
 const box=el('div',null,'container');box.append(form);root.replaceChildren(box);
 document.querySelector('header h1').textContent=d.test.name;
 if(d.completed){form.append(el('p','Тест уже завершён'),link('Мои тесты','/candidate'));return;}
 for(const q of d.test.questions){
    const card=el('section',null,'question');card.dataset.questionId=q.id;card.dataset.questionType=q.type;card.append(el('h3',q.text),el('p','Баллов — '+q.points));
    if(q.type==='text'){const ta=el('textarea');ta.required=true;ta.name=q.id;card.append(ta);}
    else {
        const options=el('div',null,'options');
        for(const value of q.options){
            const label=el('label'),input=el('input');input.name=q.id;input.value=value;
            input.type=q.type==='single'?'radio':'checkbox';input.required=q.type==='single';
            label.append(input,value);options.append(label);
        }
        card.append(options);
    }
    form.append(card);
 }
 const submit=el('button','Завершить тест','button');submit.type='submit';form.append(submit);
}
function resultView(root,{result:r}){
 const box=el('div',null,'container');root.replaceChildren(box);
 if(document.body.dataset.page==='test_result'){
    box.append(el('h2','Ваш результат: '+r.score+' из '+r.max_score),el('p',dateOf(r.completed_at)));
    if(r.test.questions.some(q=>q.type==='text'))box.append(el('p','Открытые ответы оценивает проверяющий.'));
    box.append(link('Мои тесты','/candidate'));return;
 }
 document.querySelector('h1').textContent=r.test.name;
 const total=el('span',r.score);total.id='total-score';
 const form=el('form');form.id='resultsForm';
 box.append(el('h2',contact(r.candidate)),group('Общий балл: ',total,' / '+r.max_score),el('p',dateOf(r.completed_at)),form);
 for(const q of r.test.questions){
    const card=el('div',null,'question-card');
    const score=el('input',null,'score-input');score.type='number';score.min=0;score.max=q.points;score.name=q.id;score.required=true;
    score.value=r.details?.find(x=>x.question_id===q.id)?.score??0;
    card.append(el('h3',q.text),el('p','Ответ кандидата: '+(r.answers[q.id]??'—')),el('p',q.type==='text'?'Ручная проверка':'Правильный ответ: '+q.correct_answer),group('Баллы: ',score,' / '+q.points));form.append(card);
 }
 const save=el('button','Сохранить изменения','button');save.type='submit';form.append(save,link('Назад',homePath()+'#results'));
}
function comparisonView(root,d){
 root.innerHTML='<div class="container"><h2>Выберите от 2 до 10 кандидатов</h2><div class="candidate-grid"></div><button id="startComparison" class="button" disabled>Начать сравнение</button><section id="comparison-section" class="results-section"><div class="table-container"><table id="comparisonTable" class="comparison-table"><thead></thead><tbody></tbody></table></div><button id="findOptimal" class="button">Сравнить</button><div id="optimalResults"><div id="bestCandidatesList"></div></div></section></div>';
 const grid=root.querySelector('.candidate-grid');
 for(const c of d.candidates){const item=el('article',null,'candidate-card');item.dataset.candidateId=c.user_id;item.append(el('h3',c.name),el('p',c.vacancy),el('p','Баллы — '+c.score));grid.append(item);}
 if(!d.candidates.length)grid.append(el('p','Нет завершённых анкет'));
}
async function loadDetail(path){
 const detail=document.getElementById('detail');
 try{
    await identityReady;const data=await hrApi(path);
    const render={tests:editView,assignments:takeView,results:resultView,comparisons:comparisonView}[path.split('/')[0]];
    render(detail,data);detail.setAttribute('aria-busy','false');return data;
 }catch(error){detail.textContent=error.message;showFailure(error);throw error;}
}
