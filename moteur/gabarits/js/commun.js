/* commun.js — fonctions partagées par « Programme par notion » (notions.js) et « Annales » (annales.js).
   Les données viennent de donnees/*.js, engendrées par le moteur : SITE, PROG, RES, EP, CC, ANA, VOL. */
(function(){
  var C=window.C={};
  C.esc=function(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');};
  C.norm=function(s){return String(s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[^a-z0-9]+/g,' ').trim();};
  C.id=function(x){return document.getElementById(x);};
  C.cle=function(f,d){return f+'|'+d;};
  C.fil=function(id){return SITE.filieres.filter(function(x){return x.id===id;})[0];};
  C.dom=function(id){return SITE.domaines.filter(function(x){return x.id===id;})[0];};
  C.bq=function(id){return SITE.banques.filter(function(x){return x.id===id;})[0]||{id:id,nom:id,couleur:'gris'};};
  C.chapitres=function(f,d){var p=window.PROG&&PROG[C.cle(f,d)];return p?p.ch:[];};
  /* filières dont les notions comptent aussi pour les épreuves de f (1re année pour une épreuve de 2e année) */
  C.filAvecInclus=function(f){var o=C.fil(f);return [f].concat(o&&o.inclut||[]);};
  C.epreuve=function(i){if(!C._ep){C._ep={};(window.EP||[]).forEach(function(e){C._ep[e.i]=e;});}return C._ep[i];};
  C.chapitre=function(id){if(!C._ch){C._ch={};Object.keys(window.PROG||{}).forEach(function(k){PROG[k].ch.forEach(function(c){C._ch[c.i]={c:c,k:k};});});}return C._ch[id];};
  C.params=function(){var o={};try{new URLSearchParams(location.search).forEach(function(v,k){o[k]=v;});}catch(e){}return o;};
  C.url=function(o,remplacer){var q=Object.keys(o).filter(function(k){return o[k];}).map(function(k){return k+'='+encodeURIComponent(o[k]);}).join('&');
    try{history[remplacer?'replaceState':'pushState'](null,'','?'+q);}catch(e){}};   /* page ouverte en fichier local : l'adresse ne change pas */
  /* Sélecteurs communs : filière (liste), domaine (boutons) */
  C.poserFilieres=function(sel,courant,chg){
    sel.innerHTML=SITE.filieres.map(function(f){return '<option value="'+C.esc(f.id)+'">'+C.esc(f.nom)+'</option>';}).join('');
    sel.value=courant;sel.onchange=function(){chg(sel.value);};
    if(SITE.filieres.length<2)sel.parentNode.hidden=true;};
  C.poserDomaines=function(seg,doms,courant,chg){
    seg.innerHTML=doms.map(function(id){var d=C.dom(id);return '<button type="button" class="seg-btn'+(id===courant?' on':'')+'" data-d="'+C.esc(id)+'" aria-pressed="'+(id===courant)+'" title="'+C.esc(d.nom)+'"><span class="lg">'+C.esc(d.nom)+'</span><span class="moy">'+C.esc(d.moyen||d.nom)+'</span><span class="ct">'+C.esc(d.court||d.moyen||d.nom)+'</span></button>';}).join('');
    var dense=doms.length>8;seg.classList.toggle('dense',dense);
    seg.style.gridTemplateColumns=dense?'repeat(auto-fill,minmax(10.5rem,1fr))':'repeat('+(doms.length>4?3:(doms.length===1?1:2))+',1fr)';
    seg.onclick=function(ev){var b=ev.target.closest('button[data-d]');if(b)chg(b.getAttribute('data-d'));};};
  C.plur=function(n,un,des){return n+' '+(n>1?des:un);};
  /* Bandeau d'usage, masquable */
  var av=C.id('avertUsage');
  if(av){var m=false;try{m=localStorage.getItem('avertUsageMasque')==='1';}catch(e){}if(!m)av.hidden=false;
    av.querySelector('button').onclick=function(){av.hidden=true;try{localStorage.setItem('avertUsageMasque','1');}catch(e){}};}
  /* Hauteur des barres collantes : les liens vers une ligne s'arrêtent dessous */
  C.hautFixe=function(){var h=0,sb=document.querySelector('.selector-bar');
    if(sb)sb.style.position=sb.offsetHeight>window.innerHeight*.3?'static':'';      /* barre trop haute (beaucoup de matières) : elle défile avec la page */
    ['nav','.selector-bar'].forEach(function(s){var e=document.querySelector(s);if(e&&getComputedStyle(e).position==='sticky')h+=e.offsetHeight;});
    document.documentElement.style.setProperty('--haut-fixe',(h+14)+'px');
    var n=document.querySelector('nav'),b=document.querySelector('.selector-bar');
    if(n&&b&&getComputedStyle(n).position==='sticky')b.style.top=n.offsetHeight+'px';else if(b)b.style.top='';};
  window.addEventListener('resize',C.hautFixe);
  C.eclairer=function(el){if(!el)return;C.hautFixe();el.scrollIntoView({block:'start'});el.classList.add('hl');setTimeout(function(){el.classList.remove('hl');},3200);};

  /* ── Volet d'analyse (écrits ou oraux), commun aux deux pages ─────────── */
  var v=C.id('volet'),decl=null;
  C.fermerVolet=function(){if(v)v.hidden=true;if(decl){decl.setAttribute('aria-expanded','false');decl=null;}};
  C.ouvrirVolet=function(html,bouton){if(!v)return;if(decl===bouton&&!v.hidden){C.fermerVolet();return;}C.fermerVolet();
    v.innerHTML='<button type="button" class="es-x" aria-label="Fermer">×</button>'+html;v.hidden=false;v.scrollTop=0;decl=bouton||null;
    if(decl)decl.setAttribute('aria-expanded','true');v.querySelector('.es-x').onclick=C.fermerVolet;};
  document.addEventListener('keydown',function(e){if(e.key==='Escape')C.fermerVolet();});
  C.barres=function(L){return L.map(function(x){return '<div class="es-l"><span>'+x[0]+'</span><span class="es-b"><i style="width:'+Math.max(2,Math.round(x[1]))+'%"></i></span><span>'+x[2]+'</span></div>';}).join('');};
  /* Statistiques calculées sur les épreuves servies + conseils écrits (analyses/*.json) */
  C.analyseHtml=function(f,d,vue){
    var A=window.ANA&&ANA[C.cle(f,d)+'|'+vue]||{},eps=(window.EP||[]).filter(function(e){return e.v===(vue==='oraux'?'o':'e')&&C.concerne(e,f,d);});
    var F=C.fil(f),D=C.dom(d),n=eps.length,ids={};eps.forEach(function(e){ids[e.i]=1;});
    var W=SITE.ecrits||'Écrits',rap=eps.some(function(e){return e.doc.some(function(x){return x[0]==='rapport';});});
    var h='<h2>'+(vue==='oraux'?'Synthèse des oraux':'Analyse des épreuves'+(W==='Écrits'?' écrites':''))+' — <em>'+C.esc(F.court||F.nom)+' · '+C.esc(D.nom)+'</em></h2>';
    var ans=eps.map(function(e){return e.a;}).sort();
    h+='<p class="es-n">'+C.plur(n,'épreuve recensée','épreuves recensées')+(n?', '+(ans[0]===ans[n-1]?ans[0]:ans[0]+'-'+ans[n-1]):'')+'. Conseils rédigés par une IA d’après les énoncés'+(rap?' et les rapports du jury':'')+' ; non officiels.</p>';
    if(A.texte)h+='<p>'+A.texte+'</p>';
    if(n){var pb={};eps.forEach(function(e){(pb[e.b]=pb[e.b]||[]).push(e);});
      h+='<h3>Par '+C.esc((SITE.banque||'Banque').toLowerCase())+'</h3><table class="es-t"><thead><tr><th>'+C.esc(SITE.banque||'Banque')+'</th><th>Épreuves</th><th>Sessions</th><th>Corrigés</th>'+(rap?'<th>Rapports</th>':'')+'</tr></thead><tbody>'+
        Object.keys(pb).map(function(b){var L=pb[b],y=L.map(function(e){return e.a;}).sort();function nb(k){return L.filter(function(e){return e.doc.some(function(x){return x[0]===k;});}).length;}
          return '<tr><td>'+C.esc(C.bq(b).nom)+(A.banques&&A.banques[b]?'<br><span class="es-n">'+A.banques[b]+'</span>':'')+'</td><td>'+L.length+'</td><td>'+(y[0]===y[y.length-1]?y[0]:y[0]+'-'+y[y.length-1])+'</td><td>'+nb('corrige')+'</td>'+(rap?'<td>'+nb('rapport')+'</td>':'')+'</tr>';}).join('')+'</tbody></table>';
      var ch=[],vues={};C.filAvecInclus(f).forEach(function(ff){C.chapitres(ff,d).forEach(function(c){var s={};C.concordances(c).forEach(function(x){if(ids[x.e])s[x.e]=vues[x.e]=1;});var k=Object.keys(s).length;if(k)ch.push([c,k]);});});
      ch.sort(function(a,b){return b[1]-a[1];});
      var m=Object.keys(vues).length;
      if(ch.length)h+='<h3>Chapitres les plus présents</h3><p class="es-n">Part des '+m+' épreuves rattachées à un chapitre.</p>'+C.barres(ch.slice(0,12).map(function(x){return ['<a href="chapitres/'+x[0].u+'">'+C.esc(x[0].n+'. '+x[0].t)+'</a>',100*x[1]/m,Math.round(100*x[1]/m)+' %'];}));}
    function liste(t,L){if(!L||!L.length)return '';return '<h3>'+t+'</h3><ul>'+L.map(function(x){var ep=(x.epreuves||[]).map(function(i){var e=C.epreuve(i);return e?'<a href="annales.html?f='+f+'&d='+d+'&v='+(e.v==='o'?'oraux':'annee')+'&e='+encodeURIComponent(i)+'">'+C.esc(C.bq(e.b).nom+' '+e.a)+'</a>':'';}).filter(Boolean).join(', ');
      return '<li>'+(x.titre?'<b>'+x.titre+'</b> — ':'')+x.texte+(ep?' <span class="es-n">('+ep+')</span>':'')+'</li>';}).join('')+'</ul>';}
    h+=liste('Conseils',A.conseils)+liste(rap?'Erreurs relevées par les jurys':'Erreurs à éviter',A.erreurs);
    return h;};
  C.aAnalyse=function(f,d,vue){var A=window.ANA&&ANA[C.cle(f,d)+'|'+vue];return !!A;};
  C.concerne=function(e,f,d){return (e.f==='*'||e.f.indexOf(f)>=0)&&(e.d==='*'||e.d.indexOf(d)>=0);};
  /* concordances d'un chapitre : liste de {e: épreuve, t: thème, n: notion ou ''} */
  C.concordances=function(c){return (window.CC&&CC[c.i]||[]).map(function(x){return {e:x[0],t:x[1],n:x[2]||''};});};
  document.addEventListener('DOMContentLoaded',C.hautFixe);
})();
