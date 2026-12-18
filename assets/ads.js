/* Vermilion Times ads: fills labeled ad slots from /data/ads.json. Empty slots stay hidden. */
(function(){
  var slots=document.querySelectorAll('[data-ad-slot]');
  var adv=document.querySelector('[data-adv-page]');
  if(!slots.length&&!adv) return;
  function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
  function today(){var d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
  function safeUrl(u){u=String(u||'');return /^(https?:)?\/\//.test(u)||u.charAt(0)==='/'?u:''}
  fetch('/data/ads.json',{cache:'no-store'}).then(function(r){return r.json()}).then(function(d){
    var t=today();
    var live=(d.campaigns||[]).filter(function(c){return c.status==='active'&&(!c.start||c.start<=t)&&(!c.end||c.end>=t)&&c.creative});
    var advById={};(d.advertisers||[]).forEach(function(a){advById[a.id]=a});
    slots.forEach(function(el){
      var p=el.getAttribute('data-ad-slot');
      var pool=live.filter(function(c){return (c.placements||[]).indexOf(p)>=0});
      if(!pool.length) return;
      var c=pool[Math.floor(Math.random()*pool.length)], a=advById[c.advertiser]||{};
      var name=esc(a.name||c.name||'Advertiser'), url=safeUrl(c.url||a.url);
      var img='<img src="'+esc(safeUrl(c.creative))+'" alt="'+esc(c.alt||('Advertisement: '+(a.name||'')))+'" loading="lazy">';
      if(p==='spotlight'){
        el.innerHTML='<p class="ad-label">Sponsored Business Spotlight</p><div class="ad-spot">'+img+'<div><h3>'+name+'</h3><p>'+esc(c.text||'')+'</p>'+(url?'<a class="btn" href="'+esc(url)+'" rel="sponsored noopener" target="_blank">Visit '+name+'</a>':'')+'</div></div>';
      }else{
        el.innerHTML='<p class="ad-label">Advertisement</p>'+(url?'<a href="'+esc(url)+'" rel="sponsored noopener" target="_blank">'+img+'</a>':img);
      }
      el.classList.add('ad-on');
    });
    if(adv){
      var aud=document.querySelector('[data-aud]');
      fetch('/data/audience.json',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){
        if(!aud) return;
        aud.innerHTML=(s.stats||[]).map(function(x){return '<div><b>'+esc(x.value)+'</b><span>'+esc(x.label)+'</span></div>'}).join('');
        var n=document.querySelector('[data-aud-note]'); if(n) var M=['Jan.','Feb.','March','April','May','June','July','Aug.','Sept.','Oct.','Nov.','Dec.'],q=String(s.as_of||'').split('-'),ds=q.length===3?M[+q[1]-1]+' '+(+q[2])+', '+q[0]:(s.as_of||'');n.textContent=(s.period||'')+', as of '+ds+'. Source: '+(s.source||'')+'. Views count each time content was shown and include repeat views; they are not a guarantee of ad results.';
      }).catch(function(){});
      var pk=document.querySelector('[data-pkgs]');
      if(pk&&d.packages) pk.innerHTML=d.packages.map(function(p){
        return '<article class="pkg'+(p.featured?' pkg-feat':'')+(p.available===false?' pkg-off':'')+'" data-pkg="'+esc(p.id)+'">'+(p.featured?'<p class="pkg-tag">Recommended</p>':'')+'<h3>'+esc(p.name)+'</h3><p class="pkg-price">$'+Number(p.price).toLocaleString()+'<span>'+(p.per==='month'?'/month':' one-time')+'</span></p><ul>'+(p.deliverables||[]).map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ul>'+(p.available===false?'<p class="pkg-sold">Currently unavailable</p>':'<a class="btn" href="#ad-request" data-pick="'+esc(p.name)+'">Choose this package</a>')+'</article>'}).join('');
      document.addEventListener('click',function(e){var b=e.target.closest('[data-pick]');if(!b)return;var s=document.getElementById('ad-package');if(s)s.value=b.getAttribute('data-pick')});
    }
  }).catch(function(){});
})();
/* Advertise page: tap a package to highlight its placements in the diagram */
(function(){
  if(!document.querySelector('[data-adv-page]')) return;
  function hl(id){
    document.querySelectorAll('.pkg').forEach(function(p){p.classList.toggle('sel',p.getAttribute('data-pkg')===id)});
    document.querySelectorAll('.mk-ad').forEach(function(m){m.classList.toggle('hl',(' '+m.getAttribute('data-for')+' ').indexOf(' '+id+' ')>=0)});
  }
  document.addEventListener('click',function(e){var p=e.target.closest('.pkg');if(p&&!e.target.closest('a'))hl(p.getAttribute('data-pkg'))});
  hl('monthly');
})();
