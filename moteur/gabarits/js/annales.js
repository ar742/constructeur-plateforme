/* annales.js — page « Annales » : vues « Écrits — corrigés », « Écrits — par notion », « Oraux — rapports ». */
(function(){
  var E=C.esc,p=C.params(),f=C.fil(p.f)?p.f:null,d=p.d,v=p.v||'annee',retour=null,voletsVus={};
  var selF=C.id('filiere'),selB=C.id('banque'),inQ=C.id('recherche'),cont=C.id('content');
  var W=SITE.ecrits||'Écrits',WE=W==='Écrits';   /* textes.vue_ecrits : « Écrits », ou « Épreuves » quand elles sont aussi pratiques */
  var MODES=[['annee',W+' — corrigés','Corrigés'],['chap',W+' — par notion','Notions'],['oraux','Oraux — rapports','Oraux']];
  var filieres=SITE.filieres.filter(function(x){return (window.EP||[]).some(function(e){return e.f==='*'||e.f.indexOf(x.id)>=0;});});
  if(!filieres.length)filieres=SITE.filieres;
  if(!f||!filieres.some(function(x){return x.id===f;}))f=(filieres.filter(function(x){return x.id===SITE.defaut;})[0]||filieres[0]).id;
  function doms(){var L=SITE.domaines.map(function(x){return x.id;}).filter(function(x){return (window.EP||[]).some(function(e){return C.concerne(e,f,x);});});return L.length?L:SITE.domaines.map(function(x){return x.id;});}
  function epreuves(vue){return (window.EP||[]).filter(function(e){return e.v===vue&&C.concerne(e,f,d);});}
  function modes(){return MODES.filter(function(m){return m[0]==='annee'||(m[0]==='chap'&&SITE.vueNotion)||(m[0]==='oraux'&&epreuves('o').length);});}
  function q(t){var s=C.norm(inQ.value);if(!s)return true;var n=C.norm(t);return s.split(' ').every(function(x){return n.indexOf(x)>=0;});}
  function bOk(e){return !selB.value||e.b===selB.value;}

  /* ── boutons d'une ligne ── */
  var ORDRE=['enonce','rapport','methode','corrige','video','info','autre'],NOM={enonce:'Énoncé',rapport:'Rapport',methode:'Méthodes',corrige:'Corrigé',video:'▶ Vidéo',info:'Infos',autre:'Document'};
  function lien(x,texte){var cl='lnk n-'+x[0];
    if(!x[2])return '<span class="lnk lnk-off" title="Document qui n’est plus en ligne">'+E(texte)+'</span>';
    return '<a class="'+cl+'" href="'+E(x[2])+'" target="_blank" rel="noopener"'+(x[3]?' title="'+E(x[3])+'"':'')+'>'+E(texte)+'</a>';}
  function boutons(e){
    return ORDRE.map(function(k){var L=e.doc.filter(function(x){return x[0]===k;});if(!L.length)return '';
      if(k==='video'&&L.length>1)return '<details class="vidmenu"><summary class="lnk n-video">▶ Vidéos ('+L.length+')</summary><div class="vidmenu-list">'+L.map(function(x){return '<a href="'+E(x[2])+'" target="_blank" rel="noopener">'+E(x[1]||x[3]||'Vidéo')+'</a>';}).join('')+'</div></details>';
      return L.map(function(x,i){var t=x[1]||(k==='corrige'&&L.length>1?'Cor.'+(i+1):NOM[k]+(L.length>1&&k!=='corrige'?' '+(i+1):''));return lien(x,t);}).join('');}).join('');}
  function ligne(e){
    var vo=window.VOL&&VOL[e.i],t=E(C.bq(e.b).nom)+(e.e?' · '+E(e.e):'');
    return '<div class="chapter'+(e.v==='o'?' oral':'')+'" data-ep="'+E(e.i)+'" data-nom="'+E(C.bq(e.b).nom+' '+e.a+(e.e?' · '+e.e:''))+'"><div class="row has"><span class="chap-num">'+E(e.a)+'</span>'+
      (vo?'<span class="chap-title a-volet" role="button" tabindex="0" aria-expanded="false" title="Présentation de l’épreuve">'+t+'</span>':'<span class="chap-title"'+(e.s?' title="'+E(e.s)+'"':'')+'>'+t+'</span>')+
      '<span class="ann-links">'+boutons(e)+'</span></div></div>';}
  function parAnnee(L){var h='',a='';L.forEach(function(e){if(e.a!==a){a=e.a;h+='<div class="year-band">'+E(a)+'</div>';}h+=ligne(e);});return h;}
  /* épreuves valables pour toutes les matières : repliées à part quand elles noieraient celles de la matière choisie */
  function listes(L){
    var G=L.filter(function(e){return e.d==='*';}),P=L.filter(function(e){return e.d!=='*';});
    if(G.length<=20)return parAnnee(L);
    var ouvert=!P.length||selB.value||inQ.value.trim();
    return parAnnee(P)+'<details class="communes"'+(ouvert?' open':'')+'><summary>Épreuves et rapports communs à toutes les matières ('+G.length+')</summary>'+parAnnee(G)+'</details>';}
  function nomFD(){var F=C.fil(f);return (SITE.filieres.length>1?(F.court||F.nom)+' · ':'')+C.dom(d).nom;}
  function btnAna(vue){return C.aAnalyse(f,d,vue)?'<button type="button" class="esyn-btn" data-ana="'+vue+'" aria-expanded="false">'+(vue==='oraux'?'Synthèse<small>des oraux</small>':'Analyse<small>des épreuves</small>')+'</button>':'';}
  function legende(L){var N={enonce:'énoncé',corrige:'corrigé',rapport:'rapport',methode:'méthodes',video:'vidéo',info:'informations'},vus={};L.forEach(function(e){e.doc.forEach(function(x){vus[x[0]]=1;});});
    var K=ORDRE.filter(function(k){return vus[k]&&N[k];}),s='<span class="vf-legende">↗ nouvel onglet</span>';return K.length>1?'<div class="legend">Couleur des boutons = nature du document : '+K.map(function(k){return '<span class="pas n-'+k+'">'+N[k]+'</span>';}).join('')+s+'</div>':s;}

  /* ── vues ── */
  function vueAnnee(vue){
    var tous=epreuves(vue==='oraux'?'o':'e'),L=tous.filter(function(e){return bOk(e)&&q(C.bq(e.b).nom+' '+e.a+' '+e.e+' '+(e.s||''));});
    C.id('countPill').textContent=vue==='oraux'?C.plur(L.reduce(function(s,e){return s+e.doc.length;},0),'document','documents'):C.plur(L.length,'épreuve','épreuves');
    var ana=btnAna(vue==='oraux'?'oraux':'ecrits');
    var t=vue==='oraux'?'Oraux — rapports — ':(WE?'Épreuves écrites':W)+' — ',s=vue==='oraux'?'Une ligne par épreuve d’oral, années décroissantes ; libellé entier au survol.':WE?'Une ligne par épreuve d’écrit des différentes banques, années décroissantes.':'Une ligne par épreuve, années décroissantes.';
    var vol=vue!=='oraux'&&window.VOL&&L.some(function(e){return VOL[e.i];});
    cont.innerHTML=legende(L)+'<div class="ens-panel'+(ana?' a-esyn':'')+'">'+ana+'<h3>'+t+E(nomFD())+'</h3><p class="ens-sub">'+s+'</p>'+(vol||ana?'<p class="ia-fil">'+(vol?'Volets des épreuves (clic sur un libellé) et analyse':'Analyse')+'&nbsp;: rédigés par une IA — non officiels.</p>':'')+'</div>'+(listes(L)||'<div class="placeholder">'+(tous.length?'Aucune épreuve ne correspond à la recherche.':'Aucune épreuve recensée pour ce choix.')+'</div>');}
  function boutonAnn(x){var e=C.epreuve(x.e);if(!e)return '';var b=C.bq(e.b);
    return '<a class="lnk lnk-ann" style="--c:var(--bq-'+E(b.couleur||'gris')+')" href="annales.html?f='+E(f)+'&amp;d='+E(d)+'&amp;v=annee&amp;e='+E(encodeURIComponent(e.i))+'" data-va="'+E(e.i)+'" title="'+E(b.nom+' '+e.a+(e.e?' · '+e.e:'')+(x.t?' — '+x.t:''))+'">'+E((b.court||b.nom)+' '+e.a)+(e.e?' <span class="ep">· '+E(e.e)+'</span>':'')+'</a>';}
  function vueChap(){
    var bqs={},nb=0,avec=0,h='',multi=C.filAvecInclus(f).length>1;
    C.filAvecInclus(f).forEach(function(ff){
      var corps='',partie='';
      C.chapitres(ff,d).forEach(function(c){
        var L=C.concordances(c).filter(function(x){var e=C.epreuve(x.e);return e&&C.concerne(e,f,d)&&bOk(e)&&(q(c.t)||q(C.bq(e.b).nom+' '+e.a+' '+e.e+' '+x.t));});
        if(inQ.value&&!L.length&&!q(c.t+' '+c.no.map(function(n){return n[1];}).join(' ')))return;
        L.sort(function(a,b){return String(C.epreuve(b.e).a).localeCompare(String(C.epreuve(a.e).a));});
        nb++;if(L.length)avec++;L.forEach(function(x){bqs[C.epreuve(x.e).b]=1;});
        var directs=L.filter(function(x){return !x.n;}),g=c.no.map(function(n){return [n[1],L.filter(function(x){return x.n===n[0];})];}).filter(function(x){return x[1].length;});
        if(c.p&&c.p!==partie){partie=c.p;corps+='<div class="partie-band">'+E(c.p)+'</div>';}
        corps+='<div class="chapter" data-ck="'+E(c.i)+'"><div class="row'+(L.length?' has':'')+'"><span class="chap-num">'+E(c.n)+'</span><span class="chap-title">'+E(c.t)+'</span><span class="ann-links">'+
          (L.length?'':'<span class="none-tag">aucune annale identifiée</span>')+
          '<a class="lnk n-fiche" href="notions.html?f='+E(ff)+'&amp;d='+E(d)+'&amp;c='+E(encodeURIComponent(c.i))+'" title="Cours et ressources de la notion">Fiche</a></span></div>'+
          (directs.length?'<div class="souspartie">'+(g.length?'<span class="sp-titre">Ensemble du chapitre <span class="sp-nb">('+directs.length+')</span></span>':'')+'<span class="ann-links">'+directs.map(boutonAnn).join('')+'</span></div>':'')+
          g.map(function(x){return '<div class="souspartie"><span class="sp-titre">'+E(x[0])+' <span class="sp-nb">('+x[1].length+')</span></span><span class="ann-links">'+x[1].map(boutonAnn).join('')+'</span></div>';}).join('')+'</div>';});
      if(corps)h+=(multi?'<div class="year-band">'+E(C.fil(ff).nom)+'</div>':'')+corps;});
    C.id('countPill').textContent=C.plur(nb,'chapitre','chapitres')+' · '+avec+' avec annales';
    var ana=btnAna('ecrits');
    cont.innerHTML='<div class="note'+(ana?' a-esyn':'')+'">'+ana+'<strong class="sn-titre">Notions — '+W+' — '+E(nomFD())+'</strong>Notions du programme et épreuves rattachées'+(WE?' des différentes banques':'')+'. '+E(SITE.conc)+' ; une erreur reste possible. Libellé entier au survol.</div>'+
      '<div class="legend"><span><span class="dot" style="--c:var(--green)"></span> Sujet concordant</span><span><span class="dot" style="--c:var(--border)"></span> Aucune annale identifiée</span></div>'+(Object.keys(bqs).length>1?'<div class="legend"><span>Couleur des boutons = '+E((SITE.banque||'Banque').toLowerCase())+' :</span>'+Object.keys(bqs).map(function(b){return '<span class="pas" style="--c:var(--bq-'+E(C.bq(b).couleur||'gris')+')">'+E(C.bq(b).court||C.bq(b).nom)+'</span>';}).join('')+'</div>':'')+(h||'<div class="placeholder">Aucune notion ne correspond à la recherche.</div>');}

  /* ── barre de sélection et rendu ── */
  function adresse(rempl){C.url({f:f,d:d,v:v},rempl);}
  function poserModes(){
    var M=modes();if(!M.some(function(m){return m[0]===v;}))v='annee';
    var seg=C.id('affichage');
    seg.innerHTML=M.map(function(m){return '<button type="button" class="seg-btn'+(m[0]===v?' on':'')+'" data-v="'+m[0]+'" aria-pressed="'+(m[0]===v)+'" title="'+m[1]+'"><span class="lg">'+m[1]+'</span><span class="ct">'+m[2]+'</span></button>';}).join('')+
      (retour?'<button type="button" class="seg-btn seg-retour" data-v="!retour" title="Revenir à la ligne de départ"><span class="lg">↩ Retour</span><span class="ct">↩</span></button>':'');
    seg.style.gridTemplateColumns='repeat('+(M.length===1&&!retour?1:2)+',1fr)';
    C.id('affField').hidden=M.length<2;
    seg.onclick=function(ev){var b=ev.target.closest('button[data-v]');if(!b)return;var m=b.getAttribute('data-v');if(m==='!retour'){revenir();return;}if(m===v)return;retour=null;v=m;adresse();rendre();};}
  function poserBanques(){var cur=selB.value,ids={};(window.EP||[]).forEach(function(e){if(C.concerne(e,f,d)&&e.v===(v==='oraux'?'o':'e'))ids[e.b]=1;});
    selB.innerHTML='<option value="">'+(SITE.banque&&SITE.banque!=='Banque'?'Tout':'Toutes les banques')+'</option>'+SITE.banques.filter(function(b){return ids[b.id];}).map(function(b){return '<option value="'+E(b.id)+'">'+E(b.nom)+'</option>';}).join('');selB.value=ids[cur]?cur:'';}
  function rendre(){
    var L=doms();if(L.indexOf(d)<0)d=L.filter(function(x){return (window.EP||[]).some(function(e){return e.d!=='*'&&C.concerne(e,f,x);});})[0]||L[0];C.fermerVolet();
    C.poserDomaines(C.id('domaine'),L,d,function(x){d=x;retour=null;adresse();rendre();});C.id('domField').hidden=L.length<2;
    poserModes();poserBanques();
    if(v==='chap')vueChap();else vueAnnee(v);
    var pr=window.PROG&&PROG[C.cle(f,d)]&&PROG[C.cle(f,d)].off,po=C.id('progOff');po.hidden=!pr||v!=='chap';if(pr){po.href=pr.u;po.title=pr.t||'Programme officiel';}
    C.id('versNotions').href='notions.html?f='+encodeURIComponent(f)+'&d='+encodeURIComponent(d);
    var pa=C.id('versEpreuves');if(pa)pa.href='epreuves/index.html#a-'+f;
    C.hautFixe();}
  function allerEpreuve(i){var e=C.epreuve(i);if(!e)return;v=e.v==='o'?'oraux':'annee';
    if(e.f!=='*'&&e.f.indexOf(f)<0)f=e.f[0];if(e.d!=='*'&&e.d.indexOf(d)<0)d=e.d[0];
    selF.value=f;selB.value='';inQ.value='';adresse(true);rendre();
    var el=[].filter.call(document.querySelectorAll('.chapter[data-ep]'),function(x){return x.getAttribute('data-ep')===i;})[0],dt=el&&el.closest('details.communes');if(dt)dt.open=true;C.eclairer(el);}
  function revenir(){if(!retour)return;var r=retour;retour=null;f=r.f;d=r.d;v=r.v;selF.value=f;adresse();rendre();window.scrollTo(0,r.y);}

  /* ── évènements ── */
  C.poserFilieres(selF,f,function(x){f=x;retour=null;adresse();rendre();});
  Array.prototype.slice.call(selF.options).forEach(function(o){if(!filieres.some(function(x){return x.id===o.value;}))o.remove();});
  if(filieres.length<2)selF.parentNode.hidden=true;selF.value=f;
  selB.onchange=rendreContenu;inQ.oninput=rendreContenu;
  C.id('effacer').onclick=function(){selB.value='';inQ.value='';rendreContenu();};
  function rendreContenu(){if(v==='chap')vueChap();else vueAnnee(v);}
  cont.addEventListener('click',function(ev){
    var a=ev.target.closest('a[data-va]');
    if(a&&!ev.ctrlKey&&!ev.metaKey&&!ev.shiftKey&&ev.button===0){ev.preventDefault();var r={f:f,d:d,v:v,y:window.scrollY};retour=r;allerEpreuve(a.getAttribute('data-va'));return;}
    var b=ev.target.closest('button[data-ana]');if(b){C.ouvrirVolet(C.analyseHtml(f,d,b.getAttribute('data-ana')),b);return;}
    var t=ev.target.closest('.a-volet');if(t)basculer(t);});
  cont.addEventListener('keydown',function(ev){var t=ev.target.closest&&ev.target.closest('.a-volet');if(t&&(ev.key==='Enter'||ev.key===' ')){ev.preventDefault();basculer(t);}});
  document.addEventListener('click',function(ev){document.querySelectorAll('details.vidmenu[open]').forEach(function(x){if(!x.contains(ev.target))x.open=false;});});
  /* volet d'une épreuve : sujet, notions, difficultés, préparation, résolution */
  function basculer(t){
    var ch=t.closest('.chapter'),z=ch.querySelector('.ep-volet'),i=ch.getAttribute('data-ep');
    if(z){var o=z.hidden;z.hidden=!o;t.setAttribute('aria-expanded',o);return;}
    var x=VOL[i],e=C.epreuve(i),nots=[];
    C.filAvecInclus(f).forEach(function(ff){C.chapitres(ff,d).forEach(function(c){if(C.concordances(c).some(function(k){return k.e===i;}))nots.push('<a href="notions.html?f='+E(ff)+'&d='+E(d)+'&c='+E(encodeURIComponent(c.i))+'">'+E(c.t)+'</a>');});});
    function l(n,s){return s?'<p><b>'+n+'</b><span>'+s+'</span></p>':'';}
    z=document.createElement('div');z.className='ep-volet';
    z.innerHTML=l('Sujet',x.sujet)+l('Notions',nots.join(' · ')+(x.notions?(nots.length?'<br>':'')+x.notions:''))+l('Difficultés',x.difficultes)+l('Préparation',x.preparation)+l('Résolution',x.resolution);
    ch.appendChild(z);t.setAttribute('aria-expanded','true');}
  window.addEventListener('popstate',function(ev){if(window.DOCUMENTS&&DOCUMENTS.etape(ev))return;   /* « Précédent » a refermé un document (volet.js) */
    var q2=C.params();if(C.fil(q2.f))f=q2.f;d=q2.d||d;v=q2.v||'annee';retour=null;selF.value=f;rendre();});

  rendre();
  document.documentElement.classList.add('pret');
  if(p.e)setTimeout(function(){allerEpreuve(p.e);},60);
  else if(p.c)setTimeout(function(){C.eclairer(document.querySelector('.chapter[data-ck="'+String(p.c).replace(/"/g,'')+'"]'));},60);
  if(p.q){inQ.value=p.q;rendreContenu();}
})();
