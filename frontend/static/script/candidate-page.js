const main=document.getElementById('candidate-body');
let generation=0;
async function loadCandidate(){
    const token=++generation;
    const key=location.hash.slice(1);
    const path=key==='contacts'?'recruiter':['resume','position-info'].includes(key)?'profile':'assignments';
    main.textContent='Загрузка…';
    try{
        const data=await hrApi('candidate/'+path);
        if(token!==generation)return;
        if(path==='assignments'){main.replaceChildren(sectionView('mine',data));return;}
        main.replaceChildren();
        const section=document.createElement('section');section.className='section';
        main.append(section);
        function add(tag,text){
            const node=document.createElement(tag);node.textContent=text;section.append(node);return node;
        }
        if(path==='recruiter'){
            add('h2','Контакты HR');
            if(data.recruiter)for(const value of Object.values(data.recruiter))add('p',value);
            else add('p','HR пока не назначен');
        }else{
            add('h2',data.vacancy||'Вакансия не указана');
            const url='candidates/'+data.id+'/resume';
            if(data.resume)add('button',data.resume).onclick=()=>downloadFile(url).catch(showFailure);
            const form=add('form','');
            form.innerHTML='<input name="resume" type="file" accept=".pdf,.doc,.docx" required><button class="button">Загрузить резюме</button>';
            form.onsubmit=async e=>{
                e.preventDefault();
                try{await hrApi(url,new FormData(form),'PUT');loadCandidate();}catch(e){showFailure(e);}
            };
        }
    }catch(e){if(token===generation){main.textContent=e.message;showFailure(e);}}
}
window.addEventListener('hashchange',loadCandidate);
loadCandidate();
