'use strict';
const $=id=>document.getElementById(id);
const statusName={ready:'Sẵn sàng',unverified:'Chưa xác minh',limited:'Bị giới hạn',offline:'Ngoại tuyến'};
const statusText={ready:'Có thể nhận tác vụ mô phỏng khi bật nhận việc.',unverified:'Chưa xác minh trạng thái. Đăng nhập thủ công hoặc chỉnh trạng thái demo.',limited:'Tạm dừng nhận việc. Không tự chuyển tác vụ sang tài khoản khác.',offline:'Tài khoản đang ngoại tuyến trong dữ liệu demo.'};
const taskName={queued:'Đang chờ',running:'Đang chạy',done:'Hoàn tất',cancelled:'Đã hủy',interrupted:'Gián đoạn'};
const kinds={image:'Ảnh',text:'Chữ',video:'Video'};
let state={accounts:[],tasks:[],paused:true,browser_open:[],browser_errors:[]}, activeTab='accounts', loading=null, busy=0, toastTimer, onSubmit;
const escapeHtml=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const esc=escapeHtml;
function notify(message,error=false){const el=$('toast');el.textContent=message;el.className=error?'error':'';el.hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.hidden=true,4500)}
async function api(name,...args){
  if(name==='copy'){await navigator.clipboard.writeText(String(args[0]));return null}
  const snapshot=name==='snapshot';
  const response=await fetch(snapshot?'/api/muse/snapshot':'/api/muse/action',{
    method:snapshot?'GET':'POST',headers:{'X-Muse-Local':'1','Content-Type':'application/json'},
    ...(snapshot?{}:{body:JSON.stringify({action:name,args})}),cache:'no-store'
  });
  let r;try{r=await response.json()}catch{throw Error('Server không trả dữ liệu Muse (HTTP '+response.status+'). Hãy tắt app, chạy lại run.bat và làm mới trang.')}
  if(!response.ok||!r.ok)throw Error(r.error||'Không kết nối được máy chủ local.');return r.data
}
function resultMessage(msg,error=false){const el=$('entryResult');el.textContent=msg;el.className=error?'error':'';el.hidden=false}
function modalError(msg){$('modalError').textContent=msg;$('modalError').hidden=!msg}
function showActionError(msg){if($('modal').open)modalError(msg);resultMessage(msg,true);notify(msg,true)}
async function action(name,args=[],message='Đã lưu.'){
 busy++;
 try{
   const data=await api(name,...args);
   if(['add','import_file','seed'].includes(name)){$('search').value='';$('filter').value=''}
   if(message){const msg=typeof message==='function'?message(data):message;resultMessage(msg);notify(msg)}
   return true
 }catch(e){showActionError(e.message);return false}
 finally{busy--;await refresh(true)}
}
const count=(k)=>state.tasks.filter(t=>t.state===k).length;
function progress(used,total,extra=false){return '<div class="bar"><div class="fill '+(extra?'extra':'')+'" style="width:'+Math.max(0,Math.min(100,total?used/total*100:0))+'%"></div></div>'}
function options(n,v){return Array.from({length:n},(_,i)=>'<option value="'+(i+1)+'" '+(v===i+1?'selected':'')+'>'+(i+1)+'</option>').join('')}
function card(a){
  const weekly=Math.min(a.used,a.quota), extraUsed=Math.max(0,a.used-a.quota);
  const browser=state.browser_open.includes(a.id), browserError=state.browser_errors.includes(a.id);
  return `<article class="card" data-id="${a.id}">
    <div class="cardtop"><div class="avatar">${esc(a.name.slice(0,1).toUpperCase())}</div><div class="identity"><strong>${esc(a.name)}</strong><small>Tài khoản cục bộ</small></div><span class="badge ${a.status}">${statusName[a.status]}</span></div>
    <label class="accept"><input type="checkbox" data-field="accept" ${a.accept?'checked':''}> Nhận tác vụ demo</label>
    <input class="note" data-field="note" value="${esc(a.note)}" maxlength="1000" placeholder="Ghi chú tài khoản" aria-label="Ghi chú">
    <div class="statusnote ${a.status}">${statusText[a.status]}${browser?' • Trình duyệt đang mở.':browserError?' • Lỗi mở trình duyệt; xem browser.log.':''}</div>
    <div class="quota"><div class="quota-line"><span>Quota cơ bản (demo)</span><strong>${weekly} / ${a.quota}</strong></div>${progress(weekly,a.quota)}
    <div class="quota-line"><span>Quota bổ sung (demo)</span><strong>${extraUsed} / ${a.extra}</strong></div>${progress(extraUsed,a.extra,true)}
    <div class="meta">Còn ${a.quota+a.extra-a.used} đơn vị • Không tự đặt lại</div></div>
    <div class="config"><label>Luồng ảnh / chữ<select data-field="image_threads">${options(10,a.image_threads)}</select></label><label>Luồng video<select data-field="video_threads">${options(3,a.video_threads)}</select></label></div>
    <div class="actions"><button data-act="login" ${browser?'disabled':''} class="secondary">${browser?'Đang mở Chrome':'Đăng nhập'}</button><button data-act="check">Kiểm tra</button><button data-act="edit">Cài đặt</button></div>
    <button class="secondary" data-act="live">Chạy thật qua Muse Code</button><div class="bottom-actions"><span class="meta">${a.checked?'Kiểm tra: '+esc(a.checked):'Chưa kiểm tra'}</span><button data-act="copy">Sao chép</button><button class="danger" data-act="delete">Xóa</button></div>
  </article>`
}
function renderCards(){const q=$('search').value.toLowerCase(), f=$('filter').value;const rows=state.accounts.filter(a=>(!f||a.status===f)&&(a.name+' '+a.note).toLowerCase().includes(q));$('cards').innerHTML=rows.length?rows.map(card).join(''):'<div class="empty"><strong>Không có tài khoản</strong>Thêm tài khoản mới hoặc nạp dữ liệu mẫu để thử.</div>'}
function renderTasks(){$('pause').textContent=state.paused?'▶ Bắt đầu hàng đợi':'Ⅱ Tạm dừng nhận việc';$('queueState').textContent=state.paused?'Đang tạm dừng tác vụ mới; tác vụ đang chạy vẫn hoàn tất.':'Đang xử lý tác vụ đủ điều kiện, không tạo ảnh/video thật.';$('taskRows').innerHTML=state.tasks.length?state.tasks.map(t=>`<tr><td><strong>${kinds[t.kind]}</strong><p>${esc(t.prompt)}</p></td><td>${esc(t.account_name)}</td><td>${t.cost}</td><td><span class="badge ${t.state}">${taskName[t.state]}</span><p>${esc(t.message)}</p></td><td>${['queued','running'].includes(t.state)?'<button class="danger" data-cancel="'+t.id+'">Hủy</button>':'—'}</td></tr>`).join(''):'<tr><td colspan="5" class="empty">Chưa có tác vụ. Tạo tác vụ để thử hàng đợi.</td></tr>'}
function render(force=false){
 $('total').textContent=state.accounts.length;$('ready').textContent=state.accounts.filter(a=>a.status==='ready'&&a.accept&&a.used<a.quota+a.extra).length;
 $('running').textContent=count('running');$('queued').textContent=count('queued');$('accountCount').textContent=state.accounts.length;$('taskCount').textContent=count('queued')+count('running');$('dataPath').textContent=state.data_path||'';
 $('browserSetup').hidden=state.playwright_available!==false;
 if(force||!$('cards').contains(document.activeElement))renderCards();renderTasks();
}
async function refresh(force=false){
 if(busy)return;
 if(loading){if(!force)return;await loading;if(loading)await loading}
 const request=(async()=>{
   const status=$('connectionStatus');
   try{state=await api('snapshot');render(force);status.textContent='Đã kết nối SQLite · '+state.accounts.length+' tài khoản';status.className='connected'}
   catch(e){status.textContent='Không kết nối được: '+e.message;status.className='error';if(force)notify(e.message,true)}
 })();
 loading=request;
 try{await request}finally{if(loading===request)loading=null}
}
function modal(title,html,submit,fn){modalError('');$('modalTitle').textContent=title;$('modalBody').innerHTML=html;$('submitModal').textContent=submit;onSubmit=fn;$('modal').showModal()}
function closeModal(){$('modal').close()}
$('closeModal').onclick=closeModal;$('cancelModal').onclick=closeModal;
$('modalForm').onsubmit=async e=>{e.preventDefault();$('submitModal').disabled=true;modalError('');try{if(await onSubmit())closeModal()}catch(err){showActionError(err.message)}finally{$('submitModal').disabled=false}};
$('search').oninput=renderCards;$('filter').onchange=renderCards;
function switchTab(tab){
 activeTab=tab;for(const b of document.querySelectorAll('.tab'))b.classList.toggle('active',b.dataset.tab===tab);
 for(const id of ['accounts','tasks','live'])$(id).hidden=tab!==id;
 $('modeLabel').textContent=tab==='live'?'● Chạy thật qua Muse Code':'● Quản lý demo';
 if(tab==='live')refreshLive();else render(true)
}
for(const btn of document.querySelectorAll('.tab'))btn.onclick=()=>switchTab(btn.dataset.tab);
$('gotoLive').onclick=()=>switchTab('live');
function importSummary(r,parsed){
 return 'Đã thêm '+r.added+'; trùng '+(r.skipped+parsed.duplicates)+'; dòng lỗi '+parsed.invalid+
 (parsed.discarded?'; đã bỏ trường mật khẩu/mã/cookie ở '+parsed.discarded+' dòng.':'.')
}
async function addParsed(parsed){
 if(!parsed.identifiers.length){showActionError('Không tìm thấy email/tên hợp lệ. Dòng có dấu | phải bắt đầu bằng email.');return false}
 return action('add',[parsed.identifiers],r=>importSummary(r,parsed))
}
$('accountName').addEventListener('paste',e=>{
 const raw=e.clipboardData?.getData('text')||'';
 if(!raw.includes('|'))return;
 e.preventDefault();const parsed=MuseAccountImport.parse(raw);
 if(parsed.identifiers.length!==1||parsed.invalid){showActionError('Dùng Thêm hàng loạt cho nhiều tài khoản.');return}
 $('accountName').value=parsed.identifiers[0];resultMessage('Đã lấy email đầu dòng; bỏ các trường nhạy cảm.')
});
$('accountForm').onsubmit=async e=>{
 e.preventDefault();const field=$('accountName'),name=field.value.trim();
 if(!name){resultMessage('Hãy nhập tên hoặc email tài khoản.',true);field.focus();return}
 $('addOne').disabled=true;
 try{const parsed=MuseAccountImport.parse(name);if(await addParsed(parsed))field.value=''}
 catch(err){showActionError(err.message)}
 finally{$('addOne').disabled=false;field.focus()}
};
$('retryConnection').onclick=()=>refresh(true);
$('seed').onclick=()=>action('seed',[],'Đã nạp dữ liệu mẫu.');
$('checkAll').onclick=()=>action('check',[],'Đã cập nhật thời điểm kiểm tra demo (không xác minh Muse).');
$('import').onclick=()=>$('importInput').click();
$('importInput').onchange=async e=>{
 const file=e.target.files[0];e.target.value='';if(!file)return;
 if(file.size>1000000){showActionError('File tối đa 1 MB.');return}
 try{
   const csv=file.name.toLowerCase().endsWith('.csv');
   if(!csv&&!file.name.toLowerCase().endsWith('.txt'))throw Error('Chỉ hỗ trợ TXT/CSV.');
   await addParsed(MuseAccountImport.parse(await file.text(),csv))
 }catch(err){showActionError(err.message)}
};
$('bulk').onclick=()=>modal('Thêm tài khoản hàng loạt','<p>Mỗi dòng một email hoặc cấu trúc email | thông tin khác. Chỉ email đầu dòng được giữ; các trường còn lại bị bỏ trước khi gửi đến server.</p><label>Danh sách<textarea rows="7" id="names" required autocomplete="off" spellcheck="false" placeholder="studio@example.com"></textarea></label>','Thêm',async()=>{
 const field=$('names'),parsed=MuseAccountImport.parse(field.value);
 field.value=parsed.identifiers.join('\n');
 return addParsed(parsed)
});
$('cards').onchange=e=>{const field=e.target.dataset.field;if(!field)return;const id=e.target.closest('.card').dataset.id;const value=field==='note'?e.target.value:field==='accept'?Number(e.target.checked):Number(e.target.value);action('update',[id,{[field]:value}],null)};
$('cards').onclick=e=>{const b=e.target.closest('button[data-act]');if(!b)return;const a=state.accounts.find(x=>x.id===b.closest('.card').dataset.id);if(!a)return;switch(b.dataset.act){
 case 'live':switchTab('live');liveMessage('Hãy xác nhận đúng tài khoản của bạn trong Muse Code. Studio không tự đăng nhập theo thẻ.');break;
 case 'check':action('check',[a.id],'Đã cập nhật thời điểm kiểm tra demo.');break;
 case 'copy':action('copy',[a.name],'Đã sao chép tên tài khoản.');break;
 case 'delete':modal('Xóa tài khoản','<p>Xóa '+esc(a.name)+' và lịch sử tác vụ? Thư mục profile trình duyệt vẫn giữ trên máy; xóa thủ công nếu cần.</p>','Xóa',()=>action('delete',[a.id],'Đã xóa tài khoản.'));break;
 case 'login':if(state.playwright_available===false){notify('Cài Playwright bằng assets/muse/install-browser.bat trước.',true);break}modal('Đăng nhập thủ công','<p>Nhập địa chỉ HTTPS chính thức của dịch vụ. Chrome/Edge sẽ mở profile riêng; bạn tự đăng nhập, rồi đóng trình duyệt. Không lưu mật khẩu trong SQLite.</p><label>URL đăng nhập<input type="url" id="url" required placeholder="https://..." value="'+esc(a.login_url)+'"></label>','Mở trình duyệt',()=>action('login',[a.id,$('url').value],'Đã yêu cầu mở trình duyệt. Trạng thái demo không tự thay đổi.'));break;
 case 'edit':modal('Cài đặt tài khoản','<p>Trạng thái và hạn mức dưới đây là dữ liệu mô phỏng, không phải quota Muse thật.</p><label>Trạng thái demo<select id="status">'+Object.entries(statusName).map(([k,v])=>'<option value="'+k+'" '+(k===a.status?'selected':'')+'>'+v+'</option>').join('')+'</select></label><label>Quota cơ bản<input type="number" id="quota" min="1" max="1000000" required value="'+a.quota+'"></label><label>Quota bổ sung<input type="number" id="extra" min="0" max="1000000" required value="'+a.extra+'"></label><label>Đã dùng (tổng)<input type="number" id="used" min="0" max="1000000" required value="'+a.used+'"></label>','Lưu',()=>action('update',[a.id,{status:$('status').value,quota:Number($('quota').value),extra:Number($('extra').value),used:Number($('used').value)}]));break;
}}
$('pause').onclick=()=>action('pause',[!state.paused],state.paused?'Đã bắt đầu hàng đợi demo.':'Đã tạm dừng nhận tác vụ mới.');
$('newTask').onclick=()=>{if(!state.accounts.length){notify('Hãy thêm tài khoản trước.',true);return}modal('Tạo tác vụ mô phỏng','<label>Tài khoản<select id="targetAccount">'+state.accounts.map(a=>'<option value="'+a.id+'">'+esc(a.name)+'</option>').join('')+'</select></label><label>Loại tác vụ<select id="kind"><option value="image">Ảnh (3 đơn vị)</option><option value="text">Chữ (1 đơn vị)</option><option value="video">Video (12 đơn vị)</option></select></label><label>Mô tả<textarea id="prompt" required maxlength="4000" rows="4" placeholder="Nội dung mô phỏng..."></textarea></label><p>Tác vụ chạy cục bộ và không gọi Muse. Tài khoản do bạn chọn sẽ không tự thay đổi.</p>','Thêm vào hàng đợi',()=>action('enqueue',[$('targetAccount').value,$('kind').value,$('prompt').value],'Đã thêm tác vụ.'))};
$('taskRows').onclick=e=>{const b=e.target.closest('[data-cancel]');if(b)action('cancel',[b.dataset.cancel],'Đã hủy tác vụ.')};
let liveJobs=[];
function liveMessage(message,error=false){
 const el=$('liveResult');el.textContent=message;el.className=error?'error':'';el.hidden=false;notify(message,error)
}
function renderLiveJobs(){
 $('liveJobs').innerHTML=liveJobs.length?liveJobs.map(j=>`<article class="live-job" data-job="${esc(j.id)}">
 <h4>${j.kind==='video'?'Video':'Ảnh'} · ${j.files.length?'Có file kết quả':'Đang chờ tạo trong Muse Code'}</h4>
 <small>${esc(j.folder)}</small>
 <textarea rows="3" readonly>${esc(j.prompt)}</textarea>
 <div class="toolbar"><button data-live="copy" class="secondary">Sao chép prompt</button><button data-live="launch" class="primary">Mở Muse Code / Đăng nhập</button><button data-live="folder" class="secondary">Mở thư mục</button></div>
 <div>${j.files.length?j.files.map(f=>`<div class="live-file"><span>${esc(f.name)} · ${(f.bytes/1048576).toFixed(2)} MB</span><button class="secondary" data-live="export" data-file="${esc(f.name)}">Xuất vào Studio</button></div>`).join(''):'<p>Chưa có ảnh/video. Sau khi tạo xong, bấm Làm mới kết quả.</p>'}</div>
 </article>`).join(''):'<div class="empty">Chưa có tác vụ thật. Hãy chuẩn bị prompt ở trên.</div>';
}
async function refreshLive(){
 try{
   const status=await api('live_status');
   $('liveStatus').textContent=!status.windows?'Chức năng mở CLI tự động hỗ trợ Windows.':status.installed?(status.terminal_open?'Muse Code đang mở.':'Đã tìm thấy Muse Code. Hãy xác nhận phiên đăng nhập trong terminal.'):'Chưa tìm thấy Muse Code. Cài đặt theo hướng dẫn của Meta.';
   if(status.environment_api_key)$('liveStatus').textContent+=' Có META_API_KEY trong môi trường; hãy bỏ key khỏi phiên chạy Studio nếu cần dùng đăng nhập trình duyệt.';
   $('liveInstall').hidden=status.installed||!status.windows;
   liveJobs=await api('live_jobs');renderLiveJobs()
 }catch(e){liveMessage('Không kiểm tra được: '+e.message,true)}
}
$('checkLive').onclick=refreshLive;$('refreshLiveJobs').onclick=refreshLive;
$('copyInstall').onclick=async()=>{try{await navigator.clipboard.writeText($('installCommand').textContent);liveMessage('Đã sao chép lệnh cài đặt chính thức.')}catch(e){liveMessage('Không sao chép được; hãy chọn văn bản để sao chép.',true)}};
$('liveForm').onsubmit=async e=>{
 e.preventDefault();$('prepareLive').disabled=true;
 try{await api('live_create',$('liveKind').value,$('livePrompt').value.trim());$('livePrompt').value='';await refreshLive();liveMessage('Đã chuẩn bị. Bấm Sao chép prompt và Mở Muse Code, tự đăng nhập rồi gửi prompt trong terminal.')}
 catch(e){liveMessage(e.message,true)}finally{$('prepareLive').disabled=false}
};
$('liveJobs').onclick=async e=>{
 const b=e.target.closest('[data-live]');if(!b)return;
 const job=liveJobs.find(j=>j.id===b.closest('[data-job]').dataset.job);if(!job)return;
 b.disabled=true;
 try{
   switch(b.dataset.live){
   case 'copy':await navigator.clipboard.writeText(job.prompt);liveMessage('Đã sao chép prompt. Dán vào Muse Code và kiểm tra trước khi gửi.');break;
   case 'launch':await api('live_launch',job.id);liveMessage('Đã yêu cầu mở Muse Code. Đăng nhập qua trình duyệt nếu cần, xác nhận tài khoản và gói sử dụng trước khi gửi prompt.');break;
   case 'folder':await api('live_folder',job.id);liveMessage('Đã mở thư mục tác vụ.');break;
   case 'export':{
    const out=await api('live_export',job.id,b.dataset.file);liveMessage('Đã xuất file vào '+out.path);
    const a=document.createElement('a');a.href='/'+out.path;a.target='_blank';a.rel='noopener';a.textContent=' Mở file kết quả';$('liveResult').append(a);break
   }}
 }catch(err){liveMessage(err.message,true)}finally{b.disabled=false}
};
refresh(true);setInterval(()=>{if(!$('modal').open && document.visibilityState!=='hidden')refresh()},1500);
