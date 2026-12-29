const $=s=>document.querySelector(s);let token=localStorage.getItem("pk10token")||"",mode="login",adminTab="draws";
async function api(p,o={}){o.headers={...(o.headers||{}),...(token?{Authorization:"Bearer "+token}:{})};if(o.body){o.headers["Content-Type"]="application/json";o.body=JSON.stringify(o.body)}let r=await fetch("/api"+p,o),d=await r.json().catch(()=>({}));if(!r.ok)throw Error(d.detail||"请求失败");return d}
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const balls=a=>'<div class="balls">'+a.map(n=>'<i class="ball">'+n+'</i>').join("")+'</div>';

async function loadMacau(){
 const status=$("#macauStatus"),view=$("#macauLatest"),hist=$("#macauHistory");
 try{
  const d=await api("/macau/latest");
  const changed=view.dataset.issue!==d.issue;
  const ageHours=(Date.now()-new Date(d.draw_time.replace(" ","T")+"Z").getTime())/3600000;
  status.textContent=(ageHours>24?"⚠ 接口有响应，但返回开奖时间已超过24小时，暂不能确认数据实时性。":"接口连接正常 · 第三方数据")+" · 开奖时间："+d.draw_time+" · 最近获取："+d.fetched_at;
  view.dataset.issue=d.issue;
  view.innerHTML='<div class="macau-card"><b>第 '+esc(d.issue)+' 期</b><div class="macau-balls">'+d.numbers.map((n,i)=>'<i class="macau-ball '+(changed?'reveal':'')+'" style="--delay:'+(i*0.16)+'s">'+n+'</i>').join('')+'</div><small>号码顺序按接口返回 · 共10个号码</small></div>';
  const hs=await api("/macau/history");
  hist.innerHTML=hs.map(x=>'<div class="macau-history-row"><b>'+esc(x.issue)+'</b><span>'+esc(x.draw_time)+'</span><div class="macau-balls compact">'+x.numbers.map(n=>'<i class="macau-ball">'+n+'</i>').join('')+'</div></div>').join('')||"暂无已保存记录";
 }catch(e){status.textContent="暂时无法取得经过校验的第三方开奖数据："+e.message; if(!view.innerHTML)view.textContent="当前不显示未经核实的号码。"}
}

async function load(){try{let [d,s,n]=await Promise.all([api("/draws"),api("/stats"),api("/notices")]);$("#latest").innerHTML=d.slice(0,3).map(x=>'<div class="draw"><b>'+esc(x.issue)+'</b>'+balls(x.numbers)+'</div>').join("");render(d);$("#stats").innerHTML='<div class="stats"><div>统计期数<b>'+s.periods+'</b></div><div>冠亚和大<b>'+s.top2.big+'</b></div><div>冠亚和小<b>'+s.top2.small+'</b></div><div>冠亚和单<b>'+s.top2.odd+'</b></div><div>冠亚和双<b>'+s.top2.even+'</b></div></div>';$("#freq").innerHTML=s.frequency.map((v,i)=>'<span class="freq">'+(i+1)+'号：'+v+'次</span>').join("");$("#notices").innerHTML=n.map(x=>'<div class="notice"><b>'+esc(x.title)+'</b><p>'+esc(x.body)+'</p></div>').join("")}catch(e){$("#latest").textContent=e.message}}
function render(d){$("#rows").innerHTML=d.map(x=>'<div class="row"><b>'+esc(x.issue)+'</b>'+balls(x.numbers)+' <small>模拟数据</small></div>').join("")}
$("#search").onclick=async()=>render(await api("/draws?q="+encodeURIComponent($("#q").value)));
$("#loginBtn").onclick=()=>openAuth("login");function openAuth(m){mode=m;$("#mt").textContent=m==="login"?"用户登录":"用户注册";$("#submit").textContent=m==="login"?"登录":"注册";$("#msg").textContent="";$("#modal").classList.remove("hide")}
$("#toggle").onclick=()=>openAuth(mode==="login"?"register":"login");$("#close").onclick=()=>$("#modal").classList.add("hide");
$("#submit").onclick=async()=>{try{let x=await api("/"+(mode==="login"?"login":"register"),{method:"POST",body:{username:$("#username").value,password:$("#password").value}});token=x.token;localStorage.setItem("pk10token",token);$("#modal").classList.add("hide");$("#loginBtn").textContent=x.user.username;alert("登录成功")}catch(e){$("#msg").textContent=e.message}};
$("#adminBtn").onclick=async()=>{if(!token){openAuth("login");return}try{let u=await api("/me");if(!u.admin)throw Error("当前账号不是管理员");admin()}catch(e){alert(e.message)}};
async function admin(){let el=$("#admin");el.innerHTML='<div class="adminbox"><h3>后台管理</h3><button data-t="draws">开奖管理</button><button data-t="users">用户管理</button><button data-t="notices">公告管理</button><button data-t="logs">操作日志</button><div id="ac"></div></div>';el.querySelectorAll("[data-t]").forEach(b=>b.onclick=()=>tab(b.dataset.t));tab("draws")}
async function tab(t){let el=$("#ac");try{if(t==="draws"){let ds=await api("/draws?limit=500");el.innerHTML='<h3>新增模拟开奖</h3><input id="di" placeholder="期号"><input id="dn" value="1,2,3,4,5,6,7,8,9,10"><button id="add">新增</button>'+ds.map(d=>'<div class="row">'+esc(d.issue)+' · '+d.numbers.join(',')+' <button data-del="'+d.id+'">删除</button></div>').join("");$("#add").onclick=async()=>{try{await api("/admin/draws",{method:"POST",body:{issue:$("#di").value,numbers:$("#dn").value.split(",").map(Number)}});tab(t);load()}catch(e){alert(e.message)}};el.querySelectorAll("[data-del]").forEach(b=>b.onclick=async()=>{if(confirm("删除此模拟记录？")){await api("/admin/draws/"+b.dataset.del,{method:"DELETE"});tab(t);load()}})}
else if(t==="users"){let us=await api("/admin/users");el.innerHTML=us.map(u=>'<div class="row">'+esc(u.username)+' · '+(u.active?"正常":"停用")+' '+(!u.admin?'<button data-u="'+u.id+'" data-a="'+(!u.active)+'">切换状态</button>':'管理员')+'</div>').join("");el.querySelectorAll("[data-u]").forEach(b=>b.onclick=async()=>{await api("/admin/users/"+b.dataset.u+"/status",{method:"PATCH",body:{active:b.dataset.a==="true"}});tab(t)})}
else if(t==="notices"){let ns=await api("/admin/notices");el.innerHTML='<input id="nt" placeholder="公告标题"><input id="nb" placeholder="公告内容"><button id="na">发布</button>'+ns.map(n=>'<div class="row">'+esc(n.title)+' <button data-nd="'+n.id+'">删除</button></div>').join("");$("#na").onclick=async()=>{await api("/admin/notices",{method:"POST",body:{title:$("#nt").value,body:$("#nb").value,published:true}});tab(t);load()};el.querySelectorAll("[data-nd]").forEach(b=>b.onclick=async()=>{await api("/admin/notices/"+b.dataset.nd,{method:"DELETE"});tab(t);load()})}
else{let ls=await api("/admin/logs");el.innerHTML=ls.map(x=>'<div class="row">'+esc(x.action)+' · '+esc(x.detail)+' · '+esc(x.created)+'</div>').join("")||"暂无日志"}}catch(e){el.textContent=e.message}}
load();loadMacau();setInterval(loadMacau,30000);