(function(){
  var dlg=document.getElementById('fuModal'), T=window.cbTable; if(!dlg||!T) return;
  var C=window.contacts||{}; ['council','boardCouncil','bp','agency'].forEach(function(k){ if(!C[k]) C[k]={}; });
  var FY=window.pageYear, boardFull=window.boardFull||{}, boardName=window.boardName||{};
  var BORO={M:'Manhattan',BX:'Bronx',BK:'Brooklyn',Q:'Queens',SI:'Staten Island'};
  var ACTIONS=['Contact agency','Contact elected officials','Contact agency and elected officials','Track with agency',
               'Use 311 or another channel','No follow-up needed'];
  var SLUG={'Contact agency':'a','Contact elected officials':'e','Contact agency and elected officials':'ae',
            'Track with agency':'t','Use 311 or another channel':'c','No follow-up needed':'n'};
  var MONTH=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  var fuName=document.getElementById('fuName'), fuRole=document.getElementById('fuRole');
  var cur=null, list=[], mode='each', lastFocus=null, digest=null, edits={};
  // Whether letters asking elected officials for money also ask for their discretionary funds.
  // It starts unchecked and holds while the page is open.
  var askDisc=false;
  // Local data a user has left out of the letters, by request key and fact number.
  var factOff={};

  // ---- saved in this browser ----
  function load(k,d){ try{ var v=JSON.parse(localStorage.getItem(k)||'null'); return v==null?d:v; }catch(e){ return d; } }
  function save(k,v){ try{ localStorage.setItem(k,JSON.stringify(v)); }catch(e){} }
  var sender=load('cbFollowupSender',{}), sent=load('cbFollowupSent',{}), mine=load('cbFollowupContacts',{});
  fuName.value=sender.name||''; fuRole.value=sender.role||'';
  // A request's key for its sent mark and the local data left out of its letter. A board can
  // send the same text twice in a year, and those requests share an id, so theirs adds the
  // tracking code. Marks saved under the shared id before that marked every copy, and still do.
  var idCount={}; T.rows.forEach(function(r){ var i=r.d.id||''; idCount[i]=(idCount[i]||0)+1; });
  function rowKey(r){ var i=r.d.id||''; return FY+'|'+(i&&idCount[i]===1?i:i+'|'+(r.d.tc||r.n)); }
  (function(){ var moved={}; T.rows.forEach(function(r){ var old=FY+'|'+r.d.id;
      if(r.d.id&&idCount[r.d.id]>1&&sent[old]){ sent[rowKey(r)]=sent[old]; moved[old]=1; } });
    var ks=Object.keys(moved); if(ks.length){ ks.forEach(function(k){ delete sent[k]; }); save('cbFollowupSent',sent); } })();

  // ---- text ----
  function val(r,label){ return T.value(r,label).replace(/\s+/g,' ').trim(); }
  function clip(s,max){ s=(s||'').replace(/\s+/g,' ').trim(); if(s.length<=max) return s;
    var c=s.slice(0,max), d=c.lastIndexOf('. '); return d>max*0.5?c.slice(0,d+1):c.replace(/\s+\S*$/,'')+'…'; }
  // A response's sentences, without breaking at "U.S." or "St." or inside a URL.
  var ABBR=/^(?:\(?[A-Z]\.|(?:[A-Za-z]\.){2,}|(?:St|Ave|Dept|No|Nos|Mr|Ms|Mrs|Dr|Inc|Co|Corp|Jr|Sr|vs|approx|Blvd|Rd|Pl|Pkwy|Bldg|Fl|Rm|Ste|Div|bet|btw|btwn|Sq|Gov|incl)\.)$/;
  function sentences(s){ s=(s||'').replace(/\s+/g,' ').trim(); var out=[], start=0, re=/[.!?]+(?=\s|$)/g, m;
    while((m=re.exec(s))){ var end=m.index+m[0].length, w=(/\S+$/.exec(s.slice(start,end))||[''])[0];
      if(end<s.length&&ABBR.test(w)) continue; out.push(s.slice(start,end).trim()); start=end; }
    if(s.slice(start).trim()) out.push(s.slice(start).trim()); return out; }
  function lead(s,n,max){ return clip(sentences(s).slice(0,n).join(' '),max); }
  // A quoted text ends a sentence in the letter, so it needs end punctuation.
  function stop(s){ s=(s||'').replace(/[\s,;:]+$/,''); return !s||/[.!?…]$/.test(s)?s:s+'.'; }
  // The response as a letter quotes it. When the follow-up turns on a contact, a process or
  // another agency that the response names after its first two sentences, the quote adds
  // that sentence.
  var KEY=/\b(contact|reach out|call|e-?mail|apply|application|programs?|submit|forms?|311|portal|www\.|https?:|refer|jurisdiction|responsib|handled by|purview)/i;
  function quote(s,r,max){ var p=sentences(s), q=clip(p.slice(0,2).join(' '),max), k=-1;
    if(/^(channel|redirect|discuss|clarify)$/.test(r.purpose)&&!KEY.test(q))
      for(var j=2;j<p.length;j++) if(KEY.test(p[j])){ k=j; break; }
    return k<0?q:q+(k===2?' ':' … ')+clip(p[k],280); }
  function andList(a){ return a.length<2?a.join(''):a.slice(0,-1).join(', ')+' and '+a[a.length-1]; }
  function esc(s){ return String(s==null?'':s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];}); }
  function reach(o){ return !!(o&&(o.email||o.form)); }
  function boroOf(b){ var m=/^(BX|BK|SI|M|Q)CB\d+$/.exec(b||''); return m?BORO[m[1]]:''; }
  // The Register's short agency names, written out for a letter's prose.
  var AGENCY_FULL={'Housing Preservation & Development':'Department of Housing Preservation and Development',
    'Dept. of Health & Mental Hygiene':'Department of Health and Mental Hygiene',
    'Youth & Community Development':'Department of Youth and Community Development',
    'Small Business Services':'Department of Small Business Services',
    'Office of Management & Budget':'Office of Management and Budget',
    'Dept. of Consumer & Worker Protection':'Department of Consumer and Worker Protection',
    'Office of Technology & Innovation (DoITT)':'Office of Technology and Innovation',
    'Citywide Event Coordination & Management':'Office of Citywide Event Coordination and Management',
    "Mayor's Office of Media & Entertainment":"Mayor's Office of Media and Entertainment",
    'MTA / NYC Transit':'MTA New York City Transit', 'Economic Development Corporation':'NYC Economic Development Corporation',
    'Special Enforcement':"Mayor's Office of Special Enforcement",
    'District Attorney Kings Co.':"Kings County District Attorney's Office",
    'District Attorney New York':"New York County District Attorney's Office"};
  function curly(t){ return (t||'').replace(/(\w)'(?=\w|\s)/g,'$1’'); }
  function agencyPhrase(a){ if(a==='Other'||!a) return 'a city agency'; a=curly(AGENCY_FULL[a]||a);
    return /^(the |MTA |NYC Health \+ Hospitals|Con ?Edison|Consolidated Edison|Amtrak|National Grid|Verizon|Spectrum|PSEG|Optimum|Metro-North|LIRR|FDNY Foundation)/i.test(a)?a:'the '+a; }
  function Cap(s){ return s.charAt(0).toUpperCase()+s.slice(1); }
  // The honorific for a salutation ("Commissioner Diya Vij"), from a formal title such as
  // "Commissioner of the NYC Department of Cultural Affairs". Other titles use the name alone.
  function honor(t){ t=t||''; var m=/^(Deputy|Assistant) Commissioner/i.exec(t);
    if(m) return m[0]; if(/Commissioner/i.test(t)) return 'Commissioner';
    if(/^Chancellor/i.test(t)) return 'Chancellor'; if(/^Chair/i.test(t)) return 'Chair';
    if(/^President/i.test(t)) return 'President'; return ''; }
  function isBP(o){ return o.role==='head'||/^Borough President$/i.test(o.office||''); }
  // A greeting uses the honorific and last name ("Commissioner Whitaker", "Council Member
  // De La Rosa"). A field that names several people keeps the full names.
  var SUFFIX=/^(jr|sr|ii|iii|iv|esq|phd|md|ra|aia|pe)\.?$/i, PARTICLE={de:1,del:1,della:1,la:1,le:1,van:1,von:1,der:1,den:1,di:1,da:1,du:1,st:1};
  // Credentials follow a comma ("Alister F. Martin, MD, MPP").
  function lastName(n){ n=(n||'').trim();
    if(/\s(and|&)\s/i.test(n)) return n.split(/\s+(?:and|&)\s+/i).map(function(p){ return p.split(',')[0].trim(); }).join(' and ');
    var t=n.split(',')[0].split(/\s+/).filter(Boolean); while(t.length>1&&SUFFIX.test(t[t.length-1])) t.pop();
    if(t.length<2) return t.join(' '); var i=t.length-1; while(i>1&&PARTICLE[t[i-1].toLowerCase().replace(/\.$/,'')]) i--;
    return t.slice(i).join(' '); }
  function cmName(m){ var nm=lastName(m.name||(m.salutation||'').replace(/^(Council Member|Speaker)\s+/i,''));
    return (/^Speaker\b/i.test(m.salutation||'')?'Speaker ':'Council Member ')+nm; }
  function bpName(o){ return isBP(o)?'Borough President'+(o.person?' '+lastName(o.person):''):(o.person||'colleagues at the Borough President’s office'); }
  function today(){ var d=new Date(); return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2); }
  function niceDate(s){ var p=(s||'').split('-'); return p.length===3?MONTH[+p[1]-1]+' '+(+p[2])+', '+p[0]:s; }

  // ---- one request ----
  function request(w){
    var d=w.d;
    return {row:w, key:rowKey(w), board:d.board||'', full:boardFull[d.board]||d.board||'the community board',
      boro:boroOf(d.board), pri:val(w,'Priority'), type:val(w,'Type'), agency:val(w,'Agency'),
      title:val(w,'Title'), expl:val(w,'Explanation'), ar:val(w,'Agency Response'), omb:(d.os==='e'?d.oe||'':w.omb).trim(),
      // The budget OMB's answer came with. Letters cite the latest answer that says something.
      budget:d.os==='a'||d.os==='b'?'Adopted Budget':'Executive Budget',
      action:val(w,'Follow-up'), why:d.why||'', purpose:d.fp||'', named:d.fc||'',
      url:d.fu||'', tc:d.tc||'', dest:d.fa||'',
      cds:(d.cd||'').split('|').filter(Boolean).map(Number), where:d.cw||'',
      hist:(d.hy||'').split('|').filter(function(y){ return y&&+y<=+FY; }), prior:d.pr||'',
      // plain-language descriptions (label_letters/): what the board asked for, and what the agency and OMB said
      rd:noBooks(d.rd), ad:d.ad||'', od:d.od||'', loc:d.loc||'',
      // local data from the City's open data (letter_facts.py), each {k, t, s, u}
      facts:factsOf(w)};
  }
  // A fact marked "d": 0 starts unchecked, once per request, so a board member can still check it.
  var factInit={};
  function factsOf(w){ var f=w.facts||[];
    var key=rowKey(w); f.forEach(function(x,i){ var k=key+'|'+i; if(x.d===0&&!factInit[k]) factOff[k]=1; factInit[k]=1; }); return f; }
  function factsOn(r){ return (r.facts||[]).filter(function(f,i){ return !factOff[r.key+'|'+i]; }).map(function(f){ return f.t; }); }
  function says311(r){ return /\b311\b/.test(r.ar+' '+r.omb+' '+r.why+' '+r.named); }
  // "Use 311 or another channel" needs no letter when the response gives a link or 311;
  // a named process ("Submit a space request") is a question for the agency.
  function linkOnly(r){ return r.action==='Use 311 or another channel'&&(!!r.url||says311(r)); }
  // "every year since FY2024" when the years run without a gap to this one, and "also in
  // FY2026" when that is only last year.
  function histSentence(r){ var h=r.hist; if(h.length<2) return '';
    if(h.length===2) return 'We also made this request in FY'+h[0]+'.';
    // The City published nothing for a few boards in some years (Brooklyn CB6 in FY2020 and
    // FY2025), so those letters count only the years they can.
    var none=(window.noRequests||{})[r.board]||[], blank=none.some(function(y){ return +y>+h[0]&&+y<=+FY; });
    var every=+h[h.length-1]===+FY&&h.every(function(y,i){ return !i||+y===+h[i-1]+1; });
    // The data starts in FY2020, and many boards had asked for years before that.
    var since=+h[0]===2020||none.indexOf(String(h[0]-1))>-1?'at least FY'+h[0]:'FY'+h[0];
    return every?'We’ve made this request every year since '+since+'.':'We’ve made this request in '+(blank?'at least '+h.length:h.length+' of the '+(+FY-h[0]+1))+' budget years since FY'+h[0]+'.'; }

  function recipients(r){
    var out=[], a=r.action;
    var wantA=/^(Contact agency|Track with agency)/.test(a)||(a==='Use 311 or another channel'&&!linkOnly(r));
    var wantE=/elected officials$/.test(a);
    // An office for the other type of request (Cultural Affairs has a capital and an expense contact) stays on the list, unselected.
    var rank=function(o){ if(o.mine) return -1; if(!reach(o)) return 9; if(o.type&&o.type!==r.type) return 8; if(o.boards&&o.boards.indexOf(r.board)>-1) return 0;
      return {borough:1, liaison:2, head:3}[o.role]||8; };
    function offices(ag){
      var own=(mine[ag]||[]).map(function(m,i){ return {office:'your contact', person:m.name, email:m.email, form:'', phone:'', mine:true, idx:i}; });
      var offs=own.concat((C.agency[ag]||[]).filter(function(o){ return (!o.borough||o.borough===r.boro)&&(reach(o)||o.phone)&&
        (!o.boards||!o.boards.length||o.boards.indexOf(r.board)>-1||o.role==='facility'); }));
      offs.sort(function(x,y){ return rank(x)-rank(y); }); return offs; }
    // A response that sends the board to another agency makes that agency the recipient;
    // the agency that responded stays on the list, unselected.
    [r.dest, r.agency].forEach(function(ag,k){ if(!ag||ag==='Other'||(k===1&&ag===r.dest)) return;
      // A press office is the recipient only when it is the body's one published channel.
      // With no email or form on file, the letter still goes to the community liaison (or
      // the first office) so the board can copy it and send it another way.
      var offs=offices(ag), main=(k===0)||!r.dest, pick=offs.filter(function(o){ return rank(o)<4; })[0]||
        offs.filter(function(o){ return reach(o)&&o.role==='press'; })[0]||
        (offs.some(reach)?null:offs.filter(function(o){ return o.role==='liaison'; })[0]||offs[0]);
      offs.forEach(function(o){ var nm=o.mine?(o.person||o.email)+', '+ag:ag+', '+o.office+(o.person?(/\)$/.test(o.office)?', '+o.person:' ('+o.person+')'):'');
        out.push({kind:'agency', ag:ag, orig:!!r.dest&&ag!==r.dest, o:o, id:'ag|'+nm+'|'+(o.email||o.form||''), name:nm,
          label:nm+(o.mine?' (your contact)':''), on:wantA&&main&&o===pick}); });
      if(!offs.length&&main) out.push({kind:'agency', ag:ag, orig:false, o:{office:'', person:'', email:'', form:'', phone:''},
        id:'ag|'+ag, name:ag, label:ag+' (no contact on file)', on:wantA}); });
    // Two offices under one name (DCAS's budget response contacts) are told apart by address.
    out.forEach(function(x){ if(x.o.email&&out.some(function(y){ return y!==x&&y.name===x.name; })) x.dup=1; });
    out.forEach(function(x){ if(x.dup){ x.name+=', '+x.o.email; x.label=x.name; } });
    // Council Members: the member for the request's site when the site is known,
    // otherwise those whose districts cover at least 10% of the board's land.
    var ov=(C.boardCouncil[r.board]||[]).slice(), seen={};
    r.cds.forEach(function(d){ if(!ov.some(function(p){ return p[0]===d; })) ov.push([d,0]); });
    ov.forEach(function(p){ var m=C.council[String(p[0])]; if(!m||seen[p[0]]) return; seen[p[0]]=1;
      var here=r.cds.indexOf(p[0])>-1;
      out.push({kind:'council', o:m, id:'cm|'+p[0], name:m.salutation+', District '+p[0], label:m.salutation+', District '+p[0]+(here?' (the request’s site)':
        (p[1]?' (covers '+Math.round(p[1]*100)+'% of the board’s area)':'')), on:wantE&&(r.cds.length?here:p[1]>=0.1)}); });
    // Borough President: the budget office for money, otherwise the Borough President.
    // The budget office for money; its capital office only for a capital request.
    var bps=C.bp[r.boro]||[], budget=bps.filter(function(b){ return !isBP(b)&&(r.type==='Capital'?/budget|capital/i:/budget/i).test(b.office||'')&&reach(b); })[0];
    var bpLead=(r.purpose==='funding'&&budget)||bps.filter(isBP)[0]||bps[0];
    bps.forEach(function(b){ out.push({kind:'bp', o:b, id:'bp|'+r.boro+'|'+b.office,
      name:isBP(b)?'Borough President'+(b.person?' '+b.person:''):r.boro+' Borough President’s office, '+b.office+(b.person?' ('+b.person+')':''), label:isBP(b)?'Borough President'+(b.person?' '+b.person:''):
      r.boro+' Borough President’s office, '+b.office+(b.person?' ('+b.person+')':''), on:wantE&&b===bpLead}); });
    return out;
  }
  function salute(x){
    if(x.kind==='council') return curly(cmName(x.o));
    if(x.kind==='bp') return curly(bpName(x.o));
    if(x.o.person){ var t=x.o.mine?'':honor(x.o.title||x.o.office); return curly(t?t+' '+lastName(x.o.person):x.o.person); }
    return 'colleagues at '+agencyPhrase(x.ag);
  }
  // "The process you described" only when a response describes one.
  var PROCESS=/\b(apply|application|program|submit|form|portal|process|permit|grant|online|website|request through|request via)/i;
  var OTHERS=/non-?profit|not-for-profit|organizations?\b|\bresidents\b|applicants|businesses|business owners|\bowners\b|entrepreneurs|individuals|those who|people who|tenants|providers|sponsoring partners|interested|eligible|community-based|\bCBOs?\b|\bloans?\b|\bgrants?\b|incentives?/i;
  function shareWith(r){ return /business|entrepreneur|merchant|M\/?WBE/i.test(r.ar+' '+r.omb)?'businesses':'residents and organizations'; }
  // The agency has said how to report single problems (311, a web form). A board's request is for
  // more than one report, so the letter asks the agency to take up the request itself.
  var FORM=/contact-form|\b311\b|portal|\bform\b|apply|submit/i;
  function channelText(r,own){ var ag=own?'your agency':'the agency', still=YES.test(r.ar)?'. Is there anything else '+(own?'you need':'it needs')+' from us to move this request forward, and whom should we contact about it?'
      :', but we’d still like '+ag+' to take up the request itself. Could you tell us whether it will, and whom we should contact about it?';
    return r.url&&OTHERS.test(r.ar+' '+r.omb)
      ?'We’d like to share '+r.url+' with '+shareWith(r)+' in our district. Could someone from '+(own?'your office':'the agency')+' tell us who can use it and how?'
    :says311(r)?'We can report specific problems through 311'+still
    :r.url?(FORM.test(r.url)||/web ?form|online form/i.test(r.ar)?'We can report specific locations through '+r.url+still
      :'We’ve seen '+r.url+still)
    // A request for proposals is for provider organizations, which the board can tell about it.
    :/\bRFPs?\b|request for proposals/i.test(r.ar+' '+r.omb)?'Could you tell us when the next request for proposals for this work will open, so we can share it with organizations in our district?'
    // A program for others (grants for nonprofits, services for residents or businesses) is
    // one the board can share; a process for the board is one it can use.
    :PROCESS.test(r.ar+' '+r.omb)?(OTHERS.test(r.ar+' '+r.omb)
      ?'Could you send us details on the resources '+(own?'you':'the agency')+' described, including who can use them and how to apply, so we can share them with '+shareWith(r)+' in our district?'
      :'Could you tell us how to submit this request through the process '+(own?'you':'the agency')+' described, or send us the form?')
    :'Could you tell us how we should submit this request, or send us any form it needs?'; }
  // The ask to an agency. The letter has just described the response, so the ask does not
  // restate it. own: the letter goes to the agency alone. short: one sentence for a list.
  // Whether a recipient is the office a response named: every telling word of the name
  // ("Manhattan Borough Commissioner's Office") is in the recipient's office.
  var NAME_STOP=/^(the|and|office|offices|its|your|our|for|with|nyc|staff|specific|submit|locations|location|review|after|request|requests|contact|please|local|dot|dcp|nypd|dsny|dep|acs|hra|dss|dhs|nycdot|dpr|doe)$/;
  function nameWords(s){ return (s||'').toLowerCase().replace(/[^a-z ]/g,' ').split(/\s+/).filter(function(w){ return w.length>2&&!NAME_STOP.test(w); }); }
  // The office a response named is the one a letter goes to when its name or its email is in it.
  function namesOffice(named,x){ var e=x.o&&x.o.email; if(e&&(named||'').toLowerCase().indexOf(e.toLowerCase())>-1) return true;
    var nw=nameWords(named), rw=nameWords((x.o&&x.o.office||'')+' '+(x.name||''));
    return nw.length>0&&nw.every(function(w){ return rw.indexOf(w)>-1; }); }
  // A response that asks the board where the work is needed.
  var LOCATIONS=/(?:provide|submit|send|specif|need|requir|clarif|which|what|identify|more|further)[^.]{0,60}\b(?:locations?|address(?:es)?|intersections?)\b/i;
  // A response that says the request is for someone else, though it names no one.
  var NOTOURS=/\bnot (?:a request for|for|meant for|under|within|(?:the |a )?(?:appropriate|responsible|right|relevant|applicable))\b[^.]{0,40}\b(?:agency|jurisdiction|purview|DCAS|DOT|DPR|Parks|NYPD|DSNY|DEP|SBS|EDC|HPD|DOB|DCP|DFTA|OTI)\b|(?:outside|beyond)[^.]{0,30}(?:jurisdiction|purview|scope)|does not (?:own|manage|maintain|operate)\b|not (?:a )?part of (?:our|the)\b[^.]*\b(?:system|network|portfolio)\b/i;
  // A response that says yes.
  var YES=/^\W*(?:the )?agency supports and can accommodate/i, NO=/^\W*(?:the )?agency (?:supports but cannot|does not support)/i;
  // A response that calls the request completed.
  var DONE=/already been completed|has been completed|is (?:now )?complete\b/i;
  // A response that names the State, the federal government or their laws as what must act.
  var LEVEL=/State Legislature|New York State|\bNYS\b|\bthe State\b|Albany|[Ff]ederal|Congress|Governor|[Ss]tate law/;
  // A response that says elected officials' allocations pay for this kind of work.
  var ELECTED_FUND=/funded (?:via|by|through) (?:allocations from )?elected officials/i;
  // A request that needs money gets a plain ask to fund it. A board doesn't ask an agency what
  // a request would cost: it urges the agency to make the request a priority for funding, and
  // asks its elected officials to fund it. OMB, the budget office, is urged to fund it, and work
  // that elected officials' allocations pay for (Argus cameras) goes to them. withElected: the
  // letter goes to the agency alone and the board is also writing to its elected officials.
  function fundingAsk(r,own,short,withElected){
    var cap=r.type==='Capital', it=short?'it':cap?'this project':'this request';
    if(own&&r.agency==='Office of Management & Budget') return 'We urge you to fund '+it+' in the next fiscal year’s budget.';
    if(ELECTED_FUND.test(r.ar+' '+r.omb)) return short?'We’re asking our elected officials to fund it.'
      :'Since elected officials’ allocations pay for this work, we’re asking ours to fund it, and we’d welcome '+(own?'your':'the agency’s')+' support.';
    return 'We urge '+(own?'your agency':agencyPhrase(r.agency))+' to make '+it+' a priority for funding.'+
      (withElected?' We’re also asking our elected officials to support it.':''); }
  function agencyAsk(r,own,orig,short,to,withElected){
    var your=own?'your':'the agency’s', yours=own?'your agency':'the agency';
    if(r.purpose==='redirect'&&!r.dest) return short?'Could you tell us which agency can take it up?':'Could you tell us which agency can take up this request, and whom we should contact there?';
    if(r.purpose==='redirect') return orig
      ?(short?'We’re bringing it to '+agencyPhrase(r.dest)+'. Could you tell us whom there we should contact?'
        :'We’re bringing this request to '+agencyPhrase(r.dest)+'. Could you tell us whom there we should contact, or whether your agency can take on any part of it?')
      :(short?'Could you tell us whether your agency can consider it?'
        :'Could you tell us whether '+(own?'your agency':agencyPhrase(r.dest))+' can take up this request, and whom we should contact about it?');
    if(short) return ({clarify:'Could you tell us what information would help?', study:'Could you tell us where your review stands?',
      discuss:'Could you tell us whom we should contact?', reconsider:'Could you tell us what would allow your agency to reconsider it?',
      funding:fundingAsk(r,own,true),
      advocacy:LEVEL.test(r.ar+' '+r.omb)?'Could you tell us how the board can help?':'Could you tell us which office would need to act?',
      status:'Could you share its current status and timeline?', channel:'Could you tell us how we should submit it?',
      no_response:'Could you tell us your agency’s position on it?'})[r.purpose]||'Could you tell us its current status?';
    switch(r.purpose){
      // A meeting works whether or not the response says what it needs.
      case 'clarify': if(LOCATIONS.test(r.ar)&&(r.where||/^\s*Location:/i.test(r.expl))) return 'Our request gives its location. Could you tell us what else '+yours+' needs to know, or suggest a time for board members to go over it with the right staff?';
        if(LOCATIONS.test(r.ar)) return 'We’d like to send '+yours+' the locations it asked about. Could you tell us whom to send them to, or suggest a time for board members to go over them with the right staff?';
        return 'We’d like to give '+yours+' the information it needs. Could you suggest a time for board members to meet with the right staff, or tell us what to send?';
      // When only OMB says the request needs study (the letter leaves OMB's note out), the ask says so.
      case 'study': return /stud(y|ies)|review|evaluat|assess|investigat|analy|explor/i.test(r.ar)
        ?'Could you tell us where '+your+' review stands and when '+(own?'you expect':'it expects')+' to finish it? We can provide any information that would help.'
        :(/stud(y|ies)|review|evaluat|assess|investigat|analy|explor/i.test(r.omb)?'OMB’s '+r.budget+' response says this request needs further study. ':'')+
          'Could you tell us whether '+yours+' is studying it and when '+(own?'you expect':'it expects')+' to finish? We can provide any information that would help.';
      // A response that names a contact needs no "whom to contact". A contact that is only a
      // phone number or an email is given, since it names no staff.
      // The contact may come from OMB's response rather than the agency's.
      case 'discuss': if(r.named&&!/[A-Za-z]{3}/.test(r.named.replace(/[\w.+-]+@[\w.-]+|https?:\/\/\S+|www\.\S+/g,'')))
          return (r.ar.indexOf(r.named)>-1?(own?'Your':'The agency’s')+' response':r.omb.indexOf(r.named)>-1?'OMB’s '+r.budget+' response':'The City’s response')+
            ' gave '+r.named+' as the contact for this request. Could you tell us whom we’ll reach there and when they’re available to discuss it?';
        // A letter that goes to the office the response named asks that office to meet.
        if(own&&r.named&&(to||[]).some(function(x){ return namesOffice(r.named,x); }))
          return 'We’d like to discuss this request with your office. Could you tell us when staff are available to meet with us?';
        return r.named?'We’d like to discuss this request with the staff '+(own?'your':'the agency’s')+' response named. Could you put us in touch and tell us when they’re available?'
        :'We’d like to discuss this request with the right staff. Could you tell us whom to contact and when they’re available?';
      case 'reconsider': if(NOTOURS.test(r.ar)) return 'This request is still a priority for our district. Could you tell us which agency can take it up, and whom we should contact there?';
        return 'This request is still a priority for our district, and we ask '+(own?'you':'the agency')+' to reconsider it for the next fiscal year’s budget. If '+(own?'you':'it')+' can’t, could you tell us '+(/no reason|without (?:giving )?a reason/.test(r.ad)?'why, and ':'')+'what would need to change?';
      case 'funding': return fundingAsk(r,own,false,withElected);
      // A response that already names the level of government that must act is not asked which one.
      case 'advocacy': return LEVEL.test(r.ar+' '+r.omb)?'Could you tell us what the board can do to help move this request forward?'
        :'Could you tell us which office or level of government would need to act on this request, and what the board can do to help?';
      // Not every request is a project with work to finish (a policy, a program that runs on).
      case 'status': return 'Could you tell us where this request stands, what the next steps and timeline are, and whom we should contact for updates?';
      case 'channel': return channelText(r,own);
      case 'no_response': return 'We haven’t seen a response to this request. Could you tell us '+your+(own?' agency’s':'')+' position on it?';
      // A capital project the response calls completed has said where it stands. A program
      // called completed is usually one that runs on, so it keeps the ask about further steps.
      default: if(DONE.test(r.ar+' '+r.omb)) return r.type==='Capital'
          ?'Could you tell us what work was completed, and whether any part of our request remains to be done?'
          :'Could you tell us what has been done in our district, and what '+(own?'you plan':'it plans')+' for the coming year?';
        return 'Could you tell us where this request stands and '+(r.type==='Capital'?'whether any work remains?':'whether you plan any further steps on it?');
    }
  }
  // Who a letter to elected officials asks: "you", or the Borough President when the
  // letter goes to the Borough President's staff.
  function youFor(els){ return els.length===1&&els[0].kind==='bp'&&!isBP(els[0].o)?'the Borough President':'you'; }
  // Whether a letter to elected officials asks them to fund the request: the obstacle is
  // money, or the follow-up is to bring the request to them, unless it needs a change in law
  // or policy instead.
  function fundAsk(r){ return r.purpose!=='advocacy'&&(r.purpose==='funding'||/elected officials$/.test(r.action)); }
  // Elected officials can advocate for a request in the next fiscal year's budget. A board
  // asks for their discretionary funds (Reso A for capital) only when the person drafting
  // checks the panel's box, since that ask often doesn't fit.
  function discAsk(you,joint,it){ return askDisc?' We’d also be grateful for '+(joint?'their':you==='you'?'your':'the Borough President’s')+
    ' consideration of discretionary funds for '+it+'.':''; }
  var HELPFUL=' Please let us know if we can be helpful.';
  function electedAsk(r,els,joint){
    // Several of the Borough President's staff all read as "the Borough President", once.
    var who=andList(els.map(function(x){ return x.kind==='council'?cmName(x.o):isBP(x.o)?bpName(x.o):'the Borough President'; })
      .filter(function(v,i,a){ return a.indexOf(v)===i; })), you=youFor(els);
    var ask=function(verb){ return joint?'We ask '+who+' to '+verb+'.':'We ask that '+you+' '+verb+'.'; };
    if(r.purpose==='advocacy') return ask('help move this request forward'+(/legislat|\blaws?\b|statut|\bpolic(?:y|ies)\b|\brules?\b|regulat|amend/i.test(r.ar+' '+r.omb)?', including through any legislation or policy change it needs':''))+HELPFUL;
    if(fundAsk(r))
      return (r.type==='Capital'?ask('advocate for funding this project in the next fiscal year’s capital budget')
        :ask('advocate for funding this request in the next fiscal year’s budget'))+discAsk(you,joint,'it')+HELPFUL;
    // What helps depends on what the agency said: a date after a yes, another look after a no,
    // a meeting when it asked for one. "Getting a response" is only for a request that had none.
    var ag=agencyPhrase(r.dest||r.agency), done=DONE.test(r.ar+' '+r.omb);
    var help={no_response:['get a response from '+ag, 'getting a response from '+ag],
      status:['get a clear timeline for this request from '+ag, 'getting a clear timeline for this request from '+ag],
      reconsider:['persuade '+ag+' to reconsider this request for the next fiscal year’s budget', 'persuading '+ag+' to reconsider this request for the next fiscal year’s budget'],
      study:['get '+ag+' to study this request and share the results with us', 'getting '+ag+' to study this request and share the results with us'],
      discuss:['set up a meeting with '+ag+' about this request', 'setting up a meeting with '+ag+' about this request'],
      clarify:['set up a meeting with '+ag+' to go over this request', 'setting up a meeting with '+ag+' to go over this request'],
      redirect:['get '+ag+' to take up this request', 'getting '+ag+' to take up this request'],
      channel:['get '+ag+' to take up this request', 'getting '+ag+' to take up this request']}[r.purpose];
    var on=['follow up with '+ag+' and move this request forward', 'following up with '+ag+' and moving this request forward'];
    if((r.purpose==='status'&&NO.test(r.ar))||(r.purpose==='channel'&&YES.test(r.ar))) help=on;
    if((r.purpose==='reconsider'&&NOTOURS.test(r.ar))||(r.purpose==='redirect'&&!r.dest)) help=['find the agency that can take up this request', 'finding the agency that can take up this request'];
    help=help||(done?['find out from '+ag+' what has been done and what remains', 'finding out from '+ag+' what has been done and what remains']
        :on);
    return joint?'We ask '+who+' to help us '+help[0]+'.':'We’d appreciate '+(you==='you'?'your':'the Borough President’s')+' help '+help[1]+'.';
  }
  // OMB's latest response, as the letter reports it. OMB mostly answers in stock
  // phrases, summarized here in short clauses, at most two, in OMB's order. What OMB says about
  // funding or status goes in every letter; its advice to see elected officials goes only to
  // them. A letter that asks elected officials for the money (money) leaves out OMB's word that
  // funds are uncertain or short when the agency has already said it lacks them, which adds
  // nothing, but keeps OMB's word that the agency recommends funding, which backs the ask. A
  // response that restates the agency, repeats what the agency said or sends the board back to
  // the agency is left out. Other text is quoted.
  var OMB_SAYS=[
    [/brought to the attention of your elected officials/i,'elected','recommended that we bring this request to our elected officials'],
    [/recommends funding this budget request, but at this time the availability of funds is uncertain/i,'money','said the agency recommends funding it but that funds are uncertain'],
    [/availability of funds is uncertain|funding for this request cannot be determined/i,'money','said the availability of funds is uncertain'],
    [/available funds are insufficient/i,'money','said available funds are insufficient'],
    [/cannot be funded in FY ?(\d{4})/i,'money','said it cannot be funded in FY$1'],
    [/not recommended for funding/i,'money','did not recommend it for funding'],
    [/has not submitted a proposal to increase funding/i,'money','said the agency has not proposed more funding for it'],
    [/restoring and\/or increasing funding is needed/i,'money','said more funding is needed for it'],
    [/depends on sufficient federal\/state funds|approved if the city receives sufficient federal and\/or state funds/i,'money','said approval depends on federal or state funds'],
    [/citywide personnel\/program\/equipment funds are maintained/i,'money','said citywide funds for this work stay at their current level'],
    [/will accommodate part of this request/i,'status','said the agency will accommodate part of it within existing resources'],
    [/will try to accommodate this (issue|request)/i,'status','said the agency will try to accommodate it within existing resources'],
    [/if approved, (?:the )?agency will accommodate this request within existing resources/i,'status','said the agency will accommodate it within existing resources if it is approved after review'],
    [/will accommodate this request within existing resources/i,'status','said the agency will accommodate it within existing resources'],
    [/recommended funding for this request in part/i,'status','said the agency recommended funding part of it'],
    [/partially funded/i,'status','said it is partially funded'],
    [/funded in a prior fiscal year and the scope is now underway/i,'status','said it was funded in a prior year and the work is underway'],
    [/funded in a prior fiscal year and the construction contract has been let/i,'status','said it was funded in a prior year and the construction contract has been let'],
    [/funded in a prior fiscal year and the (preliminary |final )?design contract has been let/i,'status','said it was funded in a prior year and the design contract has been let'],
    [/has already been funded/i,'status','said it has already been funded'],
    [/included in the ten-year plan/i,'status','said the project is in the Ten-Year Plan'],
    [/project is ongoing/i,'status','said the project is ongoing'],
    [/funding and\/or headcount was recently added/i,'status','said funding or staff was recently added'],
    [/includes a city-wide allocation for this work/i,'status','said the budget includes a citywide allocation for this work'],
    [/has already been completed/i,'status','said it has been completed'],
    [/not eligible for capital funding/i,'info','said it is not eligible for capital funding'],
    [/not a budget request/i,'info','said this is not a budget request'],
    [/does not seem to be applicable to the responsible agency/i,'info','said the request does not seem to apply to the agency'],
    [/sidewalks are the responsibility of the adjacent property owner/i,'info','said sidewalks are the responsibility of the adjacent property owner'],
    [/more information is needed from the community board|requires additional information from the community board/i,'info','said the agency needs more information from us'],
    [/includes more than one proposal/i,'info','noted that the request includes more than one proposal'],
    // Advice to give the agency more detail is the reason for a letter that offers it.
    [/reach out to the agency with more detail/i,'info','asked us to give the agency more detail about this request'],
    [/further (study|investigation)|requires further study|contact the (relevant |responsible )?(agency|borough commissioner|transit authority)|for more information|reach out to the agency/i,'skip','']
  ];
  // OMB's stock paragraph on sidewalks, curbs and ramps, cut to the parts a request is about.
  function sidewalkNote(r,o){ if(!/sidewalks are the responsibility of the adjacent property owner/i.test(o)) return null;
    var t=(r.title+' '+r.expl+' '+r.rd).toLowerCase(), parts=[];
    if(/sidewalk/.test(t)) parts.push('sidewalks are the responsibility of the adjacent property owner');
    if(/curb/.test(t)&&/curb repair/i.test(o)) parts.push('curb repair locations go to the Borough Commissioner for review');
    if(/ramp/.test(t)&&/pedestrian ramps/i.test(o)) parts.push('the budget includes a citywide allocation for pedestrian ramps');
    return parts.length?'In the '+r.budget+', OMB said '+andList(parts)+'.':''; }
  function ombNote(r,toElected,money){
    var o=(r.omb||'').replace(/\s+/g,' ').trim(), norm=function(s){ return s.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim(); };
    if(!o||/^OMB (supports the agency.s position|agrees with the agency)/i.test(o)||/^Agency (supports|does not support|will|has|is|cannot)/i.test(o)) return '';
    var sw=/sidewalks are the responsibility/i.test(r.ar)?null:sidewalkNote(r,o); if(sw!==null) return sw;
    if(/sidewalks are the responsibility/i.test(r.ar)&&/sidewalks are the responsibility/i.test(o)) return '';
    // Each phrase found is blanked out, so a longer stock phrase is not read again as a shorter one.
    var rest=o, got=[], found=false, broke=money&&/\bfund|\bmoney\b|\bcosts?\b|\bfinanc/i.test(r.ar);
    for(var i=0;i<OMB_SAYS.length;i++){
      var re=OMB_SAYS[i][0], kind=OMB_SAYS[i][1], m=re.exec(rest); if(!m) continue;
      found=true; rest=rest.slice(0,m.index)+m[0].replace(/./g,' ')+rest.slice(m.index+m[0].length);
      var c=OMB_SAYS[i][2].replace('$1',m[1]||'');
      if(kind==='skip'||re.test(r.ar)||(kind==='elected'&&!toElected)||(kind==='money'&&broke&&!/recommends/.test(c))) continue;
      if(!got.some(function(g){ return g.c===c; })) got.push({at:m.index, c:c});
    }
    if(found){ got.sort(function(a,b){ return a.at-b.at; });
      return got.length?'In the '+r.budget+', OMB '+got.slice(0,2).map(function(g){ return g.c; }).join(' and ')+'.':''; }
    if(norm(r.ar).indexOf(norm(o).slice(0,60))>-1) return '';
    return r.od?'In the '+r.budget+', OMB '+r.od+'.':'In the '+r.budget+', OMB responded, “'+stop(lead(o,2,300))+'”';
  }
  function signature(full){ return ['Sincerely,', fuName.value.trim()||'[Your name]', fuRole.value.trim()||'[Your title]', full].join('\n'); }
  // What the board asked for, in its description. Without one, the letter quotes the
  // board's own words, from the start through the first sentence that states the ask (the
  // first is often a heading or background), at least two sentences, or three when none of
  // them opens with an ask. ASK repeats _ASK_VERB in generate_cb2_html.py.
  var ASK=/^(?:requests?\s*[:\-–]\s*|please\s+)?(provide|fund|build|construct|reconstruct|install|repair|replace|renovate|upgrade|restore|create|establish|expand|increase|hire|add|allocate|conduct|study|develop|improve|maintain|support|continue|extend|implement|design|acquire|purchase|assign|enhance|rehabilitate|resurface|repave|plant|clean|remove|convert|open|keep|train|complete|reduce|ensure|update|modernize|redesign|investigate|evaluate|assess|reinstate|retain|preserve|protect|enforce|dredge|demolish|relocate|reopen|rebuild|widen|fix|address|resume|prevent|prohibit|expedite)\b/i;
  // The City's text can carry a stray "Explanation:" label, quotation marks lost as "?" and a
  // missing space after a period; a quote is cleaned of them.
  // Some boards wrote their own bookkeeping into a request ("; Bronx CB 3 capital budget request
  // #17; Tracking Code: 103200801C;" or "[formerly Tracking Code 202200006C]"), which a letter
  // leaves out as it does the City's.
  var BOOK='(?:'+[
      "FY ?['’]? ?\\d{2,4} priority request ?#? ?\\d+",
      '(?:(?:Bronx|Brooklyn|Manhattan|Queens|Staten Island) +)?(?:CB ?#? ?\\d+ +(?:[A-Z]{2,5} +)?)?(?:capital|expense) +(?:budget +)?(?:priority +)?(?:requests? *)?# ?\\d+(?: in FY ?\\d+)?(?=\\s*(?:[;,.()]|$))',
      'Priority *# *\\d+(?=[.,;]?\\s*(?:tracking (?:code|number)|$))',
      '[\\[(]?\\s*(?:(?:formerly|previous|prior|refer to:?|part of(?: last year[\'’]s)?) +)?(?:FY ?\\d{4} +)?(?:(?:tr?ack(?:ing)?|PY) (?:codes?|numbers?|no)\\b\\.?(?: was)? *[:;-]? *)?\\b\\d{9}[CE]\\b(?: *Priority *# *\\d+)?\\s*[\\])]?'
    ].join('|')+')', BOOKS=new RegExp('[;,]?\\s*'+BOOK+'(?:\\s*[;,.:–-]?\\s*'+BOOK+')*\\s*([;,.:–-]?)\\s*','gi');
  function noBooks(s){ s=(s||'').replace(/\bto tracking (?:code |number )?\d{9}[CE]\b/gi,'to this request');
    return s.replace(BOOKS,function(m,end,at){ var was=s.slice(0,at), next=s.slice(at+m.length);
        var over=!was.trim()||/[.!?;,:–-]\s*$/.test(was);
        if(!next) return over||end!=='.'?'':'.';
        if(over) return ' ';
        if(end==='.') return '. ';
        // "responded (212202003E) saying ..." is one sentence.
        return /^\s*\(/.test(m)&&/^[a-z]/.test(next)?(end===','?', ':' '):'; '; })
      .replace(/^[\s;,.:–-]+/,'').replace(/\s+/g,' ').trim(); }
  function cleanQuote(s){ return noBooks(s).replace(/^\s*(?:Request:\s*)?(?:Explanation:\s*)?/i,'').replace(/([.!?])\s*Explanation:\s*/g,'$1 ').replace(/([^.!?\s])\s*Explanation:\s*/g,'$1. ')
    .replace(/\?([A-Z][^?\n]{0,40}?)\?/g,'‘$1’').replace(/([a-z]{2})\.([A-Z][a-z])/g,'$1. $2')
    .replace(/\s+([,;])\s*/g,'$1 ').replace(/([^.])\.\.(?!\.)/g,'$1.'); }           // "the park ,and", "the park.."
  function askQuote(r){ var p=sentences(cleanQuote(r.expl)).filter(function(x){ return /[A-Za-z]{3}/.test(x); }), n=3;
    for(var j=0;j<Math.min(3,p.length);j++) if(ASK.test(p[j])){ n=Math.max(j+1,2); break; }
    return stop(clip((p.length?p:[r.title||'']).slice(0,n).join(' '),420)); }
  // The Register's site (FY2020 to FY2025) when the letter's words for the request leave it out.
  var GENERIC=/^(district ?wide|commercial districts?|citywide|city ?wide|various( locations| sites)?|n\/?a|tbd|brooklyn|bronx|manhattan|queens|staten island)$/i;
  function siteSentence(r,text){ var l=(r.loc||'').trim(); if(!l||GENERIC.test(l)) return '';
    var m=/^(.*?)\s+-\s+(.*?)\s+&\s+(.*)$/.exec(l), n=m?null:/^(.*?)\s+&\s+(.*)$/.exec(l), main=m?m[1]:n?n[1]:l;
    if(GENERIC.test(main.trim())) return '';
    var place=(m?(m[2].toLowerCase()===m[3].toLowerCase()?m[1]+' at '+m[2]:m[1]+' between '+m[2]+' and '+m[3]):n?n[1]+' at '+n[2]:l).replace(/[.\s]+$/,'');
    var key=main.toLowerCase().replace(/\b(street|avenue|road|boulevard|place|parkway|st|ave|rd|blvd|pl|pkwy)\b\.?/g,' ').replace(/[^a-z0-9]+/g,' ').trim();
    if(key&&(' '+text.toLowerCase().replace(/[^a-z0-9]+/g,' ')+' ').indexOf(' '+key+' ')>-1) return '';
    return ' The site is '+place+'.'; }
  // A letter opens in the board's voice, with who is writing and why: "On behalf of Queens
  // Community Board 2, I am writing to ask for your support in funding one of our FY2027
  // budget requests." Then it says what the board asked for. A letter is the board's own
  // advocacy, so it leaves out the City's bookkeeping (the request's tracking code, its priority
  // number, "capital request"), which the panel still shows.
  function opener(r,why){ return 'On behalf of '+r.full+', I am writing '+why+' one of our FY'+FY+' budget requests.'; }
  function asked(r,to){
    if(r.rd) return 'We asked '+to+' to '+r.rd+'.'+siteSentence(r,r.rd);
    var q=askQuote(r);
    return 'Our request to '+to+' read, “'+q+'”'+siteSentence(r,q);
  }
  // The City's stock "supports the request but can't accommodate it because ..." reads more
  // plainly without "can't accommodate it" when the reason is a lack of money, which says the
  // same on its own ("said it supports the request but doesn't have capital funding for the
  // project"). In a description "it" is the agency, so "because it doesn't ..." loses its "it".
  var NO_MONEY=/but can’t accommodate it because (?:it (?=(?:doesn’t have|does not have|has no|lacks|(?:needs|requires) (?:additional |more |capital )?fund(?:s|ing)|can’t (?:solely )?fund)\b)|(?=(?:(?:capital |additional |more )?funding (?:isn’t|is not|can’t|cannot|is needed|hasn’t|has not)|there(?:’s| is) no (?:capital )?funding)\b))/;
  // An agency's reference number for its own file ("case number DOT-729008-R4D2") tells the reader
  // of a letter nothing. The panel's copy of the response still has it.
  var FILE='[A-Z]{2,5}-\\d{5,6}-\\w{4}\\b';
  function noFiles(d){ return d.replace(new RegExp('\\b(duplicate of) request '+FILE,'g'),'$1 another request')
    .replace(new RegExp(',? ?(?:\\b(?:under|with) )?(?:\\b(?:tracking|reference|case) (?:number|code) |\\bcase |\\bcode )?\\b'+FILE,'g'),'')
    .replace(/,? ?(?:\b(?:under|with) )?\b(?:tracking|reference|case) (?:number|code) (?!\d{9}[A-Z])[\w-]*\d[\w-]*,?/g,'')
    .replace(/\b(space request) \d{2}-\d{4}\b/gi,'$1'); }
  function plainSaid(d){ return noFiles(d).replace(NO_MONEY,'but ').replace(/but can’t accommodate it without more funding/,'but would need more funding to do it'); }
  // A response that cites another of the board's requests by its tracking code ("a duplicate of
  // 209202726C") names it by what it asks instead, up to its first comma, and a code that is the
  // request's own reads "this same request".
  var CODE=/\b(?:(?:tracking code|tracking number|[Rr]equest) )?(\d{9}[A-Z]{1,2})\b(, which is this request’s own code)?/g;
  function codeRefs(d,r){ return d.replace(CODE,function(m,c){
    if(c===r.tc) return /duplicat/i.test(d)?'another of our requests':'this same request';
    var t=T.rows.filter(function(w){ return w.d.tc===c&&w.d.board===r.board; })[0], rd=t&&t.d.rd||'', k=rd.indexOf(', ');
    rd=k>0?rd.slice(0,k):rd;
    return rd&&rd.length<=120?'our request to '+rd:'another of our requests'; }); }
  // Agencies answer a year's requests early in the calendar year before it, so a letter written
  // later says when an answer that speaks of "this spring" or "next year" was given.
  var DATED=/\b(?:this|next|last|coming|current) (?:fiscal |calendar |school )?(?:year|spring|summer|fall|winter|month)\b/i;
  function dated(who,text){ return DATED.test(text)?'In its '+(+FY-1)+' response, '+who.replace(/^(The|Your) /,function(m){ return m.toLowerCase(); }):who; }
  // "It supports the request but can't accommodate it and that ..." is the City's stock answer with
  // the agency's own words after it, so they get a sentence of their own.
  var STOCK=/^(said (?:it (?:supports|doesn’t support) the request(?: and can accommodate it| but can’t accommodate it)?|it doesn’t understand the request as written(?: and needs more detail)?|the request has already been completed)),? and that /;
  function twoSentences(t){ return /It also said/.test(t)?t:t.replace(STOCK,'$1. It also said that '); }
  // What the agency said: its description, or the response quoted when it has none.
  function said(r,who,max){
    if(r.ad) return dated(who,r.ad)+' '+codeRefs(twoSentences(plainSaid(r.ad)),r)+'.';
    var q=stop(quote(r.ar,r,max));
    return q?dated(who,q)+' responded, “'+q+'”':'';
  }
  // A letter to the agency a response named calls it "your agency", as the rest of the letter does.
  function toYours(t,ag){ var names=[AGENCY_FULL[ag]||ag, ag].concat(ag==='Housing Preservation & Development'?['Department of Housing Preservation and Development','Housing Preservation and Development']:[])
      .map(function(n){ return curly(n).replace(/^(?:the|NYC|New York City) /i,''); }).filter(function(n,i,a){ return n.length>6&&a.indexOf(n)===i; });
    names.forEach(function(n){ var rx=n.replace(/[.*+?^${}()|[\]\\]/g,'\\$&').replace(/ (?:&|and) /g,' (?:&|and) ').replace(/ \\\+ /g,' (?:\\+|and|&) ');
      t=t.replace(new RegExp('\\ban? (?:NYC |New York City )?'+rx+' (?=[a-z])','g'),'your agency’s ');   // "a Department of Transportation project"
      t=t.replace(new RegExp('\\b(?:the )?(?:NYC |New York City )?'+rx+'(?![\\w’])','g'),'your agency'); });
    var k=t.indexOf('your agency'); return k<0?t:t.slice(0,k+11)+t.slice(k+11).replace(/\bthat (?:agency|department|office)\b/g,'you'); }
  // The letter's paragraphs in order, each with its part in the letter (see merge).
  function letterBody(r,xs){
    var ag=xs.filter(function(x){return x.kind==='agency';}), el=xs.filter(function(x){return x.kind!=='agency';});
    // A letter to the agency that responded calls it "your agency".
    var joint=ag.length>0&&el.length>0, own=!joint&&ag.length>0&&ag.every(function(x){ return x.ag===r.agency; });
    // A letter to elected officials leads with what it asks of them: funding, or their help.
    var money=el.length>0&&fundAsk(r);
    var why=money?'to ask for your support in funding':el.length&&!ag.length?'to ask for your help with':own?'to follow up on':'about';
    var p1=opener(r,why)+' '+asked(r, own?'your agency':agencyPhrase(r.agency)), h=histSentence(r); if(h) p1+=' '+h;
    var parts=[{k:'dear', t:'Dear '+andList(xs.map(salute))+','}, {k:'open', t:p1}], lf=factsOn(r);
    if(lf.length) parts.push({k:'facts', t:lf.join(' '), u:lf});
    if(r.purpose!=='no_response'){
      // A letter to the agency a response pointed to names the agency that responded.
      var who=own?'Your agency':ag.length&&!el.length&&ag.every(function(x){ return x.ag!==r.agency; })?Cap(agencyPhrase(r.agency)):'The agency';
      var p2=said(r, who, 360); if(p2&&ag.length&&!el.length&&r.dest&&ag.every(function(x){ return x.ag===r.dest&&x.ag!==r.agency; })) p2=toYours(p2,r.dest);
      p2=p2||'We haven’t seen a response from '+agencyPhrase(r.agency)+'.';
      // When OMB itself answered as the agency, its budget responses say the same.
      var o=r.agency==='Office of Management & Budget'?'':ombNote(r,el.length>0,money); if(o) p2+=' '+o;
      parts.push({k:'said', t:p2}); }
    if(ag.length) parts.push({k:'agency', t:agencyAsk(r, !joint, ag.every(function(x){return x.orig;}), false, ag, !joint&&/elected officials$/.test(r.action))});
    if(el.length) parts.push({k:'elected', t:electedAsk(r,el,joint)});
    parts.push({k:'thanks', t:el.length?'Thank you for your support.':'Thank you for your attention to this request.'});
    return parts;
  }
  function textOf(parts){ return parts.map(function(p){ return p.t; }).join('\n\n'); }
  // A DCP category title's "(i.e. ...)" list is dropped. A title still too long loses its
  // other asides, then a closing list of examples ("such as ...", "e.g. ..."), before any cut,
  // and a cut never leaves a parenthesis open.
  function shortTitle(t,max){ t=noBooks(t).replace(/\s*\((?:i\.e\.|e\.g\.)[^)]*\)?/gi,'').replace(/\s+/g,' ').trim().replace(/[\s.,;:]+$/,'').replace(/\s+(?:and|or|of|to|the|for|with|&)$/i,'');
    t=t.replace(/\(([^)]*)$/,'$1').replace(/\s+/g,' ');          // a parenthesis the title never closes
    if((t.match(/"/g)||[]).length%2) t=t.replace(/"([^"]*)$/,'$1');  // and a quotation mark
    if(t.length>max) t=t.replace(/\s*\([^)]*\)/g,'').trim();
    if(t.length>max) t=t.replace(/,?\s+(?:such as|e\.g\.|i\.e\.|including|for example|by providing)(?=[\s,]|$).*$/i,'').trim();
    var c=phraseCut(t,max), o=c.lastIndexOf('('); if(o>0&&c.indexOf(')',o)<0) c=c.slice(0,o).replace(/[\s,;:–-]+$/,'')+'…'; return c; }
  // A cut falls between words, never at an initial taken for a sentence's end ("Guy R."), and
  // backs up past a small word or a number ("at 128…") to the last word that carries meaning.
  function cut(s,max){ s=(s||'').replace(/\s+/g,' ').trim(); if(s.length<=max) return s;
    var c=s.slice(0,max).replace(/\s+\S*$/,''), w=/[\s,;:]+(?:\d\S*|at|on|in|of|to|the|a|an|and|or|for|with|from|by|its|our|their|between|near|along|as|such|than|into|over|under|via)$|[,;:.]$/i;
    while(w.test(c)) c=c.replace(w,''); return c+'…'; }
  // A subject too long to fit ends where a phrase ends, before a reason ("because ..."), a
  // purpose ("to help ..."), a range of streets ("between ...", "from ... to ..."), examples
  // ("such as ...") or a second action (", and repair ..."), so it reads whole. Only when no
  // such place fits is it cut between words. "Work with the agency to ..." and "Ask the
  // office to ..." keep their ask, which follows "to".
  var VERBS='repair|replace|install|add|create|provide|consider|expand|improve|build|upgrade|restore|audit|assess|hire|fund|maintain|study|develop|plant|remove|clean|establish|increase|enforce|extend|reconstruct|renovate|redesign';
  var BREAK=new RegExp(',?\\s(?=(?:because|since|which|where|while|so that|so|such as|including|especially|between|from (?=[^,]{1,60}? (?:to|through) )|throughout|for use|in order to|to (?:help|provide|clean|make|ensure|improve|reduce|address|support|allow|keep|prevent|protect|serve|meet|increase|create|accommodate|promote|encourage|deter|stop|bring|give|offer|reach|connect|attract|facilitate|mitigate|alleviate|combat|better|enhance|expand))\\b)|,\\s(?=and (?:'+VERBS+')\\b)','gi');
  var WITH=/^(?:(?:work|partner|coordinate|collaborate|meet)\b[^,]*\bwith\b|(?:ask|urge|encourage|require|direct|press|push|lobby|help|allow|enable|get)\b)/i;
  function phraseCut(s,max){ s=(s||'').replace(/\s+/g,' ').trim(); if(s.length<=max) return s;
    var best=-1, m; BREAK.lastIndex=0;
    while((m=BREAK.exec(s))){ if(m.index>max) break; var p=s.slice(0,m.index);
      if(m.index>=35&&!DANGLES.test(p)&&!(WITH.test(p)&&/^,?\sto /.test(s.slice(m.index)))) best=m.index; }
    return best>0?s.slice(0,best).replace(/[\s,;:]+$/,''):cut(s,max); }
  // A catch-all title ("Other capital budget request for DEP") says nothing about the request,
  // so the subject gives the start of its plain-language description instead.
  // A description that leans on "it" or "they" keeps the title, since a subject has nothing for
  // the pronoun to point to. "Its" becomes "the".
  // It is the description up to its first comma when that reads whole, else up to a clause
  // ("which ...", "including ..."), else a cut between words.
  var CLAUSE=/, (?:which|where|because|since|including|such as|while|whose|so that|so|as part of|after|before)\b/;
  var DANGLES=/\s(?:at|on|in|of|to|the|a|an|and|or|for|with|from|by|its|our|their|between|near|along|\d+(?:st|nd|rd|th)?|inspect|repair|replace|install|fund|build|add|provide|restore|create|improve|clean|remove|maintain|expand|increase|upgrade|renovate|reconstruct|hire|costing|costs|cost|worth|about|around|totaling|estimated|currently|using|who|that|is|are)$/i;
  // A category title's closing example ("..., e.g. better lighting") stays only when the request
  // speaks of it, since a request for cameras filed under that title is not about lighting.
  var EG_STOP=/^(better|other|more|provide|providing|such|including|example|various|additional|increase|improve|improved|enhance|expand|support|services?)$/;
  function egTitle(r){ var t=r.title||'', m=/,?\s+(?:e\.g\.|i\.e\.),?\s*(.*)$/i.exec(t); if(!m) return t;
    var text=(t.slice(0,m.index)+' '+r.expl+' '+(r.rd||'')).toLowerCase();
    var keep=(m[1].toLowerCase().match(/[a-z]{4,}/g)||[]).filter(function(w){ return !EG_STOP.test(w); }).some(function(w){ return text.indexOf(w.slice(0,5))>-1; });
    return keep?t:t.slice(0,m.index); }
  // A title three or more boards use is one of the City's menu categories ("Reconstruct streets").
  var menu=null;
  function menuTitle(t){ if(!menu){ var by={}; T.rows.forEach(function(w){ var k=val(w,'Title').trim(); (by[k]||(by[k]={}))[w.d.board]=1; });
      menu={}; Object.keys(by).forEach(function(k){ if(Object.keys(by[k]).length>2) menu[k]=1; }); }
    return /^Other\b/i.test(t)||!!menu[t.trim()]; }
  function subjectText(r){ if(!r.rd||!menuTitle(r.title||'')) return Cap(shortTitle(egTitle(r),90));
    var d=Cap(r.rd.replace(/\s+/g,' ').trim()), c=d.indexOf(', '), m=CLAUSE.exec(d);
    if(d.length<=100&&!/\b(its|it|they|their|them)\b/i.test(d)) return d;
    var t=c>=25&&c<=90&&!DANGLES.test(d.slice(0,c))?d.slice(0,c):m&&m.index>=25&&m.index<=90?d.slice(0,m.index):phraseCut(d,90);
    // A longer line beats one cut short. One still too long ends before its last phrase
    // ("... for LGBTQ, transgender and gender" ends at "Club"), so it reads whole.
    if(/…$/.test(t)){ t=phraseCut(d,130).replace(/…$/,'\u0000');
      if(/\u0000$/.test(t)){ t=t.slice(0,-1); var PH=/,? (?:to|for|with|at|in|on|from|by|through|near|along|that|which|while|where|including|and)(?= )/g, q, last=-1; while((q=PH.exec(t))) if(q.index>=45&&!DANGLES.test(t.slice(0,q.index))) last=q.index; if(last>0) t=t.slice(0,last); } }
    // "its Housing Connect program" is the agency's; "exceeded its lifespan" is not.
    if(/\b(?:exceeded|outlived|past|beyond|reached|due to|because of) its\b/i.test(t)) return Cap(shortTitle(egTitle(r),90));
    t=t.replace(/\bits\b/g,'the').replace(/^Its\b/,'The');
    return /\b(it|they|their|them)\b/i.test(t)?Cap(shortTitle(r.title,90)):t; }
  // "Funding request from Queens CB2: Sabba Park Fencing" when the letter asks elected
  // officials for the money, else "FY2027 budget request from Queens CB2: ...".
  function subject(r,xs){ var money=(xs||[]).some(function(x){ return x.kind!=='agency'; })&&fundAsk(r);
    return (money?'Funding request':'FY'+FY+' budget request')+' from '+(boardName[r.board]||r.board)+': '+subjectText(r); }

  // ---- a list of requests for one official (the digest) ----
  // A digest to an elected official asks for money when every request in it does.
  function digestMoney(g){ return g.x.kind!=='agency'&&g.reqs.every(fundAsk); }
  function digestBody(g){
    // One request reads as an ordinary letter, not a list of one.
    if(g.reqs.length===1) return letterBody(g.reqs[0],[g.x]);
    var x=g.x, rs=g.reqs, lines=[], elected=x.kind!=='agency', n=rs.length, many=n>1, it=many?'them':'it';
    var push=function(k,t){ lines.push({k:k, t:t}); };
    push('dear','Dear '+salute(x)+',');
    var intro='On behalf of '+g.full+', I am writing ', these=many?'the '+n+' FY'+FY+' budget requests':'the FY'+FY+' budget request';
    if(elected){
      var you=youFor([x]), yours=you==='you'?'your':'the Borough President’s';
      var money=digestMoney(g);
      var caps=rs.filter(function(r){ return r.type==='Capital'; }).length;
      push('open',intro+(money?'to ask for your support in funding ':'to ask for your help with ')+these+' below. '+(money
        ?'We ask that '+you+' advocate for funding '+it+' in the next fiscal year’s '+(caps===n?'capital budget':'budget')+'.'+discAsk(you,false,it)+HELPFUL
        :'We’d appreciate '+yours+' help moving '+it+' forward, through advocacy with the agencies and in the City’s budget.'));
    } else {
      // Requests another agency sent on are named as such, whether all of them or some, and
      // that agency is named when there is only one.
      var movedRs=rs.filter(function(r){ return r.dest===x.ag&&r.agency!==x.ag; }), moved=movedRs.length;
      var from=movedRs.map(function(r){ return r.agency; }).filter(function(v,i,a){ return a.indexOf(v)===i; }), who=from.length===1?agencyPhrase(from[0]):'';
      push('open',intro+'to follow up on '+these+(moved===n?' below, which '+(who||(many?'other agencies':'another agency'))+' directed to your agency.'
        :moved?' below. Of these, '+(moved===1?'one was made to '+(who||'another agency')+', which directed it':moved+' were made to '+(who||'other agencies')+', which directed them')+' to yours.'
        :' to your agency listed below.'));
    }
    var shown={};
    rs.forEach(function(r,i){
      var own=!elected&&r.agency===x.ag;
      // "We asked the agency to ..." names who was asked, so a description's "its" has its
      // agency. Without a description, the board's own words say more than a category title.
      var to=own?'your agency':agencyPhrase(r.agency);
      var head=(i+1)+'. '+(r.rd?'We asked '+to+' to '+r.rd+'.':'Our request to '+to+' read, “'+stop(clip(askQuote(r),220))+'”');
      // A fact the letter has already given (one about the whole district) is not repeated.
      var lf=(r.facts||[]).filter(function(f,j){ return !factOff[r.key+'|'+j]&&!shown[f.t]; }).map(function(f){ shown[f.t]=1; return f.t; }).join(' ');
      var h=histSentence(r), resp=said(r, own?'Your agency':'The agency', 260)||'No response was published.';
      var item=head+(h?' '+h:'')+(lf?' '+lf:'')+' '+resp;
      if(!elected) item+=' '+agencyAsk(r,true,x.orig,true);
      push(r.key,item);
    });
    push('thanks',elected?'Thank you for your support.':'Thank you for your attention to these requests.');
    return lines;
  }

  // ---- letters on screen ----
  function contactBits(o){
    var b=[]; if(o.email) b.push('<a href="mailto:'+esc(o.email)+'">'+esc(o.email)+'</a>');
    if(o.form) b.push('<a href="'+esc(o.form)+'" target="_blank" rel="noopener">contact form</a>');
    if(o.phone) b.push(esc(o.phone)); var u=o.url||o.src; if(u) b.push('<a href="'+esc(u)+'" target="_blank" rel="noopener">source</a>');
    if(o.mine) b.push('<button type="button" class="fu-link" data-forget="'+esc(o.idx)+'">remove</button>');
    return b.join(' · ');
  }
  // A response can give a link without its "https://", which the browser would look for on this site.
  function href(u){ return /^[a-z][a-z0-9+.-]*:/i.test(u)?u:'https://'+u.replace(/^\/+/,''); }
  function mailHref(to,subj,body){ return 'mailto:'+to.join(',')+'?subject='+encodeURIComponent(subj)+'&body='+encodeURIComponent(body.replace(/\n/g,'\r\n')); }
  // A request can have a letter to each of several recipients. Its mark lists everyone a letter
  // went to, and a letter counts as sent when its own recipients are all on the list. (A mark
  // from before names were kept counts for every letter.)
  // Each change starts from what the browser has saved, since the page may be open in two tabs.
  function letterSent(rows,to){ return rows.length>0&&rows.every(function(r){ var m=sent[r.key]; return !!m&&(!m.to||!m.to.length||to.every(function(n){ return m.to.indexOf(n)>-1; })); }); }
  function sentOn(m,n){ return m.on&&m.on[n]||m.d; }
  function saveSent(rows){ save('cbFollowupSent',sent); marksChanged=true; rows.forEach(function(r){ paintSent(r.row); }); renderCards(); }
  // Marks each request as sent to each name, today unless it already has a date for that name.
  // Returns the marks this added, so that undoing it leaves the earlier ones.
  function markSent(rows,to){ var d=today(), added=[]; sent=load('cbFollowupSent',sent); rows.forEach(function(r){
      if(sent[r.key]&&!(sent[r.key].to||[]).length) return;
      var m=sent[r.key]||{to:[]}, on={}; m.to=m.to||[]; m.to.forEach(function(n){ on[n]=sentOn(m,n); });
      to.forEach(function(n){ if(!on[n]){ on[n]=d; m.to.push(n); added.push(r.key+'|'+n); } });
      sent[r.key]={d:lastDate(on)||d, to:m.to, on:on}; }); saveSent(rows); return added; }
  function unmark(rows,to,only){ sent=load('cbFollowupSent',sent); rows.forEach(function(r){ var m=sent[r.key], on={}; if(!m||(only&&!(m.to||[]).length)) return;
      var left=(m.to||[]).filter(function(n){ return to.indexOf(n)<0||(only&&only.indexOf(r.key+'|'+n)<0); });
      left.forEach(function(n){ on[n]=sentOn(m,n); });
      if(left.length) sent[r.key]={d:lastDate(on), to:left, on:on}; else delete sent[r.key]; }); saveSent(rows); }
  function lastDate(on){ return Object.keys(on).map(function(n){ return on[n]; }).sort().pop(); }
  // "Oct 1, 2026 to Council Member Julie Won; Nov 15, 2026 to ...", one date at a time.
  function sentText(m,fmt){ if(!m.to||!m.to.length) return fmt(m.d); var by={}; m.to.forEach(function(n){ var d=sentOn(m,n); (by[d]||(by[d]=[])).push(n); });
    return Object.keys(by).sort().map(function(d){ return fmt(d)+' to '+andList(by[d]); }).join('; '); }
  var marksChanged=false, justSent={};
  // An edited letter whose draft has since changed (another recipient, a fact or an ask checked)
  // takes in the change and keeps what the user wrote. A draft is a list of paragraphs, each with
  // its part in the letter (k), its text (t) and, for local facts, its units (u). Each paragraph
  // of the draft the user started from is matched to the text's paragraph that holds it now, as it
  // was or reworded. The new draft then changes only the sentences that differ between drafts.
  function like(a,b){ var W=function(s){ return s.toLowerCase().match(/[\w’']+/g)||[]; }, x=W(a), y=W(b), n=x.length+y.length, c=0;
    x.forEach(function(w){ var k=y.indexOf(w); if(k>-1){ y.splice(k,1); c++; } }); return n?2*c/n:0; }
  function units(p){ return p?p.u||sentences(p.t):[]; }
  // Where a sentence of the draft is in a paragraph: [start, end], found as written, or as the
  // user's rewording of it, which is never a sentence that belongs to another part of the drafts.
  function locate(t,u,others){ var k=t.indexOf(u); if(k>-1) return [k,k+u.length];
    var best=null, top=0.5, from=0; sentences(t).forEach(function(s){ var at=t.indexOf(s,from); if(at<0) return; from=at+s.length;
      if(others.some(function(o){ return o!==u&&o.indexOf(s)>-1; })) return; var v=like(s,u); if(v>=top){ top=v; best=[at,at+s.length]; } }); return best; }
  function mergePar(t,a,b){
    if(b&&t.indexOf(a.t)>-1) return t.replace(a.t,function(){ return b.t; });
    var A=units(a), B=units(b), all=A.concat(B), gone=A.filter(function(u){ return B.indexOf(u)<0; }), fresh=B.filter(function(u){ return A.indexOf(u)<0; });
    gone.forEach(function(u){
      // The same sentence in other words ("We ask that you ..." now "We ask Council Member Won to ...").
      var to=a.u?null:fresh.filter(function(v){ return like(u,v)>=0.4; })[0], k=t.indexOf(u);
      if(to!=null){ fresh.splice(fresh.indexOf(to),1); if(k>-1) t=t.slice(0,k)+to+t.slice(k+u.length); return; }
      (k>-1?[u]:sentences(u)).forEach(function(s){ var at=locate(t,s,all); if(at) t=(t.slice(0,at[0]).replace(/ +$/,'')+' '+t.slice(at[1]).replace(/^ +/,'')).trim(); }); });
    fresh.forEach(function(u){ var i=B.indexOf(u), k, next=B[i+1], n=next&&fresh.indexOf(next)<0?t.indexOf(next):-1, at=null, p=i;
      while(!at&&--p>=0) at=locate(t,sentences(B[p]).pop()||B[p],all);       // after the unit before it, all of it
      k=n>-1?n:at?at[1]:t.length; t=(t.slice(0,k).replace(/ +$/,'')+' '+u+' '+t.slice(k).replace(/^ +/,'')).trim(); });
    return t; }
  function merge(text,A,B,sig){ var P=text.split('\n\n').map(function(t){ return {t:t}; }), end={k:'sig',t:sig}, Z=A.concat(end), n=Z.length, m=P.length, S=[], i, j, cell={};
    // Match the paragraphs in order, for the most words in common.
    for(i=n;i>=0;i--){ S[i]=[]; for(j=m;j>=0;j--) S[i][j]=i===n||j===m?0:Math.max(S[i+1][j],S[i][j+1],S[i+1][j+1]+score(Z[i].t,P[j].t)); }
    for(i=j=0;i<n&&j<m;){ if(S[i][j]===S[i+1][j+1]+score(Z[i].t,P[j].t)){ cell[Z[i].k]=P[j]; i++; j++; } else if(S[i][j]===S[i+1][j]) i++; else j++; }
    function score(a,b){ return b.trim()===a?3:b.indexOf(a)>-1?2:0.05+like(a,b); }
    var was={}, now={}; A.forEach(function(p){ was[p.k]=p; if(!cell[p.k]||cell[p.k].t.indexOf(p.t)<0) P.forEach(function(c){ if(c.t.indexOf(p.t)>-1) cell[p.k]=c; }); }); B.forEach(function(p){ now[p.k]=p; });
    A.forEach(function(p){ var c=cell[p.k]; if(now[p.k]||!c) return; c.t=mergePar(c.t,p,null); if(!c.t) P.splice(P.indexOf(c),1); cell[p.k]=null; });
    B.forEach(function(p,x){ var o=was[p.k], c=cell[p.k]; if(o&&o.t===p.t) return;
      if(c){ c.t=mergePar(c.t,o,p); return; }
      // A paragraph the user deleted stays deleted, but for what the new draft adds to it.
      var t=o?mergePar('',o,p):p.t; if(!t) return; c=cell[p.k]={t:t};
      for(var y=x-1;y>=0&&!cell[B[y].k];y--); if(y>=0){ P.splice(P.indexOf(cell[B[y].k])+1,0,c); return; }
      for(y=x+1;y<B.length&&!cell[B[y].k];y++); P.splice(y<B.length?P.indexOf(cell[B[y].k]):0,0,c); });
    return P.map(function(c){ return c.t; }).join('\n\n'); }
  // One letter card. key keeps a user's edits while the page is open, through redraws and when the
  // panel is closed and opened again: the text under key, the subject under key|s, the
  // signature the text ended with under key|g and the draft it was edited from (its paragraphs)
  // under key|b. sig is the signature in the text.
  function letterCard(key,toLabel,xs,subj,parts,rows,full){
    var body=textOf(parts);
    var emails=xs.map(function(x){return x.o.email;}).filter(Boolean), forms=xs.filter(function(x){return !x.o.email&&x.o.form;});
    var w=document.createElement('div'); w.className='fu-letter';
    var names=xs.map(function(x){ return x.name; }), isSent=letterSent(rows,names);
    w.innerHTML='<div class="fu-to"><b>To</b> '+esc(toLabel)+'</div><input class="fu-subj fu-in" aria-label="Subject">'+
      '<textarea class="fu-body" rows="14" aria-label="Letter"></textarea><div class="fu-acts">'+
      '<button type="button" class="fu-act fu-copy">Copy letter</button>'+(emails.length?'<a class="fu-act fu-mail" href="#">Open in email</a>':'')+
      forms.map(function(x){ return '<a class="fu-act" href="'+esc(x.o.form)+'" target="_blank" rel="noopener">Open '+esc((x.ag||'').replace(/^Department of /,'')||'contact')+' form</a>'; }).join('')+
      '<button type="button" class="fu-act fu-sentbtn">'+(isSent?'Sent ✓ (undo)':(rows.length>1?'Mark these '+rows.length+' requests sent':'Mark as sent'))+'</button>'+
      '<button type="button" class="fu-link fu-undo" hidden>Undo my edits</button><span class="fu-copied" hidden role="status">Copied</span></div><div class="fu-warn" hidden></div>';
    var subjEl=w.querySelector('.fu-subj'), bodyEl=w.querySelector('.fu-body');
    var sig=signature(full), first=body+'\n\n'+sig, was=edits[key+'|g'];
    if(edits[key]!=null&&was&&was!==sig&&edits[key].slice(-was.length)===was) edits[key]=edits[key].slice(0,-was.length)+sig;   // a name typed since
    if(edits[key]!=null&&textOf(edits[key+'|b'])!==body) edits[key]=merge(edits[key],edits[key+'|b'],parts,sig);
    if(edits[key]!=null){ edits[key+'|g']=sig; edits[key+'|b']=parts; }
    var text=edits[key]!=null?edits[key]:first;
    subjEl.value=edits[key+'|s']!=null?edits[key+'|s']:subj; bodyEl.value=text; w.dataset.sig=sig; w.dataset.full=full; w.dataset.key=key;
    bodyEl.addEventListener('input',function(){ edits[key]=bodyEl.value; edits[key+'|g']=w.dataset.sig; edits[key+'|b']=parts; warn(); });
    subjEl.addEventListener('input',function(){ edits[key+'|s']=subjEl.value; warn(); });
    var undo=w.querySelector('.fu-undo');
    undo.addEventListener('click',function(){ delete edits[key]; delete edits[key+'|s']; delete edits[key+'|g']; delete edits[key+'|b'];
      subjEl.value=subj; bodyEl.value=body+'\n\n'+w.dataset.sig; warn(); bodyEl.focus(); });
    function warn(){ undo.hidden=edits[key]==null&&edits[key+'|s']==null; var n=mailHref(emails,subjEl.value,bodyEl.value).length, el=w.querySelector('.fu-warn');
      el.hidden=!(emails.length&&n>1900); el.textContent='This letter is long for an email link. If your email program cuts it off, use Copy letter.'; }
    warn();
    w.querySelector('.fu-copy').addEventListener('click',function(){
      var t=bodyEl.value, done=function(){ var c=w.querySelector('.fu-copied'); c.hidden=false; setTimeout(function(){c.hidden=true;},1500); };
      if(navigator.clipboard&&navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(done,function(){ bodyEl.select(); document.execCommand('copy'); done(); });
      else { bodyEl.select(); document.execCommand('copy'); done(); } });
    var m=w.querySelector('.fu-mail');
    if(m) m.addEventListener('click',function(e){ e.preventDefault(); location.href=mailHref(emails,subjEl.value,bodyEl.value); });
    w.querySelector('.fu-sentbtn').addEventListener('click',function(){
      var k=key+'|'+names.join('|');       // a joint letter's recipients change
      if(letterSent(rows,names)){ unmark(rows,names,justSent[k]); delete justSent[k]; } else justSent[k]=markSent(rows,names);
      paintBtn(); });
    function paintBtn(){ w.querySelector('.fu-sentbtn').textContent=letterSent(rows,names)?'Sent ✓ (undo)':(rows.length>1?'Mark these '+rows.length+' requests sent':'Mark as sent'); }
    w.repaint=paintBtn; return w;
  }
  // A new name or title updates each letter's signature in place, keeping any edits.
  function updateSignatures(){
    save('cbFollowupSender',{name:fuName.value, role:fuRole.value});
    [].forEach.call(document.querySelectorAll('#fuLetters .fu-letter'),function(w){
      var b=w.querySelector('.fu-body'), old=w.dataset.sig, neu=signature(w.dataset.full);
      if(old&&b.value.slice(-old.length)===old){ b.value=b.value.slice(0,-old.length)+neu; w.dataset.sig=neu;
        if(edits[w.dataset.key]!=null){ edits[w.dataset.key]=b.value; edits[w.dataset.key+'|g']=neu; } }
    });
  }
  // Adding or removing a contact keeps the recipients already chosen. A contact just added is
  // chosen, unless it was added in another tab (quiet).
  function relist(added,quiet){ var on={}; list.forEach(function(x){ on[x.id]=x.on; });
    list=recipients(cur); list.forEach(function(x){ if(x.id in on) x.on=on[x.id]; else if(added!==undefined) x.on=!!x.o.mine&&x.o.email===added; else if(quiet) x.on=false; });
    renderRecips(); renderLetters(); var s=document.querySelector('#fuRecips summary'); if(s&&!quiet) s.focus(); }
  function renderRecips(){
    var box=document.getElementById('fuRecips'); box.innerHTML='';
    var heads={agency:'Agency',council:'Council Members',bp:'Borough President'}, last='', agencies=[];
    list.forEach(function(x,i){
      if(x.kind!==last){ var h=document.createElement('div'); h.className='fu-sub'; h.textContent=heads[x.kind]; box.appendChild(h); last=x.kind; }
      if(x.kind==='agency'&&agencies.indexOf(x.ag)<0) agencies.push(x.ag);
      var l=document.createElement('label'); l.className='fu-rcp';
      l.innerHTML='<input type="checkbox" data-i="'+i+'"'+(x.on?' checked':'')+'><span><b>'+esc(x.label)+'</b><br><small>'+(contactBits(x.o)||'no email or form on file')+'</small></span>';
      box.appendChild(l);
      [].forEach.call(l.querySelectorAll('[data-forget]'),function(b){ b.addEventListener('click',function(e){ e.preventDefault();
        mine=load('cbFollowupContacts',mine); mine[x.ag]=(mine[x.ag]||[]).filter(function(m){ return m.email!==x.o.email||m.name!==x.o.person; }); if(!mine[x.ag].length) delete mine[x.ag]; save('cbFollowupContacts',mine); relist(); }); });
    });
    var ag=cur.dest||cur.agency;
    if(ag&&ag!=='Other'){
      var f=document.createElement('div'); f.className='fu-add';
      f.innerHTML='<details><summary>Add your own contact for '+esc(ag)+'</summary><div class="fu-row">'+
        '<input class="fu-in" placeholder="Name" data-f="name"><input class="fu-in" placeholder="Email" type="email" data-f="email">'+
        '<button type="button" class="fu-act fu-copy">Save</button></div><small>Saved in this browser and offered first for '+esc(ag)+' requests.</small></details>';
      f.querySelector('button').addEventListener('click',function(){
        var n=f.querySelector('[data-f=name]').value.trim(), e=f.querySelector('[data-f=email]').value.trim();
        var em=f.querySelector('[data-f=email]'), ok=/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e);
        em.setCustomValidity(ok?'':'Enter an email address, such as name@agency.nyc.gov.'); if(!ok){ em.reportValidity(); return; }
        mine=load('cbFollowupContacts',mine); (mine[ag]=mine[ag]||[]).push({name:n, email:e}); save('cbFollowupContacts',mine);
        relist(e); });
      f.querySelector('[data-f=email]').addEventListener('input',function(){ this.setCustomValidity(''); });
      box.appendChild(f);
    }
  }
  // The discretionary-funds box shows only when a letter asks elected officials for money.
  function showDisc(on){ document.getElementById('fuDiscSec').hidden=!on; document.getElementById('fuDisc').checked=askDisc; }
  function renderLetters(){
    var box=document.getElementById('fuLetters'); box.innerHTML='';
    var sel=list.filter(function(x){return x.on;});
    showDisc(fundAsk(cur)&&sel.some(function(x){ return x.kind!=='agency'; }));
    if(!sel.length){ box.innerHTML='<p class="fu-empty">Select at least one recipient to draft a letter.</p>'; return; }
    var groups=mode==='joint'?[sel]:sel.map(function(x){return [x];});
    groups.forEach(function(g){
      var key=cur.key+(mode==='joint'?'|joint':'|one|'+g[0].id);
      box.appendChild(letterCard(key, g.map(function(x){return x.name;}).join('; '), g, subject(cur,g), letterBody(cur,g), [cur], cur.full));
    });
  }
  function show(){ dlg.hidden=false; document.body.classList.add('fu-lock'); dlg.querySelector('.fu-x').focus(); }
  function open(w){
    cur=request(w); list=recipients(cur); lastFocus=document.activeElement; digest=null;
    document.getElementById('fuRecipSec').hidden=false; document.getElementById('fuModeSec').hidden=false;
    document.getElementById('fuTitle').textContent=cur.title||'Follow up';
    var meta='<span class="pill fu-pill fu-'+(SLUG[cur.action]||'n')+'">'+esc(cur.action||'No label')+'</span> '+esc(cur.why);
    meta+='<div class="fu-small">'+esc(cur.full)+' · FY'+esc(FY)+' '+esc(cur.type)+(cur.pri?' priority '+esc(cur.pri):'')+(cur.tc?' · tracking code '+esc(cur.tc):'')+' · '+esc(cur.agency)+'</div>';
    if(cur.hist.length>=2) meta+='<div class="fu-small">Requested in '+cur.hist.length+' budget years: '+esc(cur.hist.map(function(y){return 'FY'+y;}).join(', '))+'.'+
      (cur.prior?' The FY'+esc(cur.prior.slice(0,4))+' response was “'+esc(stop(cur.prior.slice(6)))+'”':'')+'</div>';
    if(cur.cds.length) meta+='<div class="fu-small">The request’s site ('+esc(cur.where)+') is in Council District '+esc(cur.cds.join(' and '))+'.</div>';
    if(cur.dest) meta+='<div class="fu-small">The response points to '+esc(agencyPhrase(cur.dest))+(C.agency[cur.dest]?'.':'. No contact for it is on file, so add one below or add its address yourself.')+'</div>';
    else if(cur.named) meta+='<div class="fu-small">The response names this contact: '+esc(cur.named)+'</div>';
    if(cur.action==='Use 311 or another channel'){
      if(cur.url) meta+='<div class="fu-small"><a href="'+esc(href(cur.url))+'" target="_blank" rel="noopener">Open the link the response gives</a></div>';
      else if(says311(cur)) meta+='<div class="fu-small"><a href="https://portal.311.nyc.gov/" target="_blank" rel="noopener">Open 311</a></div>';
      else meta+='<div class="fu-small">The response names another process or program. The letter below asks the agency about it.</div>'; }
    else if(cur.url) meta+='<div class="fu-small">The response links to <a href="'+esc(href(cur.url))+'" target="_blank" rel="noopener">'+esc(clip(cur.url,80))+'</a></div>';
    if(cur.action==='No follow-up needed') meta+='<div class="fu-small">No follow-up is needed. Select a recipient to draft a letter anyway.</div>';
    var st=sent[cur.key]; if(st) meta+='<div class="fu-small fu-sentnote">Marked sent '+esc(sentText(st,niceDate))+'.</div>';
    document.getElementById('fuMeta').innerHTML=meta;
    document.getElementById('fuReport').setAttribute('data-about',cur.full+', FY'+FY+', '+(cur.title||'untitled')+(cur.tc?' ('+cur.tc+')':''));
    document.getElementById('fuAsOf').textContent=C.asOf?'council contacts as of '+C.asOf:'as published';
    document.getElementById('fuFactSec').hidden=!cur.facts.length;
    document.getElementById('fuFacts').innerHTML=cur.facts.map(function(f,i){
      return '<label class="fu-fact"><input type="checkbox" data-fi="'+i+'"'+(factOff[cur.key+'|'+i]?'':' checked')+'> <span>'+esc(f.t)+
        ' <a href="'+esc(f.u)+'" target="_blank" rel="noopener">'+esc(f.s)+'</a></span></label>'; }).join('');
    renderRecips(); renderLetters(); show();
  }
  function openDigest(){
    var rows=T.visible().filter(function(w){ var a=val(w,'Follow-up'); return a&&a!=='No follow-up needed'; });
    var groups={}, order=[];
    rows.forEach(function(w){ var r=request(w);
      recipients(r).filter(function(x){ return x.on; }).forEach(function(x){
        var k=r.board+'|'+x.id; if(!groups[k]){ groups[k]={board:r.board, full:r.full, x:x, reqs:[]}; order.push(k); }
        groups[k].reqs.push(r); }); });
    var kindRank={agency:0, council:1, bp:2};
    order.sort(function(a,b){ var A=groups[a], B=groups[b];
      return A.board.localeCompare(B.board)||kindRank[A.x.kind]-kindRank[B.x.kind]||A.x.name.localeCompare(B.x.name); });
    cur=null; lastFocus=document.activeElement;
    digest=order.map(function(k){ return groups[k]; });
    document.getElementById('fuRecipSec').hidden=true; document.getElementById('fuModeSec').hidden=true;
    document.getElementById('fuFactSec').hidden=true;
    var boards={}; digest.forEach(function(g){ boards[g.board]=1; });
    document.getElementById('fuReport').removeAttribute('data-about');
    document.getElementById('fuTitle').textContent='Letters for the '+rows.length+' requests shown';
    document.getElementById('fuMeta').innerHTML='<div class="fu-small">One letter per official, listing every request shown that the official can help with. '+
      'Recipients follow each request’s follow-up, as in its own Draft letter panel. Requests marked “No follow-up needed” and those that only need 311 or a link are left out.'+
      (Object.keys(boards).length>1?' The requests come from '+Object.keys(boards).length+' boards, so each board gets its own letters.':'')+'</div>';
    document.getElementById('fuAsOf').textContent=C.asOf?'council contacts as of '+C.asOf:'as published';
    renderDigest(); show();
  }
  function renderDigest(){
    var box=document.getElementById('fuLetters'), boards={}; box.innerHTML='';
    digest.forEach(function(g){ boards[g.board]=1; });
    showDisc(digest.some(function(g){ return g.reqs.length===1?g.x.kind!=='agency'&&fundAsk(g.reqs[0]):digestMoney(g); }));
    if(!digest.length) box.innerHTML='<p class="fu-empty">None of the requests shown has a recipient to write to.</p>';
    var many=Object.keys(boards).length>1, lastBoard='';
    digest.forEach(function(g,i){
      if(many&&g.board!==lastBoard){ var h=document.createElement('div'); h.className='fu-sub'; h.textContent=g.full; box.appendChild(h); lastBoard=g.board; }
      var bn=boardName[g.board]||g.board, subj=g.reqs.length===1?subject(g.reqs[0],[g.x]):digestMoney(g)?'Funding requests from '+bn+': '+g.reqs.length+' FY'+FY+' budget requests'
        :'FY'+FY+' budget requests from '+bn+': '+g.reqs.length+' requests for follow-up';
      box.appendChild(letterCard('dig|'+g.board+'|'+g.x.id+'|'+g.reqs.map(function(r){return r.key;}).join(), g.x.name+' · '+g.reqs.length+' request'+(g.reqs.length>1?'s':''), [g.x], subj, digestBody(g), g.reqs, g.full));
    });
  }
  // A list of sent or unsent letters takes in what was marked while the panel was open.
  // The request, or the one that takes its place, stays where it was on the screen.
  function close(){ dlg.hidden=true; document.body.classList.remove('fu-lock'); var f=lastFocus;
    if(window.cbRowFilter&&marksChanged){ var r=cur&&T.hold(cur.row,function(){ T.apply(); }); if(!cur) T.apply(); if(!f||!f.isConnected) f=r&&r.el.querySelector('.fu-btn'); }
    marksChanged=false; if(!f||!f.isConnected) f=document.getElementById('q'); if(f) f.focus({preventScroll:true}); }

  // ---- the table: sent marks, counts, the Follow-up menu ----
  // The date of a sent letter shows in the row's Follow-up cell. The table script calls this for
  // each row it draws (cbOnRow).
  function paintSent(w){ var cell=w.el&&w.el.querySelector('.fu-cell'); if(!cell) return; var b=cell.querySelector('.fu-sent'), s=sent[rowKey(w)];
    if(s){ if(!b){ b=document.createElement('span'); b.className='fu-sent'; cell.insertBefore(b,cell.querySelector('.fu-btn')); } b.textContent='Sent '+niceDate(s.d).replace(/, \d{4}$/,''); }
    else if(b) b.remove(); }
  function unsent(w){ var a=val(w,'Follow-up'); return !!a&&a!=='No follow-up needed'&&!sent[rowKey(w)]; }
  function isSent(w){ return !!sent[rowKey(w)]; }
  var fuSel=document.getElementById('fuSel'), cards=document.getElementById('fuCards');
  function renderCards(){
    if(!cards) return;
    var c=T.countBy('Follow-up', isSent), vis=T.visible().filter(function(w){ var a=val(w,'Follow-up'); return a&&a!=='No follow-up needed'; }), shown=vis.length;
    // Each letter comes from one board, so the per-official letters need one board selected.
    var nb=Object.keys(vis.reduce(function(o,w){ o[w.d.board]=1; return o; },{})).length;
    var cur0=T.getSet('Follow-up'), one=cur0&&cur0.length===1?cur0[0]:'';
    cards.innerHTML=ACTIONS.map(function(a){ return '<button type="button" class="fu-card fu-'+SLUG[a]+(one===a?' on':'')+'" data-a="'+esc(a)+'" aria-pressed="'+(one===a)+'"><span>'+esc(a)+'</span><b>'+(c[a]||0)+'</b></button>'; }).join('')+
      '<button type="button" class="fu-card fu-sentcount'+(window.cbRowFilter===isSent?' on':'')+'" aria-pressed="'+(window.cbRowFilter===isSent)+'"><span>Marked sent</span><b>'+(c.__extra||0)+'</b></button>'+
      '<button type="button" class="fu-digest"'+(shown&&nb===1?'':' disabled')+'>'+(nb>1?'Pick one board to draft one letter per official':'Draft one letter per official ('+shown+(shown===1?' request)':' requests)'))+'</button>';
    [].forEach.call(cards.querySelectorAll('.fu-card[data-a]'),function(b){ b.addEventListener('click',function(){
      window.cbRowFilter=null; var a=b.dataset.a; T.setSet('Follow-up', one===a?null:[a]); }); });
    cards.querySelector('.fu-digest').addEventListener('click',openDigest);
  }
  function syncSel(){ if(!fuSel) return; var s=T.getSet('Follow-up'), v='';
    if(window.cbRowFilter===unsent) v='__unsent';
    else if(window.cbRowFilter===isSent) v='__sent';
    else if(s&&s.length===1) v=s[0];
    else if(s&&s.length===5&&s.indexOf('No follow-up needed')<0) v='__needs';
    else if(s) v='__custom';
    fuSel.value=v; }
  if(fuSel) fuSel.addEventListener('change',function(){ var v=fuSel.value; window.cbRowFilter=null;
    if(!v) T.setSet('Follow-up',null);
    else if(v==='__needs') T.setSet('Follow-up',ACTIONS.slice(0,5));
    else if(v==='__unsent'){ window.cbRowFilter=unsent; T.setSet('Follow-up',ACTIONS.slice(0,5)); }
    else if(v==='__sent'){ window.cbRowFilter=isSent; T.setSet('Follow-up',null); }
    else if(v!=='__custom') T.setSet('Follow-up',[v]); });
  // The Marked sent card shows the requests whose letters are marked sent in this browser.
  if(cards) cards.addEventListener('click',function(e){ if(!e.target.closest('.fu-sentcount')) return;
    if(window.cbRowFilter===isSent){ window.cbRowFilter=null; T.apply(); } else { window.cbRowFilter=isSent; T.setSet('Follow-up',null); } });
  window.cbUrlExtras=function(p){ if(window.cbRowFilter===unsent) p.set('fu','unsent'); else if(window.cbRowFilter===isSent) p.set('fu','sent'); };
  window.cbCsvExtras={cols:['Tracking Code','Follow-up Agency','Follow-up Why','Requested In','Letter Sent','Letter Sent To'],
    values:function(w){ var s=sent[rowKey(w)];
      return [w.d.tc||'', w.d.fa||'', w.d.why||'', (w.d.hy||'').split('|').filter(function(y){ return y&&+y<=+FY; }).map(function(y){return 'FY'+y;}).join(', '), s?s.d:'', s&&s.to?s.to.map(function(n){ return n+(sentOn(s,n)===s.d?'':' ('+sentOn(s,n)+')'); }).join('; '):'']; }};
  document.addEventListener('cb:applied',function(){ renderCards(); syncSel(); });

  [fuName,fuRole].forEach(function(el){ el.addEventListener('input',updateSignatures); });
  document.addEventListener('click',function(e){ var b=e.target.closest&&e.target.closest('.fu-btn'); if(b) open(T.rowOf(b.closest('tr'))); });
  document.getElementById('fuRecips').addEventListener('change',function(e){ var i=e.target.getAttribute('data-i'); if(i===null) return; list[+i].on=e.target.checked; renderLetters(); });
  [].forEach.call(document.querySelectorAll('input[name=fuMode]'),function(r){ r.addEventListener('change',function(){ mode=r.value; renderLetters(); }); });
  document.getElementById('fuDisc').addEventListener('change',function(){ askDisc=this.checked; if(cur) renderLetters(); else if(digest) renderDigest(); });
  document.getElementById('fuFacts').addEventListener('change',function(e){
    var i=e.target.getAttribute('data-fi'); if(i===null||!cur) return;
    var k=cur.key+'|'+i; if(e.target.checked) delete factOff[k]; else factOff[k]=1;
    renderLetters(); });
  dlg.querySelector('.fu-x').addEventListener('click',close);
  // Only a press that also began on the backdrop closes the panel: selecting text can end there.
  var pressedOn=null; dlg.addEventListener('mousedown',function(e){ pressedOn=e.target; });
  dlg.addEventListener('click',function(e){ if(e.target===dlg&&pressedOn===dlg) close(); });
  document.addEventListener('keydown',function(e){ if(dlg.hidden) return;
    if(e.key==='Escape') close();
    // Tab goes around the panel rather than into the page behind it.
    if(e.key==='Tab'){ var f=[].filter.call(dlg.querySelectorAll('button,a[href],input,textarea,summary'),function(x){ return !x.disabled&&x.getClientRects().length; }), a=f[0], z=f[f.length-1], at=document.activeElement;
      if(!dlg.contains(at)){ e.preventDefault(); a.focus(); } else if(e.shiftKey&&at===a){ e.preventDefault(); z.focus(); } else if(!e.shiftKey&&at===z){ e.preventDefault(); a.focus(); } } });

  // What another tab saves shows here too.
  window.addEventListener('storage',function(e){
    if(e.key==='cbFollowupContacts'){ mine=load(e.key,{}); if(cur&&!dlg.hidden) relist(undefined,true); }
    if(e.key==='cbFollowupSent'){ sent=load(e.key,{}); T.rows.forEach(paintSent); renderCards(); [].forEach.call(document.querySelectorAll('#fuLetters .fu-letter'),function(w){ w.repaint(); }); } });
  // Printing with the panel open prints the letters, as text that can run over several pages (a
  // text box can't).
  window.addEventListener('beforeprint',function(){ if(!dlg.hidden) [].forEach.call(dlg.querySelectorAll('.fu-letter'),function(w){
      var d=document.createElement('div'); d.className='fu-print'; d.innerHTML='<p><b>'+esc(w.querySelector('.fu-subj').value)+'</b></p>'+
        w.querySelector('.fu-body').value.split(/\n{2,}/).map(function(p){ return '<p>'+esc(p)+'</p>'; }).join(''); w.appendChild(d); }); });
  window.addEventListener('afterprint',function(){ [].forEach.call(dlg.querySelectorAll('.fu-print'),function(d){ d.remove(); }); });

  window.cbOnRow=paintSent; T.rows.forEach(paintSent);
  var fu0=new URLSearchParams(window.cbInitialSearch||'').get('fu');
  if(fu0==='unsent'||fu0==='sent'){ window.cbRowFilter=fu0==='sent'?isSent:unsent; T.apply(); }
  else { renderCards(); syncSel(); }
})();
