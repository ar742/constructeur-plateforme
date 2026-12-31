/* notions.js — page « Programme par notion » : pour chaque chapitre et chaque notion, un bouton par type de ressource. */
(function(){
  var p=C.params(),f=C.fil(p.f)?p.f:SITE.filieres[0].id,d=p.d,E=C.esc;
  function doms(){return SITE.domaines.map(function(x){return x.id;}).filter(function(x){return C.chapitres(f,x).length;});}
  function lien(x,fonds){return '<a href="'+E(x[1])+'" target="_blank" rel="noopener"'+(x[3]?' title="'+E(x[3])+'"':'')+'><span>'+E(x[0])+'</span>'+(x[2]&&!fonds?'<span class="src-ext">'+E(x[2])+'</span>':'')+'</a>';}
  function bouton(type,liste){
    if(!liste||!liste.length)return '';
    /* plusieurs documents d'un même site : repliés sous son nom */
    var par={},ordre=[];liste.forEach(function(x){var k=x[2]||'';if(!par[k]){par[k]=[];ordre.push(k);}par[k].push(x);});
    var corps=ordre.map(function(k){var L=par[k];if(!k||L.length<2||ordre.length<2)return L.map(function(x){return lien(x);}).join('');
      return '<div class="menu-fonds"><button type="button" class="menu-fonds-t" aria-expanded="false"><span class="car">▸</span>'+E(k)+'<span class="cat-n">('+L.length+')</span></button><div class="menu-fonds-l">'+L.map(function(x){return lien(x,true);}).join('')+'</div></div>';}).join('');
    return '<div class="lnkgroup" style="--c:var(--'+type.couleur+')"><button type="button" class="lnk" aria-haspopup="true" aria-expanded="false"><span class="lg">'+E(type.nom)+'</span><span class="ct">'+E(type.court||type.nom)+'</span> <span class="cat-n">('+liste.length+')</span> <span class="car">▾</span></button>'+
      '<div class="menu"><div class="menu-head">'+E(type.nom)+'</div>'+corps+'</div></div>';}
  function boutons(id){var R=window.RES&&RES[id];return R?SITE.types.map(function(t){return bouton(t,R[t.id]);}).join(''):'';}
  function rendre(){
    var L=doms();if(L.indexOf(d)<0)d=L[0];
    C.poserDomaines(C.id('domaine'),L,d,function(x){d=x;C.fermerVolet();C.url({f:f,d:d});rendre();});
    C.id('domField').hidden=L.length<2;
    var ch=C.chapitres(f,d),nn=0,partie='',h='';
    ch.forEach(function(c){nn+=c.no.length;
      if(c.p&&c.p!==partie){partie=c.p;h+='<div class="partie-band">'+E(c.p)+'</div>';}
      var tete=boutons(c.i);
      h+='<section class="chapter" data-ck="'+E(c.i)+'"><div class="chapter-head"><span class="chapter-num">'+E(c.n)+'</span><h2 class="chapter-title">'+E(c.t)+'</h2></div>'+
        (tete?'<div class="notion notion-chap"><span class="notion-text">Tout le chapitre</span><span class="notion-links">'+tete+'</span></div>':'')+
        c.no.map(function(n){return '<div class="notion"><span class="notion-text">'+E(n[1])+'</span><span class="notion-links">'+(boutons(n[0])||'')+'</span></div>';}).join('')+'</section>';});
    C.id('content').innerHTML=h||'<div class="placeholder">Aucune notion pour ce choix.</div>';
    C.id('countPill').textContent=C.plur(ch.length,'chapitre','chapitres')+(nn?' · '+C.plur(nn,'notion','notions'):'');
    var pr=PROG[C.cle(f,d)]&&PROG[C.cle(f,d)].off,po=C.id('progOff');po.hidden=!pr;if(pr){po.href=pr.u;po.title=pr.t||'Programme officiel';}
    var va=C.id('versAnnales');if(va)va.href='annales.html?f='+encodeURIComponent(f)+'&d='+encodeURIComponent(d);
    var pc=C.id('versChapitres');if(pc)pc.href='chapitres/index.html#a-'+f+'-'+d;
    [['btnEcrits','ecrits'],['btnOraux','oraux']].forEach(function(x){var b=C.id(x[0]);b.hidden=!C.aAnalyse(f,d,x[1]);b.onclick=function(){C.ouvrirVolet(C.analyseHtml(f,d,x[1]),b);};});
    C.hautFixe();}
  C.poserFilieres(C.id('filiere'),f,function(x){f=x;C.fermerVolet();C.url({f:f,d:d});rendre();});
  rendre();
  /* menus : un seul ouvert à la fois, fermé par un clic ailleurs ou Échap */
  function fermer(sauf){document.querySelectorAll('.lnkgroup.open').forEach(function(g){if(g!==sauf){g.classList.remove('open');g.querySelector('button').setAttribute('aria-expanded','false');}});}
  document.addEventListener('click',function(ev){var t=ev.target.closest('.menu-fonds-t');if(t){t.setAttribute('aria-expanded',t.parentNode.classList.toggle('ouvert'));return;}var b=ev.target.closest('.lnkgroup>button');if(!b){if(!ev.target.closest('.menu'))fermer();return;}
    var g=b.parentNode;fermer(g);g.classList.toggle('open');b.setAttribute('aria-expanded',g.classList.contains('open'));
    /* le menu reste dans l'écran */
    var m=g.querySelector('.menu');m.style.transform='';if(g.classList.contains('open')){var r=m.getBoundingClientRect(),w=document.documentElement.getBoundingClientRect().right;if(r.right>w-6)m.style.transform='translateX('+(w-6-r.right)+'px)';else if(r.left<6)m.style.transform='translateX('+(6-r.left)+'px)';}});
  document.addEventListener('keydown',function(e){if(e.key==='Escape')fermer();});
  window.addEventListener('popstate',function(ev){if(window.DOCUMENTS&&DOCUMENTS.etape(ev))return;   /* « Précédent » a refermé un document (volet.js) */
    var q=C.params();if(C.fil(q.f))f=q.f;d=q.d||d;C.id('filiere').value=f;rendre();});
  document.documentElement.classList.add('pret');
  if(p.c){var el=document.querySelector('.chapter[data-ck="'+String(p.c).replace(/"/g,'')+'"]');setTimeout(function(){C.eclairer(el);},60);}
})();
