(function(){
  window.cbInitialSearch=location.search;
  var FY=window.pageYear;
  var has=function(o,k){return o!=null && Object.prototype.hasOwnProperty.call(o,k);};
  var table=document.querySelector('table');
  var tbody=table.querySelector('tbody');
  var ths=[].slice.call(table.querySelectorAll('thead th'));
  var LABELS=ths.map(function(t){return t.dataset.label||'';});
  function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  // ---- the data ----
  // The page carries its requests as JSON (#cbData) and draws only the rows near the screen,
  // since 3,800 rows of eleven cells took a phone more than ten seconds. Everything below works
  // on row objects: v holds the cells' values by column, d the fields a letter uses, and el the
  // row's <tr> once it has been drawn. A column that repeats its values is stored as its
  // distinct values (d) and each row's index into them (i).
  var DATA=JSON.parse(document.getElementById('cbData').textContent), N=DATA.n;
  function column(name){ var c=DATA.c[name]; if(!c) return function(){return '';};
    return Array.isArray(c)?function(i){return c[i];}:function(i){return c.d[c.i[i]];}; }
  var ATTRS=Object.keys(DATA.c).filter(function(k){return k.charAt(0)==='.';}).map(function(k){return [k.slice(1),column(k)];});
  var CELLS=LABELS.map(function(l){return l==='Years Requested'?null:column(l);});
  // '8 years', 'every year since FY2020' and 'FY2020, FY2021, ...' from a row's budget years,
  // counting this page's year and the earlier ones only.
  function yearsOf(hy){
    var seen={}; seen[FY]=1; (hy||'').split('|').forEach(function(y){ if(/^\d+$/.test(y)&&+y<=+FY) seen[y]=1; });
    var ys=Object.keys(seen).sort(), n=ys.length, run=+FY-(+ys[0])+1===n;
    return {v:n+' year'+(n===1?'':'s'), note:n<2?'':(run?'every year since FY':'since FY')+ys[0], list:ys.map(function(y){return 'FY'+y;}).join(', ')}; }
  var OMB=LABELS.indexOf('OMB Response'), AD='Adopted Budget', EX='Executive Budget';
  function two(r){ return r.d.os==='b'||r.d.os==='e'; }
  var rows=[];
  for(var ri=0;ri<N;ri++){
    var row={n:ri,d:{},v:null,raw:null,el:null,cf:null,s:null};
    ATTRS.forEach(function(a){ var x=a[1](ri); if(x!=='') row.d[a[0]]=x; });
    row.yrs=yearsOf(row.d.hy); row.facts=(DATA.facts||{})[ri]||null;
    row.raw=CELLS.map(function(c){return c?c(ri):row.yrs.v;});
    row.v=row.raw.map(function(x){return x.trim();});
    // OMB's two answers (page_data.py's OMB_FIELDS). Where they differ, the cell's text names both.
    row.omb=OMB<0?'':row.raw[OMB]; if(row.d.oe==='=') row.d.oe=row.omb;
    if(two(row)) row.v[OMB]=AD+': '+row.omb.trim()+' '+EX+': '+row.d.oe.trim();
    rows.push(row);
  }
  // Text as a search sees it: lowercase, one space between words, straight quotation marks.
  function norm(s){ return String(s).toLowerCase().replace(/[‘’ʼ]/g,"'").replace(/[“”]/g,'"').replace(/[\s\u00a0]+/g,' '); }
  function searchText(r){ if(r.s===null) r.s=norm(r.v.filter(function(x,i){return LABELS[i]!=='Years Requested';}).concat([r.d.loc||'']).join(' ')); return r.s; }
  var KIND=window.filterKind||{};
  var numeric={}; ths.forEach(function(t,i){if(/^(priority|years requested)$/i.test(t.dataset.label||'')) numeric[i]=true;});
  var countEl=document.getElementById('count');
  var q=document.getElementById('q');
  var filters={}, sortCol=-1, sortDir=1, term='', rawTerm='', commFilter='';
  var boardPdf=window.boardPdf||{}, repoUrl=window.repoUrl||'', boardName=window.boardName||{}, boardFull=window.boardFull||{};
  var boxes=[].slice.call(document.querySelectorAll('#boardList input'));
  var present={}; boxes.forEach(function(c){present[c.value]=1;});
  var bTotal=boxes.length;
  // boardPick holds boards shown on this page. absentReq holds boards the URL asked
  // for that have no requests this year; they stay in the URL so switching back to a
  // year that has them restores them, and they empty the view with a notice.
  var boardPick=new Set(), absentReq=[];
  function cell(r,ci){return r.v[ci];}
  function kindOf(ci){return KIND[ths[ci].dataset.label]==='set'?'set':'text';}
  var typeCol=-1,stanceCol=-1;
  ths.forEach(function(t,i){var l=(t.dataset.label||'').toLowerCase(); if(l==='type')typeCol=i; if(l.indexOf('stance')>-1)stanceCol=i;});
  function setCard(k,v){var e=document.querySelector('[data-card="'+k+'"]'); if(e)e.textContent=v;}
  // ---- clicking a value: the summary cards and a row's type, board, agency, stance and follow-up ----
  var colOf={}; ths.forEach(function(t,i){colOf[t.dataset.label]=i;});
  var boardCol=has(colOf,'Board')?colOf.Board:-1;
  var sumCards=[].slice.call(document.querySelectorAll('.cards .card'));
  // ---- drawing the rows ----
  // A row's type, board, agency, years, stance and follow-up are buttons (class cf) that filter
  // the table to that value. Their aria-pressed is set when the row is drawn and in apply().
  var STANCE={'Support':'support','Oppose':'oppose','Neutral/Unclear':'neutral'};
  var FU_SLUG={'Contact agency':'a','Contact elected officials':'e','Contact agency and elected officials':'ae',
    'Track with agency':'t','Use 311 or another channel':'c','No follow-up needed':'n'};
  function ombPart(budget,text){ return '<div class="omb-p"><span class="omb-b">'+budget+'</span>'+esc(text)+'</div>'; }
  function cellHtml(r,ci){
    var l=LABELS[ci], v=esc(r.raw[ci]), th=' data-th="'+esc(l)+'"';
    if(l==='Agency Stance') return '<td'+th+'><button class="pill cf i-'+(STANCE[r.v[ci]]||'neutral')+'">'+v.replace('/','/<wbr>')+'</button></td>';
    if(l==='Type') return '<td'+th+'><button class="pill cf ce-'+(r.v[ci]==='Expense'?'e':'c')+'">'+v+'</button></td>';
    if(l==='Board') return '<td class="board"'+th+'><button class="cf">'+v+'</button></td>';
    if(l==='Agency') return '<td class="agency"'+th+'><button class="cf">'+v+'</button></td>';
    if(l==='Years Requested') return '<td class="yrs"'+th+' title="Requested in '+esc(r.yrs.list)+'"><button class="cf">'+v+'</button>'+
      (r.yrs.note?'<span class="yrs-note">'+esc(r.yrs.note)+'</span>':'')+'</td>';
    if(l==='Follow-up') return '<td class="fu-td"'+th+'>'+(v?'<div class="fu-cell"><button class="pill fu-pill cf fu-'+(FU_SLUG[r.v[ci]]||'n')+'" title="'+esc(r.d.why||'')+'">'+v+'</button>'+
      (r.d.fa?'<span class="fu-dest">'+esc(r.d.fa)+'</span>':'')+'<button type="button" class="fu-btn">Draft letter</button></div>':'')+'</td>';
    if(l==='Priority') return '<td class="nowrap"'+th+'>'+v+'</td>';
    if(ci===OMB&&(two(r)||!r.d.os&&v)) return '<td class="wide"'+th+'>'+(two(r)?ombPart(AD,r.omb)+ombPart(EX,r.d.oe):ombPart(EX,r.omb))+'</td>';
    return '<td class="wide'+(l==='Title'?' mtitle':'')+'"'+th+'>'+v+
      (l==='Explanation'&&r.d.loc?'<span class="locline">Location: '+esc(r.d.loc)+'</span>':'')+'</td>';
  }
  var maker=document.createElement('template');
  function rowEl(r){
    if(r.el) return r.el;
    maker.innerHTML='<tr data-n="'+r.n+'" data-id="'+esc(r.d.id||'')+'" data-board="'+esc(r.d.board||'')+'">'+
      LABELS.map(function(l,ci){return cellHtml(r,ci);}).join('')+'</tr>';
    r.el=maker.content.firstChild;
    r.cf=[].map.call(r.el.getElementsByClassName('cf'),function(b){ var ci=b.closest('td').cellIndex; return {ci:ci,b:b,v:r.v[ci],p:null}; });
    if(window.cbOnRow) window.cbOnRow(r);
    return r.el;
  }
  // view is the rows the filters keep, in sort order, and drawn is how many of them are on the
  // page. More are drawn as the reader nears the end. A short view is drawn whole in idle time,
  // so the browser's find covers it, and printing or Ctrl+F draws every row of a longer one.
  var FIRST=40, STEP=60, IDLE=300, view=[], drawn=0, pressed=[], order=rows.slice(), idle=0;
  function draw(k){
    var end=Math.min(view.length,drawn+k), frag=document.createDocumentFragment();
    for(;drawn<end;drawn++){ var r=view[drawn], el=rowEl(r);
      for(var j=0;j<r.cf.length;j++){ var x=r.cf[j], p=pressed[x.ci]===x.v; if(x.p!==p){ x.p=p; x.b.setAttribute('aria-pressed',p); } }
      frag.appendChild(el); }
    tbody.appendChild(frag);
  }
  var tail=document.createElement('div'); tail.setAttribute('aria-hidden','true'); table.parentNode.insertBefore(tail,table.nextSibling);
  var io=window.IntersectionObserver?new IntersectionObserver(function(es){
    if(!es[es.length-1].isIntersecting||drawn>=view.length) return;
    draw(STEP); io.unobserve(tail); io.observe(tail);         // observing again checks whether the end is still near
  },{rootMargin:'1500px'}):null;
  if(io) io.observe(tail);
  var later=window.requestIdleCallback?function(f){return requestIdleCallback(f,{timeout:1000});}:function(f){return setTimeout(f,60);};
  function fill(){ var me=++idle; (function next(){ if(drawn<view.length&&(drawn<IDLE||!io)) later(function(){ if(me===idle){ draw(STEP); next(); } }); })(); }
  window.addEventListener('beforeprint',function(){ draw(view.length); });
  document.addEventListener('keydown',function(e){ if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&(e.key==='f'||e.key==='F')) draw(view.length); });
  // The one value a column's filter keeps, or null when it keeps none or several.
  function onlyVal(ci){var f=filters[ci]; if(!f||f.type!=='set') return null; var k=Object.keys(f.allowed); return k.length===1?k[0]:null;}
  function onlyBoard(){return (boardPick.size===1&&!absentReq.length)?Array.from(boardPick)[0]:null;}
  function toggleVal(ci,v){ if(onlyVal(ci)===v) delete filters[ci]; else {var al={}; al[v]=1; filters[ci]={type:'set',allowed:al};} apply(); }
  // A board's cell narrows the board menu to that board. Clicking it again brings back the
  // boards selected before, or every board when there is none to go back to.
  var prevBoards=null;
  function toggleBoard(b){
    if(onlyBoard()===b){ var pv=prevBoards; prevBoards=null;
      boardPick=new Set(pv?pv.pick:boxes.map(function(c){return c.value;})); absentReq=pv?pv.absent:[]; }
    else { prevBoards={pick:Array.from(boardPick),absent:absentReq.slice()}; boardPick=new Set([b]); absentReq=[]; }
    boxes.forEach(function(c){c.checked=boardPick.has(c.value);});
    updBoard();
  }
  // ?id= shows one request (a link from the stories page), or several with commas between them (the
  // planner's years, which say what they are about in ?for=). Ids this year's page lacks are ignored.
  var reqId='', reqSet={}, reqFor='';    // requests, by their ids or their tracking codes
  function isReq(r){ return has(reqSet,r.d.id)||has(reqSet,r.d.tc); }
  function setReq(ids,what){ reqSet={}; String(ids||'').split(',').forEach(function(s){ if(s.trim()) reqSet[s.trim()]=1; });
    reqId=rows.some(isReq)?Object.keys(reqSet).join(','):''; reqFor=reqId?String(what||'').slice(0,80):''; }
  function rowOk(r){
    if(reqId && !isReq(r)) return false;
    if(absentReq.length && boardPick.size===0) return false;
    if(boardPick.size && !boardPick.has(r.d.board)) return false;
    if(commFilter && ((r.d.committees||'').split('|').indexOf(commFilter)===-1)) return false;
    for(var ci in filters){var f=filters[ci], v=cell(r,+ci);
      if(f.type==='set'){ if(!has(f.allowed,v)) return false; }
      else if(f.type==='text'){ var ft=norm(f.q), st=ft.charAt(0)==='^', at=norm(v).indexOf(st?ft.slice(1):ft);   // ^ means "starts with"
        if(st?at!==0:at===-1) return false; }}
    if(term && searchText(r).indexOf(term)===-1) return false;
    if(window.cbRowFilter && !window.cbRowFilter(r)) return false;
    return true;
  }
  function renderNotice(){
    var n=document.getElementById('notice'); if(!n) return;
    if(!absentReq.length){n.style.display='none'; n.textContent=''; return;}
    var names=absentReq.map(function(b){return has(boardName,b)?boardName[b]:b;});
    n.textContent=(names.length===1?names[0]+' has':names.join(', ')+' have')+' no FY'+FY+' requests in NYC Open Data\'s Register or in DCP\'s Statement PDFs.';
    n.style.display='block';
  }
  // Clearing a chip moves the focus to the chip that takes its place, or to the search box.
  function chipFocus(i){ var xs=document.querySelectorAll('#chips .chip button[aria-label]'); (xs[Math.min(i,xs.length-1)]||q).focus({preventScroll:true}); }
  function renderChips(){
    var box=document.getElementById('chips'); if(!box) return;
    box.innerHTML='';
    if(reqId){ var some=rows.filter(isReq), one=some[0], c1=document.createElement('span'), x1=document.createElement('button');
      c1.className='chip'; c1.innerHTML=some.length===1?'<span><b>Request:</b> '+esc(one.v[LABELS.indexOf('Title')].slice(0,80))+'</span>'
        :'<span><b>'+esc(reqFor||'Requests in the link')+':</b> '+some.length+' requests</span>';
      x1.type='button'; x1.title='Show the other requests'; x1.setAttribute('aria-label',some.length===1?'Clear the single request':'Clear these requests'); x1.textContent='×'; x1.onclick=function(){setReq(''); apply(); chipFocus(0);};
      c1.appendChild(x1); box.appendChild(c1); }
    Object.keys(filters).forEach(function(ci){
      var f=filters[ci], lab=ths[ci].dataset.label||'', txt;
      if(f.type==='set'){var v=Object.keys(f.allowed);
        txt=v.length? v.slice(0,3).join(', ')+(v.length>3?' +'+(v.length-3)+' more':'') : 'none';}
      else txt=f.q.charAt(0)==='^'?'starts with “'+f.q.slice(1)+'”':'contains “'+f.q+'”';
      var s=document.createElement('span'); s.className='chip';
      // The chip's label opens its column's filter menu, which a phone can reach no other way.
      s.innerHTML='<button type="button" class="chip-edit" title="Change this filter"><b>'+esc(lab)+':</b> '+esc(txt)+'</button>';
      var ed=s.firstChild; ed.dataset.label=lab;
      ed.onclick=function(e){e.stopPropagation();
        if(menu.style.display==='block'&&menu.dataset.ci==ci){menu.style.display='none'; return;}
        menu.dataset.ci=ci; openMenu(+ci,ed);};
      var x=document.createElement('button'); x.type='button'; x.title='Clear this filter'; x.setAttribute('aria-label','Clear '+lab+' filter'); x.textContent='×';
      x.onclick=function(){var i=[].indexOf.call(document.querySelectorAll('#chips .chip button[aria-label]'),x); delete filters[ci]; apply(); chipFocus(i);};
      s.appendChild(x); box.appendChild(s);
    });
  }
  function apply(){
    var n=0,exp=0,cap=0,sup=0,opp=0,neu=0;
    // A value button is pressed when its column's filter keeps only that value.
    var pv=pressed=ths.map(function(t,i){return i===boardCol?onlyBoard():onlyVal(i);});
    view=order.filter(rowOk);
    // One request opened from a link gives way when another choice (a board, a search) hides it.
    if(reqId&&!view.length){ setReq(''); view=order.filter(rowOk); }
    view.forEach(function(r){ n++; var ty=cell(r,typeCol),st=cell(r,stanceCol);
      if(ty==='Expense')exp++; else if(ty==='Capital')cap++;
      if(st==='Support')sup++; else if(st==='Oppose')opp++; else neu++; });
    // The button just clicked keeps the keyboard focus when its row is still drawn.
    var held=document.activeElement; if(!held||!tbody.contains(held)) held=null;
    tbody.textContent=''; drawn=0; draw(Math.max(FIRST,firstDraw)); if(urlReady) firstDraw=0; fill();
    if(held&&held.isConnected&&document.activeElement!==held) held.focus({preventScroll:true});
    countEl.textContent=n+' / '+rows.length+' rows';
    setCard('requests',n);setCard('expense',exp);setCard('capital',cap);
    setCard('support',sup);setCard('oppose',opp);setCard('neutral',neu);
    sumCards.forEach(function(b){var c=b.dataset.col;
      if(c) b.setAttribute('aria-pressed',pv[colOf[c]]===b.dataset.val);
      else b.classList.toggle('on',!has(filters,typeCol)&&!has(filters,stanceCol));});
    ths.forEach(function(t,i){
      var fn=t.querySelector('.th-funnel'); if(fn) fn.classList.toggle('active',has(filters,i));
      var ar=t.querySelector('.th-arrow'); if(ar) ar.textContent=(sortCol===i)?(sortDir===1?' ▲':' ▼'):'';
      if(sortCol===i) t.setAttribute('aria-sort',sortDir===1?'ascending':'descending'); else t.removeAttribute('aria-sort');
    });
    renderNotice(); renderChips(); setStick();
    writeURL(); toTop();
    // The follow-up cards are redrawn on cb:applied. Keep the keyboard focus on the same card.
    var fc=document.getElementById('fuCards'), ae=document.activeElement, fi=-1;
    if(fc&&ae&&fc.contains(ae)) fi=[].indexOf.call(fc.querySelectorAll('button'),ae);
    try{ document.dispatchEvent(new CustomEvent('cb:applied')); }catch(e){}
    if(fi>-1&&!fc.contains(document.activeElement)){var nb=fc.querySelectorAll('button')[fi]; if(nb) nb.focus();}
  }
  // A filter, search or sort made from far down the table shows its results from the first one.
  function toTop(){
    if(document.readyState==='loading') return;
    var c=document.querySelector('.controls'), low=c&&getComputedStyle(c).position==='sticky'?c.offsetHeight:0, d=table.getBoundingClientRect().top-low;
    if(d<-1){ window.scrollBy(0,d); if(menu.style.display==='block') placeMenu(); } }
  // Coming Back to this page, or reloading it, draws as many rows as it had, so the browser can
  // return to the same place in it.
  var firstDraw=0, BACK='cbDrawn:'+location.pathname;
  try{ var nav=performance.getEntriesByType('navigation')[0];
    if(nav&&(nav.type==='back_forward'||nav.type==='reload')) firstDraw=+sessionStorage.getItem(BACK)||0; }catch(e){}
  window.addEventListener('pagehide',function(){ try{ sessionStorage.setItem(BACK,drawn); }catch(e){} });
  // For the follow-up controls and letters: the rows, a row's value by column name, the row a
  // <tr> shows, and to read and set a column's checkbox filter and count a column's values over
  // the rows every other filter keeps.
  // Runs a change and puts the row r, or the row that takes its place when the change hides it,
  // where r was on the screen, drawing the table down to it. Returns that row.
  function hold(r,change){
    var top=r.el&&r.el.isConnected?r.el.getBoundingClientRect().top:null, i=view.indexOf(r); change();
    var at=view.indexOf(r); if(at<0) at=Math.min(Math.max(i,0),view.length-1); if(at<0) return null;
    if(at>=drawn) draw(at+20-drawn);
    if(top!==null) window.scrollBy(0,view[at].el.getBoundingClientRect().top-top);
    return view[at]; }
  window.cbTable={
    rows:rows, hold:hold,
    value:function(r,label){ var i=this.col(label); return i<0?'':r.v[i]; },
    rowOf:function(tr){ return rows[+tr.dataset.n]; },
    col:function(label){ for(var i=0;i<ths.length;i++) if(ths[i].dataset.label===label) return i; return -1; },
    getSet:function(label){ var f=filters[this.col(label)]; return f&&f.type==='set'?Object.keys(f.allowed):null; },
    setSet:function(label,vals){ var ci=this.col(label); if(ci<0) return;
      if(vals){ var al={}; vals.forEach(function(v){al[v]=1;}); filters[ci]={type:'set',allowed:al}; } else delete filters[ci];
      apply(); },
    countBy:function(label,extra){ var ci=this.col(label), saved=filters[ci], rf=window.cbRowFilter, out={};
      delete filters[ci]; window.cbRowFilter=null;
      rows.forEach(function(r){ if(rowOk(r)){ var v=cell(r,ci); out[v]=(out[v]||0)+1; if(extra&&extra(r)) out.__extra=(out.__extra||0)+1; } });
      if(saved) filters[ci]=saved; window.cbRowFilter=rf; return out; },
    visible:function(){ return rows.filter(rowOk); },
    apply:function(){ apply(); }
  };
  var collator=new Intl.Collator(undefined,{numeric:true});
  function doSort(ci,dir){
    sortCol=ci; sortDir=dir; var num=numeric[ci];
    var ms=document.getElementById('msort'); if(ms) ms.value=ci+'.'+(dir===1?'asc':'desc');
    order=rows.slice().sort(function(a,b){
      var x=cell(a,ci), y=cell(b,ci);
      if(num){var xn=parseFloat(x), yn=parseFloat(y), xa=isNaN(xn), ya=isNaN(yn);
        if(xa||ya) return (xa&&ya)? x.localeCompare(y) : (xa?1:-1);   // "CS" and blanks sort last either way
        return (xn-yn)*dir;}
      return collator.compare(x,y)*dir;
    });
    apply();
  }
  function distinct(ci){var seen={},out=[]; rows.forEach(function(r){var v=cell(r,ci); if(!has(seen,v)){seen[v]=1; out.push(v);}}); return out;}
  var menu=document.createElement('div'); menu.className='colmenu'; menu.style.display='none';
  document.body.appendChild(menu);
  menu.addEventListener('click',function(e){e.stopPropagation();});
  // Escape, or Tab past either end, closes the menu and returns to the button that opened it.
  var opener=null;
  function closeMenu(){ if(menu.style.display!=='block') return; menu.style.display='none';
    var o=opener; opener=null; if(o&&!o.isConnected&&o.dataset.label) o=[].filter.call(document.querySelectorAll('.chip-edit'),function(b){return b.dataset.label===o.dataset.label;})[0];
    if(o&&o.isConnected) o.focus(); }
  menu.addEventListener('keydown',function(e){
    if(e.key==='Escape'){ e.stopPropagation(); closeMenu(); }
    if(e.key==='Tab'){ var f=[].filter.call(menu.querySelectorAll('button,input'),function(x){return x.getClientRects().length;});
      if(document.activeElement===(e.shiftKey?f[0]:f[f.length-1])){ e.preventDefault(); closeMenu(); } } });
  document.addEventListener('click',function(){menu.style.display='none'; var bp=document.getElementById('boardPanel'); if(bp)bp.style.display='none';});
  function mkBtn(txt,cls,fn){var b=document.createElement('button'); b.type='button'; b.className=cls; b.textContent=txt; b.onclick=fn; return b;}
  function openMenu(ci,thEl){
    menu.innerHTML='';
    var title=document.createElement('div'); title.className='cm-title'; title.textContent='Filter: '+(thEl.dataset.label||''); menu.appendChild(title);
    if(kindOf(ci)==='set'){
      var vals=distinct(ci).sort(function(a,b){return a.localeCompare(b,undefined,{numeric:true});});
      var cur=(has(filters,ci)&&filters[ci].type==='set')?filters[ci].allowed:null;
      var working={}; vals.forEach(function(v){working[v]=cur?has(cur,v):true;});
      function commit(){
        var on=vals.filter(function(v){return working[v];});
        if(on.length===vals.length) delete filters[ci];
        else {var al={}; on.forEach(function(v){al[v]=1;}); filters[ci]={type:'set',allowed:al};}
        apply();
      }
      var list=document.createElement('div'); list.className='cm-list';
      if(vals.length>8){
        var fs=document.createElement('input'); fs.className='cm-search'; fs.placeholder='filter values…';
        fs.oninput=function(){var t=fs.value.toLowerCase();
          [].forEach.call(list.children,function(o){o.style.display=o.dataset.v.toLowerCase().indexOf(t)>-1?'':'none';});};
        menu.appendChild(fs);
      }
      var ctrl=document.createElement('div'); ctrl.className='cm-ctrl';
      ctrl.appendChild(mkBtn('All','cm-mini',function(){vals.forEach(function(v){working[v]=true;});
        [].forEach.call(list.querySelectorAll('input'),function(c){c.checked=true;}); commit();}));
      ctrl.appendChild(mkBtn('None','cm-mini',function(){vals.forEach(function(v){working[v]=false;});
        [].forEach.call(list.querySelectorAll('input'),function(c){c.checked=false;}); commit();}));
      menu.appendChild(ctrl);
      vals.forEach(function(v){
        var row=document.createElement('label'); row.className='cm-opt'; row.dataset.v=v;
        var cb=document.createElement('input'); cb.type='checkbox'; cb.checked=working[v];
        cb.onchange=function(){working[v]=cb.checked; commit();};
        var sp=document.createElement('span'); sp.textContent=(v===''?'(blank)':v);
        row.appendChild(cb); row.appendChild(sp); list.appendChild(row);
      });
      menu.appendChild(list);
    } else {
      var inp=document.createElement('input'); inp.className='cm-search'; inp.placeholder='contains…';
      inp.value=(has(filters,ci)&&filters[ci].type==='text')?filters[ci].q:'';
      inp.oninput=function(){var t=inp.value.trim().toLowerCase(); if(t)filters[ci]={type:'text',q:t}; else delete filters[ci]; apply();};
      menu.appendChild(inp);
    }
    menu.appendChild(mkBtn('Clear column filter','cm-clear',function(){delete filters[ci]; apply(); menu.style.display='none';}));
    menu.style.display='block'; menuAt=thEl; placeMenu();
    // On a phone the value search would bring up the keyboard over the list, so focus skips it there.
    opener=thEl.querySelector('.th-funnel')||thEl;
    var touch=window.matchMedia&&matchMedia('(pointer:coarse)').matches, to=menu.querySelector(touch&&kindOf(ci)==='set'?'button':'input,button');
    if(to) to.focus({preventScroll:true});
  }
  var menuAt=null;
  function placeMenu(){ var el=menuAt&&menuAt.isConnected?menuAt:ths[+menu.dataset.ci], r=el.getBoundingClientRect(),
      maxL=window.scrollX+document.documentElement.clientWidth-menu.offsetWidth-8;
    menu.style.left=Math.max(8,Math.min(r.left+window.scrollX,maxL))+'px';
    menu.style.top=(r.bottom+window.scrollY+2)+'px'; }
  function toggleSort(ci){ doSort(ci,(sortCol===ci&&sortDir===1)?-1:1); }
  ths.forEach(function(thEl,ci){
    var lbl=thEl.querySelector('.th-lbl'), fun=thEl.querySelector('.th-funnel');
    if(lbl) lbl.addEventListener('click',function(e){e.stopPropagation(); menu.style.display='none'; toggleSort(ci);});
    if(lbl) lbl.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault(); lbl.click();}});
    if(fun) fun.addEventListener('click',function(e){e.stopPropagation();
      if(menu.style.display==='block'&&menu.dataset.ci==ci){menu.style.display='none'; return;}
      menu.dataset.ci=ci; openMenu(ci,thEl);});
  });
  // A summary card filters the Type or Agency Stance column to its value. Requests clears both.
  sumCards.forEach(function(b){ b.addEventListener('click',function(){
    if(!b.dataset.col){ delete filters[typeCol]; delete filters[stanceCol]; apply(); }
    else toggleVal(colOf[b.dataset.col],b.dataset.val); }); });
  // A row's value button filters its column to that value. The follow-up pill works like the
  // follow-up cards, and the board cell narrows the board menu.
  function cfTitle(b){ if(b.classList.contains('fu-pill')) return;   // its title explains the follow-up
    var td=b.closest('td'), ci=td.cellIndex, v=cell(cbTable.rowOf(td.parentNode),ci), on=b.getAttribute('aria-pressed')==='true';
    b.title=ci===boardCol?(on?(prevBoards?'Show the boards selected before':'Show all boards'):'Show only '+(boardName[v]||v))
      :(on?'Remove the '+ths[ci].dataset.label+' filter':'Show only '+v); }
  tbody.addEventListener('click',function(e){ var b=e.target.closest&&e.target.closest('.cf'); if(!b) return;
    var td=b.closest('td'), ci=td.cellIndex, r=cbTable.rowOf(td.parentNode), v=cell(r,ci);
    // The row stays where it was on the screen, with the focus on it.
    hold(r,function(){
      if(ci===boardCol) toggleBoard(v);
      else { if(ths[ci].dataset.label==='Follow-up') window.cbRowFilter=null; toggleVal(ci,v); } });
    if(b.isConnected) b.focus({preventScroll:true});
    cfTitle(b); });
  ['mouseover','focusin'].forEach(function(ev){ tbody.addEventListener(ev,function(e){
    var b=e.target.closest&&e.target.closest('.cf'); if(b) cfTitle(b); }); });
  q.addEventListener('input',function(){rawTerm=q.value.trim(); term=norm(rawTerm); apply();});
  var commSel=document.getElementById('commSel');
  if(commSel) commSel.addEventListener('change',function(){commFilter=commSel.value; apply();});
  var ySel=document.getElementById('yearSel');
  if(ySel){
    // An arrow key or a typed letter changes a closed menu at once, so from the keyboard the
    // choice waits for Enter. (home/build_map.py does the same for its board menu.)
    var go=function(){var u=has(window.yearUrl,ySel.value)?window.yearUrl[ySel.value]:null; if(u) location.href=u+location.search;}, typed=-1e9;
    var hint=document.createElement('span'); hint.className='sort-l'; hint.setAttribute('role','status'); ySel.parentNode.insertBefore(hint,ySel.nextSibling);
    ySel.addEventListener('keydown',function(e){ if(e.key==='Enter'&&hint.textContent){e.preventDefault(); go();}
      typed=/^(Enter| |Tab|Escape)$/.test(e.key)?-1e9:performance.now(); });
    ySel.addEventListener('change',function(){ if(performance.now()-typed<150) hint.textContent=ySel.value===FY?'':'Press Enter to open'; else go(); });
    // Coming Back from another year's page restores this page, including a stale menu value.
    window.addEventListener('pageshow',function(){ySel.value=FY; hint.textContent='';});
  }
  var msort=document.getElementById('msort');
  if(msort) msort.addEventListener('change',function(){if(!msort.value)return; var pr=msort.value.split('.'); doSort(+pr[0], pr[1]==='desc'?-1:1);});
  function boardLabel(){
    if(absentReq.length && boardPick.size===0) return absentReq.length===1?(has(boardName,absentReq[0])?boardName[absentReq[0]]:absentReq[0]):absentReq.length+' boards';
    if(boardPick.size===0||boardPick.size===bTotal) return 'All boards';
    if(boardPick.size===1) return boardName[Array.from(boardPick)[0]]||'1 board';
    return boardPick.size+' boards';
  }
  function updBoard(){
    var bb=document.getElementById('boardBtn'); if(bb) bb.innerHTML=esc(boardLabel())+' ▾';
    var only=(boardPick.size===1)?Array.from(boardPick)[0]:((boardPick.size===0&&absentReq.length===1)?absentReq[0]:null);
    var lk=document.getElementById('stmtLink');
    if(lk){ var one=(boardPick.size===1)?Array.from(boardPick)[0]:null;
      lk.href=(one&&has(boardPdf,one))?boardPdf[one]:repoUrl;
      lk.textContent='FY'+FY+(one?' Statement PDF':' Statement PDFs'); }
    // The planner opens on the one board selected, or on its own home page.
    var pl=document.getElementById('planLink'); if(pl) pl.href='/plan/'+(only?'?board='+encodeURIComponent(only):'');
    // The summary opens on the same board, and on this page's year when it is not the latest.
    var sl=document.getElementById('sumLink'), yu=window.yearUrl||{}, sq=[];
    if(only) sq.push('board='+encodeURIComponent(only));
    if(window.pageYear&&yu[window.pageYear]!=='/dashboard/') sq.push('year='+window.pageYear);
    if(sl) sl.href='/summary/'+(sq.length?'?'+sq.join('&'):'');
    // The stories page opens on the same board and year.
    var stl=document.getElementById('storiesLink'), tq=[];
    if(only) tq.push('area='+encodeURIComponent(only));
    if(window.pageYear&&yu[window.pageYear]!=='/dashboard/') tq.push('year='+window.pageYear);
    if(stl) stl.href='/stories/'+(tq.length?'?'+tq.join('&'):'');
    var h1b=document.getElementById('h1board');
    if(h1b) h1b.textContent=only?(has(boardFull,only)?boardFull[only]:'Community Board'):((boardPick.size===0||boardPick.size===bTotal)?'NYC Community Boards':(boardPick.size+' Community Boards'));
    apply();
  }
  boxes.forEach(function(c){
    c.addEventListener('change',function(){ absentReq=[]; otherOut=[]; prevBoards=null; if(c.checked)boardPick.add(c.value); else boardPick.delete(c.value); updBoard(); });
  });
  [].forEach.call(document.querySelectorAll('#boardPanel .cm-mini'),function(b){
    b.addEventListener('click',function(){ var on=b.dataset.act==='all'; absentReq=[]; otherOut=[]; prevBoards=null;
      boxes.forEach(function(c){c.checked=on; if(on)boardPick.add(c.value); else boardPick.delete(c.value);});
      updBoard(); });
  });
  var bSearch=document.getElementById('boardSearch');
  if(bSearch) bSearch.addEventListener('input',function(){ var t=bSearch.value.toLowerCase();
    [].forEach.call(document.querySelectorAll('#boardList .cm-opt'),function(o){o.style.display=(o.dataset.name||'').toLowerCase().indexOf(t)>-1?'':'none';}); });
  var bBtn=document.getElementById('boardBtn');
  if(bBtn) bBtn.addEventListener('click',function(e){e.stopPropagation(); var pp=document.getElementById('boardPanel'); pp.style.display=pp.style.display==='none'?'block':'none';});
  var bPanel=document.getElementById('boardPanel'); if(bPanel) bPanel.addEventListener('click',function(e){e.stopPropagation();});
  if(bPanel&&bBtn) [bPanel,bBtn].forEach(function(x){ x.addEventListener('keydown',function(e){ if(e.key==='Escape'&&bPanel.style.display!=='none'){ bPanel.style.display='none'; bBtn.focus(); } }); });
  function csvCell(s){s=(s==null?'':String(s)).replace(/\s+/g,' ').trim();
    if(/^[=+\-@]/.test(s)) s="'"+s;                      // keep spreadsheets from reading text as a formula
    return /[",]/.test(s)?('"'+s.replace(/"/g,'""')+'"'):s;}
  function downloadCSV(){
    var ex=window.cbCsvExtras;
    // OMB's two answers take a column each, so a spreadsheet can compare them.
    var cols=[].concat.apply([],LABELS.map(function(l,i){return i===OMB?['OMB Executive Response','OMB Adopted Response']:l;})).concat(['Committees']).concat(ex?ex.cols:[]);
    var lines=[cols.map(csvCell).join(',')];
    order.filter(rowOk).forEach(function(r){                    // current sort order
      var c=[]; for(var i=0;i<ths.length;i++){
        if(i===OMB) c.push(csvCell(r.d.os?r.d.oe:r.omb),csvCell(r.d.os?r.omb:'')); else c.push(csvCell(cell(r,i))); }
      c.push(csvCell((r.d.committees||'').split('|').join('; ')));
      if(ex) ex.values(r).forEach(function(v){ c.push(csvCell(v)); });
      lines.push(c.join(',')); });
    var blob=new Blob(['﻿'+lines.join('\r\n')],{type:'text/csv;charset=utf-8;'});
    var url=URL.createObjectURL(blob), a=document.createElement('a');
    var who=(boardPick.size===1)?Array.from(boardPick)[0]:'NYC_community_boards';
    a.href=url; a.download=who+'_FY'+FY+'_'+(commFilter?commFilter.replace(/[^a-z0-9]+/gi,'_'):'requests')+'.csv';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function(){URL.revokeObjectURL(url);},1500);
  }
  var dlBtn=document.getElementById('dlBtn'); if(dlBtn) dlBtn.addEventListener('click',downloadCSV);
  function setStick(){var c=document.querySelector('.controls'); if(c) document.documentElement.style.setProperty('--ch', c.offsetHeight+'px');}
  window.addEventListener('resize', setStick);
  if(window.ResizeObserver){var ctl=document.querySelector('.controls'); if(ctl) new ResizeObserver(setStick).observe(ctl);}
  var urlReady=false;
  function colKey(i){return 'c_'+(ths[i].dataset.label||'').toLowerCase().replace(/[^a-z0-9]+/g,'');}
  // What the link asks for that this year's page doesn't have (a column, or a board left out of
  // "all but"), kept so that a switch to another year still finds it.
  var otherCols=[], otherOut=[];
  function writeURL(){
    if(!urlReady) return;
    var p=new URLSearchParams(), out=boxes.filter(function(c){return !boardPick.has(c.value);}).map(function(c){return c.value;}).concat(otherOut);
    if(absentReq.length) p.set('board',Array.from(boardPick).concat(absentReq).join(','));
    else if(boardPick.size===0||(boardPick.size===bTotal&&!otherOut.length)) p.set('board','all');   // every board, said explicitly in the link
    else if(boardPick.size>bTotal/2){          // "all but a few" survives a switch to a year with other boards
      p.set('board','all'); p.set('xboard',out.join(','));
    } else p.set('board',Array.from(boardPick).join(','));
    if(rawTerm) p.set('q',rawTerm);
    if(reqId) p.set('id',reqId);
    if(reqFor) p.set('for',reqFor);
    if(commFilter) p.set('committee',commFilter);
    ths.forEach(function(t,i){if(!has(filters,i)) return; var f=filters[i], k=colKey(i);
      if(f.type==='set'){var v=Object.keys(f.allowed); if(!v.length) p.append(k,'__none__'); v.forEach(function(x){p.append(k,x);});}
      else if(f.type==='text'){p.set(k,f.q);}});
    if(sortCol>=0) p.set('sort',colKey(sortCol).slice(2)+(sortDir===1?'.asc':'.desc'));
    otherCols.forEach(function(x){ p.append(x[0],x[1]); });
    if(window.cbUrlExtras) window.cbUrlExtras(p);
    var qs=p.toString();
    try{history.replaceState(null,'',(qs?('?'+qs):location.pathname)+location.hash);}catch(e){}
  }
  function readURL(){
    var p=new URLSearchParams(location.search);
    // compat: map v2-card-explorer params onto the column filters
    if(p.has('agency')&&!p.has('c_agency')) p.set('c_agency',p.get('agency'));
    if(p.has('type')&&!p.has('c_type')) p.set('c_type',p.get('type'));
    if(p.has('stance')&&!p.has('c_agencystance'))
      p.set('c_agencystance',p.get('stance')==='Neutral'?'Neutral/Unclear':p.get('stance'));
    if(p.has('sort')&&p.get('sort').indexOf('stance.')===0) p.set('sort','agency'+p.get('sort'));
    // Before the Adopted Budget's answers were added, the column was OMB Executive Response.
    if(p.has('c_ombexecutiveresponse')&&!p.has('c_ombresponse')) p.set('c_ombresponse',p.get('c_ombexecutiveresponse'));
    if(p.has('sort')&&p.get('sort').indexOf('ombexecutiveresponse')===0) p.set('sort',p.get('sort').replace('executive',''));
    if(p.has('board')){
      var bv=p.get('board').toUpperCase(), req=bv.split(',').map(function(s){return s.trim();}).filter(Boolean);
      boardPick=new Set(); absentReq=[];
      if(bv==='ALL'){
        var ex={}; (p.get('xboard')||'').toUpperCase().split(',').forEach(function(s){if(s)ex[s.trim()]=1;});
        boxes.forEach(function(c){if(!has(ex,c.value)) boardPick.add(c.value);});
        otherOut=Object.keys(ex).filter(function(b){return has(boardName,b)&&!has(present,b);});
      } else req.forEach(function(b){ if(has(present,b)) boardPick.add(b); else if(has(boardName,b)) absentReq.push(b); });
      boxes.forEach(function(c){c.checked=boardPick.has(c.value);});
    }
    if(p.has('q')){ rawTerm=p.get('q').trim(); term=norm(rawTerm); q.value=rawTerm; }
    if(p.has('id')) setReq(p.get('id'),p.get('for'));
    if(p.has('committee')&&commSel){ var want=p.get('committee').toLowerCase();
      [].forEach.call(commSel.options,function(o){ if(o.value&&o.value.toLowerCase()===want){commFilter=o.value; commSel.value=o.value;} }); }
    var slug2ci={}; ths.forEach(function(t,i){slug2ci[colKey(i)]=i;});
    p.forEach(function(v,k){ if(k==='c_yearsrequested'&&!has(slug2ci,k)) otherCols.push([k,v]); });
    Object.keys(slug2ci).forEach(function(k){ if(!p.has(k)) return;
      var ci=slug2ci[k], vals=p.getAll(k);
      // Agency was a "contains" filter, so an older link's text ("parks") that names no
      // agency on this page stands for every agency that contains it. Empty text was no filter.
      if(ths[ci].dataset.label==='Agency'&&vals.length===1&&kindOf(ci)==='set'){ if(!vals[0]) return;
        var ds=distinct(ci);
        if(ds.indexOf(vals[0])<0){ var lq=vals[0].toLowerCase(), m=ds.filter(function(d){return d.toLowerCase().indexOf(lq)>-1;});
          if(m.length) vals=m; } }
      if(kindOf(ci)==='set'){var al={}; vals.forEach(function(v){if(v!=='__none__') al[v]=1;}); filters[ci]={type:'set',allowed:al};}
      else if(vals[0]) {filters[ci]={type:'text',q:vals[0].toLowerCase()};}
    });
    if(p.has('sort')){var sp=p.get('sort'), dot=sp.lastIndexOf('.'),
      sl=(dot>0?sp.slice(0,dot):sp), dir=(dot>0&&sp.slice(dot+1)==='desc')?-1:1,
      sci=slug2ci['c_'+sl]; if(sci!=null) doSort(sci,dir);}
  }
  boxes.forEach(function(c){ if(c.checked) boardPick.add(c.value); });
  readURL(); urlReady=true;
  updBoard();
})();
