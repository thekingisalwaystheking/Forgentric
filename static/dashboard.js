(() => {
  const root = document.querySelector('#fg-dashboard');
  if (root) {
    const greeting = document.querySelector('#fg-greeting');
    const who = greeting.textContent.replace(/^Welcome back, /, '').replace(/\.$/, '');
    const hour = new Date().getHours();
    greeting.textContent = `Good ${hour < 12 ? 'morning' : hour < 18 ? 'afternoon' : 'evening'}, ${who}.`;
    const form = document.querySelector('#fg-command-form');
    const input = document.querySelector('#fg-command-input');
    const feedback = document.querySelector('#fg-command-feedback');
    const preview = document.querySelector('#fg-drafts');
    const rows = document.querySelector('#fg-draft-rows');
    const save = document.querySelector('#fg-save');
    const parse = document.querySelector('#fg-parse');
    const send = async (url, fields) => {
      const response = await fetch(url, {method:'POST', headers:{Accept:'application/json'}, body:new URLSearchParams({...fields,csrf_token:root.dataset.csrf})});
      let data;
      try { data = await response.json(); } catch { throw new Error('The request could not be completed. Refresh and try again.'); }
      if (!response.ok) throw new Error(data.error || 'The request could not be completed.');
      return data;
    };
    const localDate = () => { const d = new Date(); return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-'); };
    function message(text, error=false) { feedback.textContent = text; feedback.classList.toggle('error',error); }
    function field(label, node) { const el=document.createElement('label'); el.textContent=label; el.append(node); return el; }
    function inputField(name,type,value) { const el=document.createElement('input'); el.type=type; el.name=name; el.value=value||''; return el; }
    function draftRow(draft) {
      const row=document.createElement('div'); row.className='fg-draft-row';
      const title=inputField('title','text',draft.title); title.required=true; title.maxLength=160;
      const project=document.createElement('select'); project.name='project_id'; project.required=true; project.append(document.querySelector('#fg-project-options').content.cloneNode(true)); project.value=String(draft.project_id);
      const priority=document.createElement('select'); priority.name='priority';
      for(const v of ['low','medium','high']) { const option=document.createElement('option'); option.value=v; option.textContent=v[0].toUpperCase()+v.slice(1); priority.append(option); } priority.value=draft.priority;
      const remove=document.createElement('button'); remove.type='button'; remove.className='fg-btn fg-outline'; remove.textContent='Remove'; remove.addEventListener('click',()=>{row.remove(); if(!rows.children.length) {preview.hidden=true;message('No tasks selected.');}});
      row.append(field('Task',title),field('Project',project),field('Date',inputField('due_date','date',draft.due_date)),field('Time',inputField('scheduled_time','time',draft.scheduled_time)),field('Priority',priority),remove);
      return row;
    }
    if(form) {
      document.querySelectorAll('[data-example]').forEach(btn=>btn.addEventListener('click',()=>{input.value=btn.dataset.example; input.focus();}));
      form.addEventListener('submit',async e=>{
        e.preventDefault(); if(parse.disabled) return; parse.disabled=true; preview.hidden=true; message('Understanding your plan…');
        try { const data=await send(root.dataset.preview,{command:input.value,local_day:localDate()}); rows.replaceChildren(...data.tasks.map(draftRow));preview.hidden=false;message(`${data.tasks.length} task suggestion(s) ready.`);preview.scrollIntoView({block:'nearest',behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'}); }
        catch(err){message(err.message,true);} finally{parse.disabled=false;}
      });
      document.querySelector('#fg-clear').addEventListener('click',()=>{preview.hidden=true;rows.replaceChildren();message('');});
      save.addEventListener('click',async()=>{
        const fields=[...rows.querySelectorAll('input,select')];
        if(!fields.every(el=>el.reportValidity())) return;
        const tasks=[...rows.children].map(row=>Object.fromEntries([...row.querySelectorAll('input,select')].map(el=>[el.name,el.value])));
        save.disabled=true; message('Saving your tasks…');
        try{await send(root.dataset.save,{tasks:JSON.stringify(tasks)});location.reload();}catch(err){message(err.message,true);save.disabled=false;}
      });
    }
    root.querySelectorAll('[data-task-status]').forEach(btn=>btn.addEventListener('click',async()=>{
      btn.disabled=true;
      try{await send(btn.dataset.taskStatus,{status:btn.dataset.nextStatus});btn.classList.add('checked'); location.reload();}
      catch(err){btn.disabled=false; document.querySelector('#live-status').textContent=err.message; window.alert(err.message);}
    }));
  }
  const picker=document.querySelector('#fg-widget-order');
  if(picker) {
    const refresh=()=>[...picker.children].forEach((row,i)=>{row.querySelector('[data-move="-1"]').disabled=i===0;row.querySelector('[data-move="1"]').disabled=i===picker.children.length-1;});
    picker.addEventListener('click',e=>{
      const button=e.target.closest('[data-move]'); if(!button) return;
      const row=button.closest('.fg-picker-row');
      if(button.dataset.move==='-1' && row.previousElementSibling) picker.insertBefore(row,row.previousElementSibling);
      if(button.dataset.move==='1' && row.nextElementSibling) picker.insertBefore(row.nextElementSibling,row);
      refresh();button.focus();
    });
    refresh();
  }
})();
