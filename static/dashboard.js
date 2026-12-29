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
  // Interactive chart: actual task counts, no external chart library.
  const canvas=document.querySelector('#fg-output-chart');
  const dataNode=document.querySelector('#fg-chart-data');
  if(canvas && dataNode && canvas.getContext) {
    let data=[]; try{data=JSON.parse(dataNode.textContent);}catch{}
    const ctx=canvas.getContext('2d');
    if(ctx && data.length) {
      canvas.hidden=false; document.querySelector('#fg-chart-fallback').hidden=true;
      const shell=document.querySelector('#fg-chart-shell'), tooltip=document.querySelector('#fg-chart-tooltip');
      let period=7, displayed=data.slice(-period), points=[];
      function render() {
        const w=Math.max(1,shell.clientWidth),h=Math.max(1,shell.clientHeight),dpr=Math.min(devicePixelRatio||1,2);
        canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);ctx.scale(dpr,dpr);
        const light=document.documentElement.dataset.theme==='light';
        const ink=light?'#4b6974':'#9cbac3',grid=light?'#577b872e':'#a9d7e125',mint=light?'#15766b':'#b0f2d8',blue=light?'#4d91bc':'#8fc2e0';
        const l=25,r=9,t=9,b=19,ih=h-t-b,iw=w-l-r,step=iw/displayed.length;
        const m=Math.max(1,...displayed.flatMap(d=>[d.created,d.completed])),ceil=m<=4?Math.max(2,m):Math.ceil(m/4)*4;
        const tickCount=ceil<4?ceil:4;
        ctx.font='9px system-ui';ctx.textBaseline='middle';
        for(let j=0;j<=tickCount;j++){
          const value=Math.round(ceil*j/tickCount),y=t+ih-(value/ceil)*ih;
          ctx.strokeStyle=grid;ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(l,y);ctx.lineTo(w-r,y);ctx.stroke();
          ctx.fillStyle=ink;ctx.textAlign='right';ctx.fillText(String(value),l-5,y);
        }
        points=displayed.map((d,i)=>({x:l+step*(i+.5),y:t+ih-d.completed/ceil*ih,d}));
        for(const p of points){const bh=p.d.created/ceil*ih;ctx.fillStyle=blue+(light?'88':'75');const bw=Math.min(20,step*.55);if(bh>0){ctx.beginPath();ctx.roundRect(p.x-bw/2,t+ih-bh,bw,bh,[3,3,0,0]);ctx.fill();}}
        // Connect daily recorded completions and fill the area under the curve.
        const gradient=ctx.createLinearGradient(0,t,0,t+ih);gradient.addColorStop(0,mint+'40');gradient.addColorStop(1,mint+'03');
        ctx.beginPath();ctx.moveTo(points[0].x,t+ih);points.forEach(p=>ctx.lineTo(p.x,p.y));ctx.lineTo(points.at(-1).x,t+ih);ctx.closePath();ctx.fillStyle=gradient;ctx.fill();
        ctx.beginPath();points.forEach((p,i)=>i?ctx.lineTo(p.x,p.y):ctx.moveTo(p.x,p.y));ctx.strokeStyle=mint;ctx.lineWidth=2;ctx.lineJoin='round';ctx.stroke();
        if(displayed.length<=14)for(const p of points){ctx.beginPath();ctx.arc(p.x,p.y,2.5,0,Math.PI*2);ctx.fillStyle=mint;ctx.fill();}
        ctx.fillStyle=ink;ctx.textAlign='center';
        const every=period===7?1:period===14?2:4;
        points.forEach((p,i)=>{if(i%every===0 || i===points.length-1)ctx.fillText(period===7?p.d.label:p.d.day.slice(5).replace('-','/'),p.x,h-7);});
      }
      function setPeriod(p){
        period=p;displayed=data.slice(-period);
        document.querySelector('#fg-chart-completions').textContent=displayed.reduce((n,d)=>n+d.completed,0);
        document.querySelector('#fg-chart-created').textContent=displayed.reduce((n,d)=>n+d.created,0);
        document.querySelectorAll('[data-chart-period]').forEach(b=>b.setAttribute('aria-pressed',String(Number(b.dataset.chartPeriod)===p)));
        const table=document.querySelector('#fg-chart-table');
        table.replaceChildren(...displayed.map(d=>{const el=document.createElement('div');el.textContent=d.day+' · '+d.created+' created · '+d.completed+' completed';return el;}));
        render();
      }
      document.querySelectorAll('[data-chart-period]').forEach(b=>b.addEventListener('click',()=>setPeriod(Number(b.dataset.chartPeriod))));
      canvas.addEventListener('pointermove',e=>{if(!points.length)return;const x=e.clientX-canvas.getBoundingClientRect().left;const p=points.reduce((a,b)=>Math.abs(a.x-x)<Math.abs(b.x-x)?a:b);tooltip.textContent=p.d.day+' · '+p.d.created+' created · '+p.d.completed+' completed';tooltip.hidden=false;});
      canvas.addEventListener('pointerleave',()=>{tooltip.hidden=true;});
      if(typeof ResizeObserver!=='undefined')new ResizeObserver(render).observe(shell);else window.addEventListener('resize',render);
      setPeriod(7);
    }
  }
  const picker=document.querySelector('#fg-widget-order');
  if(picker) {
    const refresh=()=>{
      let enabled=0;
      [...picker.children].forEach((row,i)=>{
        row.querySelector('[data-move="-1"]').disabled=i===0;row.querySelector('[data-move="1"]').disabled=i===picker.children.length-1;
        const checked=row.querySelector('input[name=widget]').checked;
        row.classList.toggle('enabled',checked);if(checked)enabled++;
        const status=row.querySelector('.fg-tile-status');if(status)status.textContent=checked?'Enabled':'Hidden';
      });
      const count=document.querySelector('#fg-enabled-count');if(count)count.textContent=enabled;
    };
    picker.addEventListener('change',refresh);
    picker.addEventListener('click',e=>{
      const button=e.target.closest('[data-move]'); if(!button) return;
      const row=button.closest('.fg-picker-row');
      if(button.dataset.move==='-1' && row.previousElementSibling) picker.insertBefore(row,row.previousElementSibling);
      if(button.dataset.move==='1' && row.nextElementSibling) picker.insertBefore(row.nextElementSibling,row);
      refresh();button.focus();
    });
    let dragged=null,target=null;
    picker.addEventListener('dragstart',e=>{const row=e.target.closest('.fg-picker-row');if(!row)return;dragged=row;row.classList.add('dragging');e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',row.dataset.widget||'widget');});
    picker.addEventListener('dragover',e=>{if(!dragged)return;const row=e.target.closest('.fg-picker-row');if(!row||row===dragged)return;e.preventDefault();if(target!==row){target?.classList.remove('drop-target');target=row;row.classList.add('drop-target');}});
    picker.addEventListener('drop',e=>{if(!dragged||!target)return;e.preventDefault();const all=[...picker.children];if(all.indexOf(dragged)<all.indexOf(target))picker.insertBefore(dragged,target.nextElementSibling);else picker.insertBefore(dragged,target);target.classList.remove('drop-target');dragged.classList.remove('dragging');dragged=target=null;refresh();});
    picker.addEventListener('dragend',()=>{dragged?.classList.remove('dragging');target?.classList.remove('drop-target');dragged=target=null;});
    document.querySelector('#fg-select-all')?.addEventListener('click',()=>{picker.querySelectorAll('input[name=widget]').forEach(input=>input.checked=true);refresh();});
    refresh();
  }
})();
