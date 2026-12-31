/* volet.js — les documents à côté de la page (ordinateur, tablette tenue en largeur).

   Un clic sur un document l'ouvre à droite ; le site reste à gauche, à la même ligne. Le document suivant prend sa place. Sur un écran large, le premier
   demeure et le second seul est remplacé ; « Garder » permet d'en ajouter un troisième, le site se repliant s'il le faut. Trois documents au plus, une
   seule vidéo, placée au-dessus d'un autre document. Annales : corrigé, rapport, méthodes ou vidéo s'ouvrent avec l'énoncé de leur épreuve.

   Téléphone, fenêtre étroite, site qui refuse cet affichage : nouvel onglet ; ces liens-là portent le signe « ↗ ». Une page ne peut pas savoir si un site
   refuse : donnees/affichage.js (AFF) le dit, d'après le contrôle des liens (moteur/lib/affichage.py). Aucun document n'est copié. */
(function(){
  var A=window.AFF||{},R=document.documentElement,UA=navigator.userAgent||'';
  var DOIGT=!!(window.matchMedia&&matchMedia('(pointer: coarse)').matches),TACT=navigator.maxTouchPoints>1;
  /* iPad et Android n'affichent pas un PDF entier dans une page. Un iPad se présente comme un Mac, une tablette Android souvent comme un ordinateur sous Linux. */
  var MOBILE=/iPad|iPhone|Android/.test(UA)||(TACT&&/Macintosh/.test(UA))||(TACT&&/Linux|X11/.test(UA)&&!/CrOS/.test(UA)&&(DOIGT||navigator.pdfViewerEnabled!==true));
  var CHROME=/Chrome\//.test(UA),OUTILS=/\bEdg\//.test(UA)?41:56;          /* hauteur de la barre du lecteur PDF, mesurée dans Chrome et dans Edge */
  var BARRE=DOIGT?54:46,FINE=34,BANDE=34,SITE=480,LU=583;                  /* nos barres ; la bande du site replié ; largeurs minimales du site et d'un document */
  var V=[],pile=[],tab=0,replie=false,choix=null,lien=null,depart=null;
  /* V : documents ouverts, dans l'ordre de l'écran ; pile : un groupe par clic, pour « Précédent » ; choix : site replié ou rendu à la main ; lien : dernier
     bouton cliqué ; depart : place de la page avant l'ouverture. v.vf = {a : bouton, h : son adresse, g : affichable(a), k : adresse de l'énoncé de son
     épreuve (la sienne, s'il n'en a pas), garde : « Garder »}. */

  function el(nom,classe,texte){var x=document.createElement(nom);if(classe)x.className=classe;if(texte)x.textContent=texte;return x;}
  function tous(s,z){return [].slice.call((z||document).querySelectorAll(s));}
  function somme(L){return L.reduce(function(s,x){return s+x;},0);}
  function plat(L){return [].concat.apply([],L);}
  function sans(P){return function(z){return P.indexOf(z)<0;};}
  function plein(q){return q.length;}
  function ici(){return location.pathname+location.search+location.hash;}
  function focaliser(v){v.querySelector('.vf-b').focus({preventScroll:true});}

  /* ── Quand, et quels liens ─────────────────────────────────────────── */
  function tablette(){                                                     /* 1 : iPad, Android ; 2 : Windows, ChromeOS ; 0 : ordinateur, téléphone, tablette debout */
    if(innerWidth<=innerHeight)return 0;
    if(MOBILE)return innerWidth>=900&&innerHeight>=380&&Math.min(screen.width,screen.height)>=560?1:0;
    return DOIGT&&/Windows NT|CrOS/.test(UA)&&navigator.pdfViewerEnabled===true&&innerWidth>=1000&&innerHeight>=480?2:0;}
  function place(){return !!V.length||!!tablette()||(!DOIGT&&innerWidth>=1075&&innerHeight>=480&&navigator.pdfViewerEnabled===true);}
  function parAdresse(L){var o={};(L||[]).forEach(function(u){try{o[new URL(u).href]=1;}catch(e){}});return o;}
  var OUI=parAdresse(A.oui),NON=parAdresse(A.non),PDF=parAdresse(A.pdf);   /* adresses qui font exception à la règle de leur site ; PDF sans « .pdf » dans leur adresse */
  /* → {t : 'p' PDF, 'v' vidéo, 'w' page web ; u : adresse à afficher ; lu : PDF lu par le navigateur}, ou null : nouvel onglet. */
  function affichable(a){
    var h=a.hostname,p=a.pathname||'',u=(a.href||'').split('#')[0],q,n,c,d,pdf;
    if(a.protocol!=='https:'||a.hasAttribute('download')||(A.onglet||[]).indexOf(h)>=0||/\.(zip|rar|7z|gz|docx?|od[tsp]|xlsx?|pptx?|csv)$/i.test(p))return null;
    if(/^(www\.|m\.)?youtube\.com$/.test(h)||h==='youtu.be'){
      q=new URLSearchParams(a.search);c=q.get('list');n=h==='youtu.be'?p.slice(1):p==='/watch'?q.get('v'):(/^\/(?:shorts|live)\/([\w-]+)/.exec(p)||[])[1];
      if(location.protocol==='file:'||(!n&&!(c&&p==='/playlist'))||(n&&(A.videos||[]).indexOf(n)>=0))return null;   /* YouTube refuse une page ouverte d'un double-clic */
      d=/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?$/.exec(q.get('t')||q.get('start')||'')||[];d=(+d[1]||0)*3600+(+d[2]||0)*60+(+d[3]||0);
      return {t:'v',u:'https://www.youtube-nocookie.com/embed/'+(n?encodeURIComponent(n)+'?rel=0'+(d?'&start='+d:''):'videoseries?list='+encodeURIComponent(c))};}
    if(h==='drive.google.com'){n=/^\/file\/d\/([\w-]+)/.exec(p);return n?{t:'p',u:'https://drive.google.com/file/d/'+n[1]+'/preview'}:null;}
    if(/^(www\.)?arxiv\.org$/.test(h)&&(n=/^\/(?:abs|pdf)\/((?:[a-z-]+(?:\.[A-Z]{2})?\/)?\d[\d.]+(?:v\d+)?)(?:\.pdf)?$/.exec(p)))   /* arXiv refuse ses pages de résumé, pas l'article */
      return {t:'p',u:'https://arxiv.org/pdf/'+n[1]+a.hash,lu:1};
    pdf=/\.pdf$/i.test(p)||!!PDF[u];c=(A.sites||{})[h];
    if(NON[u]||!(OUI[u]||c==='tout'||c===(pdf?'pdf':'pages'))||(pdf&&tablette()===1&&!A.google))return null;
    return {t:pdf?'p':'w',u:a.href,lu:pdf};}

  /* ── L'épreuve, le nom du document ─────────────────────────────────── */
  function texte(a){var c=a.cloneNode(true);tous('.src-ext,.po-ext,.ct,.cat-n',c).forEach(function(x){x.remove();});return c.textContent.replace(/[▶▾▸↗]/g,'').replace(/\s+/g,' ').trim();}
  /* « Cor. 2 » va avec « Énoncé 2 », « Rapport : allemand » avec « Allemand, anglais, espagnol » : l'énoncé qui contient tous ces mots, s'il est seul dans ce cas. */
  function mots(a){return texte(a).toLowerCase().replace(/^(énoncé|sujet|corrigé|cor(?=\W)|rapport|méthode|vidéo)s?/,'').replace(/non officiel(le)?/,'').match(/[\p{L}\d]+/gu)||[];}
  function contient(M,T){return T.every(function(t){return M.some(function(m){return /\d/.test(t)?m===t:m.indexOf(t)===0;});});}
  /* L'énoncé avec lequel ce bouton s'ouvre ; lui-même si c'est l'énoncé ; null : aucun, ou plusieurs sans correspondance sûre. */
  function enonce(a){
    var l=a.closest('[data-nom]'),m=a.closest('.menu'),CORR=/\s*[—–:-]\s*(corrigé|correction|solution)s?$/i,E,t;
    if(l){                                                                 /* oraux : les sujets joints ne sont pas ceux du rapport */
      if(l.classList.contains('oral')||!a.matches('.lnk,.vidmenu-list a'))return null;
      E=tous('a.n-enonce',l);if(E.indexOf(a)>=0)return a;if(E.length<2)return E[0]||null;
      t=mots(a);E=t.length?E.filter(function(x){return contient(mots(x),t);}):[];if(E.length>1)E=E.filter(function(x){return mots(x).length===t.length;});
      return E.length===1?E[0]:null;}
    t=texte(a);if(!m||!CORR.test(t))return null;t=t.replace(CORR,'').toLowerCase();   /* notions : « TD 3 — corrigé » va avec « TD 3 », du même site */
    E=tous('a[href]',m).filter(function(x){return x!==a&&x.hostname===a.hostname&&texte(x).toLowerCase().replace(/\s*[—–:-]\s*(énoncé|sujet)s?$/,'')===t;});
    return E.length===1?E[0]:null;}
  function titre(a){
    var l=a.closest('[data-nom]'),n=a.closest('.notion'),s=l?l.getAttribute('data-nom'):'',x;
    if(a.matches('.prog-off,.lnk-sec'))return a.title||texte(a);
    if(n){x=n.matches('.notion-chap')?n.parentNode.querySelector('.chapter-title'):n.querySelector('.notion-text');s=x?x.textContent:'';}
    return (a.closest('.vidmenu-list')?'Vidéo — ':'')+texte(a)+(s?' — '+s:'');}
  function repere(a){var g=a.closest('.lnkgroup');return g?g.querySelector('button'):a;}   /* ce qui reste visible quand le menu se referme */

  /* ── Place de chacun ───────────────────────────────────────────────── */
  function film(v){return v.vf.g.t==='v';}
  function estEnonce(v){return v.vf.h===v.vf.k;}
  function dessous(L){var f=L.filter(film)[0];return f&&L.filter(function(z){return z!==f&&z.vf.h===f.vf.k;})[0]||null;}   /* l'énoncé de la vidéo ouverte, s'il est ouvert */
  function mini(v){return tab?380:v.vf.g.t==='p'?LU:400;}
  function mince(c){return Math.max.apply(null,c.map(mini));}
  function entiere(){return Math.max(580,(innerHeight-BARRE-OUTILS-10)*.7071+46);}   /* une page A4 entière dans la hauteur, et les marges du lecteur PDF */
  /* Barre de défilement du site : celle de la fenêtre toucherait le document. Un cadre vide, haut comme la page, la remplace au bord du site. ASC : sa
     largeur ; 0 sur tablette, et là où ces barres s'effacent d'elles-mêmes. */
  var asc=null,ASC=0,posee=-1,menee=-1,MASQUE=!!(window.ResizeObserver&&window.CSS&&CSS.supports&&CSS.supports('scrollbar-width','none'));
  function utile(){                                                        /* largeur à partager entre le site et les documents */
    if(tab||!MASQUE){ASC=0;return R.clientWidth;}
    if(!asc){
      asc=el('div','vf-asc');asc.tabIndex=-1;asc.setAttribute('aria-hidden','true');asc.appendChild(el('div'));asc.appendChild(el('i'));   /* i : témoin, pour mesurer une barre */
      asc.onscroll=function(){if(asc.scrollTop!==posee){menee=posee=asc.scrollTop;window.scrollTo({top:menee,behavior:'instant'});}};
      document.body.appendChild(asc);new ResizeObserver(caler).observe(document.body);}
    ASC=asc.lastChild.offsetWidth-asc.lastChild.clientWidth;return innerWidth-ASC;}
  function caler(){
    if(!V.length||!ASC)return;
    asc.firstChild.style.height=R.scrollHeight+'px';if(Math.abs(scrollY-menee)<1)return;
    menee=-1;asc.scrollTop=scrollY;posee=asc.scrollTop;}
  function places(plie){                                                   /* documents montrés ensemble : site visible, site replié */
    var W=utile();if(tab)return plie&&innerWidth>innerHeight?2:1;
    return plie?Math.max(2,Math.min(3,Math.floor((W-BANDE)/LU))):W>=SITE+2*LU?2:1;}
  function unites(L){return L.length-(places(false)>1&&dessous(L)?1:0);}   /* une vidéo et son énoncé comptent pour un */
  /* Colonnes, de gauche à droite : un document, ou une vidéo au-dessus d'un autre. */
  function ranger(plie){
    var F=V.filter(film),B=V.filter(function(v){return !film(v);}),E=dessous(V);
    if(V.length<2||!F.length||(!plie&&places(false)<2))return V.map(function(v){return [v];});
    if(V.length>2)return E?B.map(function(v){return v===E?[F[0],v]:[v];}):[[B[0]],[F[0],B[1]]];
    return plie?[[B[0]],[F[0]]]:[[F[0],B[0]]];}
  function colonnes(plie){var C=ranger(plie),n=places(plie);return C.length<=n?C:plie&&n>1?[C[0],C[C.length-1]]:C.slice(-n);}
  function plis(){return ranger(false).length>places(false)||(!!tab&&innerWidth<innerHeight);}   /* le site se replie-t-il de lui-même ? */
  function partagee(C){return C.filter(function(c){return c.length>1;})[0];}
  /* Largeurs réglées à la main, en part de la fenêtre, retenues d'une visite à l'autre : « s2 », deux colonnes, site visible ; « f3 », trois, site replié… */
  var REG={};try{REG=JSON.parse(localStorage.getItem('volet-documents'))||{};}catch(e){}
  function retenir(k,v){if(v===undefined)delete REG[k];else REG[k]=v;try{localStorage.setItem('volet-documents',JSON.stringify(REG));}catch(e){}}
  function cle(C,plie){var d=partagee(C);return C.length>1?(plie?'f':'s')+C.length+(d?(d===C[0]?'ge':'e'):plat(C).some(film)?'v':''):d?'ev':C[0][0].vf.g.t;}
  function sansE(k){return k.replace(/g?e$/,'');}
  function largeurs(C,plie){
    var W=utile()+(plie?ASC:0),T=W-(plie?BANDE:tab?380:SITE),n=C.length,E=entiere(),k=cle(C,plie),r=REG[k]||REG[sansE(k)],m=C.map(mince),M=somme(m),o,s;
    if(n===1)o=[plie?T:r?r*W:tab?W/2:k==='v'?W*2/3:k==='p'?Math.min(Math.max(E,822),W/2):W/2];   /* 822 px : page A4 à 100 % */
    else if(r&&r.length===n)o=r.map(function(x){return x*(plie?T:W);});
    else if(!plie)o=C.map(function(){return Math.min(Math.max(E,W/3),(W-Math.max(SITE,W*.29))/2);});
    else{s=k==='f2v'?Math.max(LU,Math.min(Math.max(E,822),T/3)):0;o=C.map(function(c){return !s?T/n:film(c[0])?T-s:s;});}
    if(M>T)o=n===1?m:o.map(function(){return T/n;});
    else{
      o=o.map(function(x,i){return Math.max(x,m[i]);});s=somme(o);
      if(s>T)o=o.map(function(x,i){return x-(x-m[i])*(s-T)/(s-M);});else if(plie)o=o.map(function(x){return x*T/s;});}
    o=o.map(Math.floor);if(plie)o[0]+=T-somme(o);return o;}
  function borne(y){return Math.max(BARRE+150,Math.min(y,innerHeight-BARRE-150));}
  function hauteur(l){return Math.round(Math.min(borne((REG.h||.5)*innerHeight),FINE+(l-3)*9/16));}   /* la moitié, ou la part retenue ; une vidéo ne prend que son image */
  /* Zoom de la page (Ctrl +), que la barre du lecteur PDF ne suit pas : le niveau le plus proche de celui que montrent la barre de défilement, 15 px quel que
     soit le zoom, ou la fenêtre ; de préférence accordé à une échelle d'écran ordinaire. */
  function zoom(){
    var b=ASC||innerWidth-R.clientWidth,v=b>0?15/b:outerWidth/innerWidth,z=1,e=9;
    [.25,1/3,.5,2/3,.75,.8,.9,1,1.1,1.25,1.5,1.75,2,2.5,3,4,5].forEach(function(x){
      var s=4*devicePixelRatio/x,d=Math.abs(Math.log(x/v))+(Math.abs(s-Math.round(s))<.05?0:.04)+(x*innerWidth>outerWidth*1.02?.2:0);if(d<e){e=d;z=x;}});
    return z;}

  /* ── Mise en place ─────────────────────────────────────────────────── */
  /* Place les documents et les barres orange. Site replié : la page, dessous, garde sa largeur. */
  function mesurer(){
    var W=utile(),C=colonnes(replie),w=largeurs(C,replie),L=plat(C),l=Math.round(replie?somme(largeurs(colonnes(false),false)):somme(w)),x=replie?BANDE:W+ASC-somme(w),P=[],e=null;
    R.style.setProperty('--vf-o',(OUTILS/zoom()).toFixed(2)+'px');
    V.forEach(function(v){v.style.visibility=L.indexOf(v)<0?'hidden':'';v.style.top=v.style.bottom='';});
    C.forEach(function(c,i){
      var h=c.length>1?hauteur(w[i]):0;if(i||!replie)P.push(x);if(h)e={x:x,l:w[i],y:h};
      c.forEach(function(v,j){
        v.style.left=x+'px';v.style.width=w[i]+'px';if(h)v.style[j?'top':'bottom']=(j?h:innerHeight-h)+'px';v.classList.toggle('vf-nu',!!h);
        /* page seule sur toute la fenêtre : 1 460 px au plus ; de 601 à 628 px, Chrome coupe la barre de son lecteur PDF */
        v.style.setProperty('--vf-m',h&&film(v)?Math.floor((h-FINE)*16/9)+'px':v.vf.g.t!=='p'?'none':replie&&L.length===1?'1460px':tab!==1&&w[i]>603&&w[i]<632?'596px':'none');});
      x+=w[i];});
    R.classList.toggle('volet-replie',replie);R.classList.toggle('volet-pile',!!e);barres(P,e);
    R.style.setProperty('--volet-l',l+ASC+'px');R.style.setProperty('--volet-a',ASC+'px');R.classList.toggle('volet-asc',ASC>0);
    decaler(innerWidth-(W-l));if(window.C&&C.hautFixe)C.hautFixe();
    var n=document.querySelector('nav'),d=0;tous('nav>*').forEach(function(y){d=Math.max(d,y.getBoundingClientRect().right);});   /* « Replier le site », au bout du menu ; « ◧ » seul s'il manque de la place */
    pli.classList.remove('vf-court');pli.classList.toggle('vf-court',W-l-d<pli.offsetWidth+18);pli.style.top=Math.max(4,Math.round(((n?n.offsetHeight:BARRE)-pli.offsetHeight)/2))+'px';}
  /* Les règles « petit écran » de la feuille de style regardent la fenêtre, pas la place laissée au site : leurs seuils sont décalés d'autant. */
  var seuils=null,decale=0;
  function decaler(d){
    if(d===decale)return;decale=d;
    if(!seuils){seuils=[];tous('link[rel=stylesheet],style').forEach(function(f){try{[].forEach.call(f.sheet.cssRules,function(x){if(x.media&&/(min|max)-width/.test(x.media.mediaText))seuils.push([x,x.media.mediaText]);});}catch(e){}});}
    seuils.forEach(function(x){x[0].media.mediaText=x[1].replace(/((?:min|max)-width\s*:\s*)([\d.]+)px/g,function(m,a,n){return a+(+n+d)+'px';});});}
  /* fn change la largeur de la page : la ligne cliquée, ou celle que l'on regarde, reste à la même hauteur. */
  function ligne(a){return a.closest('[data-nom],.notion,.chapter,li')||a;}
  function retrouver(){                                                    /* page redessinée (autre matière, recherche) : le même lien, s'il y est */
    if(!lien||lien.isConnected||!lien.href)return;
    var a=tous('main a[href]').filter(function(x){return x.href===lien.href;})[0];if(a)lien=repere(a);}
  function sansBouger(fn){
    var a=null,r,t,d;retrouver();
    if(lien&&lien.isConnected){r=lien.getBoundingClientRect();if(r.width&&r.top>=0&&r.bottom<=innerHeight)a=lien;}
    if(!a){a=document.elementsFromPoint(Math.round(R.getBoundingClientRect().width/2),Math.round(innerHeight*.6)).filter(function(x){return !x.closest('.vf,.vf-bande,.vf-poignee');})[0];a=a&&ligne(a);}
    if(!a||a===R||a===document.body){fn();return;}
    t=a.getBoundingClientRect().top;fn();d=a.getBoundingClientRect().top-t;if(Math.abs(d)>1)window.scrollBy({top:d,behavior:'instant'});}
  function cache(b){                                                       /* ce que les barres du haut couvrent de la ligne ; cache(1) : du bouton */
    if(!lien||!lien.isConnected)return 0;
    return Math.max.apply(null,[0].concat(tous('nav,.selector-bar').map(function(x){return getComputedStyle(x).position==='sticky'?x.getBoundingClientRect().bottom:0;})))+8-(b?lien:ligne(lien)).getBoundingClientRect().top;}
  function degager(){var d=cache();if(d>=200)d=cache(1);if(d>0&&d<200)window.scrollBy({top:-d,behavior:'instant'});}
  function ajuster(fn){var o=depart&&Math.abs(scrollY-depart.ouvert)<2,vu=cache()<=8;sansBouger(fn||mesurer);if(vu)degager();if(o)depart.ouvert=scrollY;noter();}
  var haut=null,bouge=false;                                               /* fenêtre redimensionnée : la ligne du document ouvert reste à l'écran si elle y était */
  function noter(){if(bouge||!lien||!lien.isConnected)return;var r=lien.getBoundingClientRect();haut=r.width&&r.bottom>0&&r.top<innerHeight?r.top:null;}

  /* ── Barres orange, site replié ────────────────────────────────────── */
  var poignees=[],seuil=null,bande=null,pli=null;
  function replier(o){choix=replie=o;ajuster();outils();(o?bande:pli).focus({preventScroll:true});}
  function barres(P,e){                                                    /* P : abscisses des barres verticales ; e : {x, l, y} de la colonne partagée en hauteur */
    while(poignees.length<P.length)poignees.push(barre(poignees.length));
    if(!bande){
      var nom=document.querySelector('nav .nav-label');seuil=barre(-1);
      bande=el('button','vf-bande',(nom?nom.textContent:'Le site')+'  ▸');bande.type='button';bande.title='Rendre le site, à côté du document';bande.onclick=function(){replier(false);};
      pli=el('button','vf-pli','◧');pli.type='button';pli.setAttribute('aria-label','Replier le site');pli.appendChild(el('span','vf-long',' Replier le site'));
      pli.title='Replier le site : les documents prennent toute la largeur ; la bande, à gauche, rend le site';pli.onclick=function(){replier(true);};}
    poignees.concat(seuil,bande,pli).forEach(function(p){if(!p.parentNode)document.body.appendChild(p);});
    poignees.forEach(function(p,i){p.hidden=i>=P.length;if(p.hidden)return;p.classList.toggle('vf-bord',!i&&!replie&&ASC>0);p.style.left=(P[i]-5)+'px';p.setAttribute('aria-valuenow',Math.round(P[i]/innerWidth*100));});
    seuil.hidden=!e;if(e){seuil.style.left=e.x+'px';seuil.style.width=e.l+'px';seuil.style.top=(e.y-5)+'px';seuil.setAttribute('aria-valuenow',Math.round(e.y/innerHeight*100));}}
  function barre(i){                                                       /* i : rang de la barre verticale ; -1 : barre horizontale, sous une vidéo */
    var h=i<0,bord=h?'top':'left',p=el('div','vf-poignee'+(h?' vf-seuil':''));p.tabIndex=0;p.setAttribute('role','separator');p.setAttribute('aria-orientation',h?'horizontal':'vertical');
    p.title='Glisser pour changer les '+(h?'hauteurs':'largeurs')+' ; double clic : '+(h?'hauteurs':'largeurs')+' d’origine';p.setAttribute('aria-label','Partage de l’écran : flèches '+(h?'haut et bas':'gauche et droite'));
    p.onpointerdown=function(ev){
      if(ev.button)return;ev.preventDefault();p.focus({preventScroll:true});
      var x0=h?ev.clientY:ev.clientX,x=null;p.setPointerCapture(ev.pointerId);p.classList.add('vf-tire');R.classList.add('volet-glisse');
      p.onpointermove=function(e){var y=h?e.clientY:e.clientX;if(x===null&&Math.abs(y-x0)<4)return;x=Math.min(Math.max(y,0),h?innerHeight:innerWidth-300);p.style[bord]=(x-5)+'px';};
      p.onpointerup=p.onpointercancel=function(e){
        p.onpointermove=p.onpointerup=p.onpointercancel=null;p.classList.remove('vf-tire');R.classList.remove('volet-glisse');
        if(!V.length||x===null)return;if(e.type==='pointercancel')mesurer();else if(!i&&!replie&&x<240)replier(true);else tirer(i,x);};};
    p.ondblclick=function(){var k=h?'h':cle(colonnes(replie),replie);retenir(REG[k]?k:sansE(k));ajuster();};
    p.onkeydown=function(ev){var s=(h?{ArrowUp:-40,ArrowDown:40}:{ArrowLeft:-40,ArrowRight:40})[ev.key];if(!s)return;ev.preventDefault();tirer(i,parseInt(p.style[bord],10)+5+s);};
    return p;}
  function tirer(i,x){                                                     /* la barre i va à l'abscisse x (à la hauteur x) : seules changent les deux parties qu'elle sépare */
    if(i<0){retenir('h',+(borne(x)/innerHeight).toFixed(4));ajuster();return;}
    var C=colonnes(replie),w=largeurs(C,replie),m=C.map(mince),W=utile()+(replie?ASC:0),k=cle(C,replie),j=i+(replie?1:0),d=x-(somme(w.slice(0,j))+(replie?BANDE:W+ASC-somme(w))),s;
    if(j){s=w[j-1]+w[j];w[j-1]=Math.max(m[j-1],Math.min(w[j-1]+d,s-m[j]));w[j]=s-w[j-1];}
    else w[0]=Math.max(m[0],Math.min(w[0]-d,w[0]+W-somme(w)-(tab?380:SITE)));
    w=w.map(function(y){return +(y/(replie?W-BANDE:W)).toFixed(4);});retenir(k,w.length===1?w[0]:w);ajuster();}

  /* ── Un document : sa barre, son cadre ─────────────────────────────── */
  function cadre(u,t,lu){var f=el('iframe',lu&&CHROME?'vf-lect':'');f.title=t;f.src=u;return f;}   /* cadre neuf à chaque fois : pas d'étape en plus dans l'historique */
  function reprise(u,t,n){                                                 /* lecteur de Google : il lui arrive de ne rien rendre, il faut alors le rappeler */
    var f=cadre(u,t),h=setTimeout(function(){if(f.parentNode)f.parentNode.replaceChild(n<6?reprise(u,t,n+1):el('p','vf-att','Le lecteur ne répond pas : utiliser le lien « ↗ » ci-dessus.'),f);},1000+2500*n);
    f.addEventListener('load',function(){clearTimeout(h);});return f;}
  function boutonEnonce(e){
    var g=affichable(e),x=el('a','vf-en',g?'Énoncé':'Énoncé ↗');x.href=e.href;x.target='_blank';x.rel='noopener';x.vfA=e;
    x.title=g?'Afficher l’énoncé':'Le site de l’énoncé n’autorise pas cet affichage : nouvel onglet';return x;}
  function panneau(a,g){
    var t=titre(a),v=el('section','vf vf-'+g.t),b=el('div','vf-barre'),f=el('button','vf-b','✕ Fermer'),n=el('span','vf-t',t),s=el('a','vf-neuf-o'),c,m;
    v.vf={a:a,h:a.href,g:g,k:a.href};v.setAttribute('aria-label',t);f.type='button';f.title='Fermer ce document';f.onclick=function(){fermerUn(v);};n.title=t;
    s.href=a.href;s.target='_blank';s.rel='noopener';s.title='Ouvrir dans un nouvel onglet';s.setAttribute('aria-label',s.title);s.appendChild(el('span','vf-long','Nouvel onglet '));s.appendChild(document.createTextNode('↗'));
    [f,n,el('span','vf-cmd'),s].forEach(function(x){b.appendChild(x);});v.appendChild(b);
    if(g.lu&&tab===1){
      c=reprise('https://docs.google.com/gview?embedded=true&url='+encodeURIComponent(g.u.split('#')[0]),t,1);
      m=/#page=(\d+)/.exec(g.u);if(m&&m[1]>1)b.insertBefore(el('span','vf-s','voir p. '+m[1]),s);}   /* ce lecteur s'ouvre toujours à la première page */
    else c=cadre(g.lu?g.u+(g.u.indexOf('#')>0?'&':'#')+'navpanes=0&view=FitH':g.u,t,g.lu);
    if(g.t==='v'){c.allow='fullscreen; encrypted-media; picture-in-picture';c.allowFullscreen=true;c.referrerPolicy='strict-origin-when-cross-origin';}
    v.appendChild(c);return v;}
  /* Boutons des barres, refaits à chaque changement. « Énoncé » : premier document de l'épreuve, si l'énoncé n'est pas à l'écran ; « Outils » : la barre du
     lecteur PDF, masquée quand une colonne est partagée ; « Garder » : le document qu'un autre remplacerait ; « Tout fermer » : en haut à droite. */
  function outils(){
    if(!V.length)return;
    var C=colonnes(replie),L=plat(C),D=C[C.length-1][0],f=document.activeElement,qui=f&&f.closest('.vf'),quoi=f&&f.getAttribute('data-c');
    V.forEach(function(v){
      var z=v.querySelector('.vf-cmd'),x=v.querySelector('.vf-en'),E=L.filter(function(w){return w.vf.k===v.vf.k;});
      function bouton(c,t,aide,presse,fn){var b=el('button','vf-o',t);b.type='button';b.title=aide;b.setAttribute('data-c',c);if(presse!==null)b.setAttribute('aria-pressed',presse);b.onclick=fn;z.appendChild(b);if(v===qui&&c===quoi)b.focus({preventScroll:true});}
      z.textContent='';if(x)x.hidden=v!==E[0]||E.some(estEnonce);
      v.classList.toggle('vf-avec',!!v.vf.barre);
      if(CHROME&&v.vf.g.lu&&!tab&&v.classList.contains('vf-nu'))bouton('o',(v.vf.barre?'✓ ':'')+'Outils',v.vf.barre?'Masquer de nouveau la barre du lecteur PDF':'Rendre la barre du lecteur PDF : numéro de page, zoom, impression, téléchargement',!!v.vf.barre,function(){v.vf.barre=!v.vf.barre;outils();});
      if(v===V[V.length-1]&&unites(V)>=places(false)&&V.length<places(true))bouton('g',v.vf.garde?'✓ Gardé':'Garder',v.vf.garde?'Le prochain clic ouvrira un document de plus ; cliquer ici pour qu’il remplace de nouveau celui-ci':'Garder ce document : le prochain clic en ouvrira un '+(V.length>1?'troisième':'second')+', au lieu de le remplacer',!!v.vf.garde,function(){v.vf.garde=!v.vf.garde;outils();});
      if(v===D&&V.length>1)bouton('t','Tout fermer','Fermer les '+(V.length>2?'trois':'deux')+' documents : le site reprend toute la largeur',null,fermer);});}
  function marquer(){                                                      /* contour orange, dans la page : le bouton de chaque document ouvert */
    tous('.vf-actif').forEach(function(x){x.classList.remove('vf-actif');});
    V.forEach(function(v){
      var a=v.vf.a,L;if(!a.isConnected){L=tous('main a[href]').filter(function(x){return x.href===v.vf.h;});a=L.filter(function(x){return (enonce(x)||x).href===v.vf.k;})[0]||L[0];}
      if(!a)return;var m=a.closest('.vidmenu');repere(a).classList.add('vf-actif');if(m)m.querySelector('summary').classList.add('vf-actif');});}

  /* ── Quel document demeure, lequel est remplacé ────────────────────── */
  /* → {L : documents voulus, pile : un groupe par clic}. v : le nouveau ; k : adresse de l'énoncé de son épreuve ; x : cet énoncé, null si c'est lui ; g : s'il
     peut s'afficher ; avec : l'ouvrir en même temps.
     · Même épreuve : l'énoncé, puis un ou deux documents ; ensuite le nouveau prend la place du dernier, jamais celle de l'énoncé.
     · Sinon : le premier, à gauche, demeure ; celui de droite est remplacé ; après « Garder », un troisième s'ajoute.
     · Une seule vidéo : la nouvelle remplace l'autre, et son énoncé avec elle s'il ne sert à aucun autre document.
     Tous les départs possibles sont essayés (huit au plus) : tient() dit lesquels conviennent, cout() choisit. */
  function regle(v,k,x,g,avec){
    function de(k){return function(z){return z.vf.k===k;};}
    function change(z){return z===o?v:z;}
    function siens(z){return estEnonce(v)?z.vf.k===k:z===c;}
    function reste(r){return V.filter(sans(P.concat(r)));}
    function tient(r,N,j){
      var L=reste(r),K=L.concat(N),G=L.slice(-1).concat(L.filter(function(z){return !siens(z);}).slice(-1)).some(function(z){return z.vf.garde;});
      if(K.length>m||(j&&!G)||(E&&r.indexOf(E)>=0&&L.some(film)))return false;
      return unites(K)<=(G||K.every(de(k))?m:Math.max(places(false),o?unites(V):0));}
    function cout(r){return somme(r.map(function(z){return (z.vf.garde?100:0)+(film(z)&&r.indexOf(E)>=0?0:(siens(z)?1e6:0)+1e5-(1<<D.indexOf(z)));}));}   /* le moins de départs, en commençant par la droite */
    var c=V.filter(function(z){return z.vf.k===k&&estEnonce(z);})[0],o=film(v)?V.filter(film)[0]:null,E=dessous(V),m=places(true),N=[v],P=[],D,L,M,T,i,mieux;
    if(o){
      v.vf.garde=o.vf.garde;if(o.vf.k===k)return {L:V.map(change),pile:pile.map(function(q){return q.map(change);})};
      P=V.filter(de(o.vf.k));if(!E||P.length>2)P=[o];}
    if(g&&!c&&(avec||V.some(de(k)))){N.unshift(panneau(x,g));}
    D=reste(c||[]);mieux={p:1e9,r:D,N:[v]};
    [N,[v]].slice(0,N.length).forEach(function(n,j){                       /* second essai : pas de place pour deux, le bouton « Énoncé » reste */
      var bons=[],t,r,p;
      function deja(b){return (b&t)===b;}
      function pris(z,i){return t>>i&1;}
      for(t=0;t<1<<D.length;t++){
        r=D.filter(pris);if(bons.some(deja)||!tient(r,n,j))continue;
        bons.push(t);p=cout(r)+1e4*j;if(p<mieux.p)mieux={p:p,r:r,N:n};}});
    N=mieux.N;P=P.concat(mieux.r);L=V.filter(sans(P));M=L.filter(de(k));
    i=M.length?L.indexOf(M[0]):Math.min.apply(null,[L.length].concat(P.map(function(z){return V.indexOf(z);})));   /* près de son épreuve, sinon à la place libérée */
    T=N.filter(estEnonce).concat(M,N.filter(function(z){return !estEnonce(z);}));
    M=L.slice(0,i).concat(T,L.slice(i+M.length));T=pile.map(function(q){return q.filter(sans(P));});
    T.splice(o?pile.findIndex(function(q){return q.indexOf(o)>=0;})+1:T.length,0,N);
    return {L:M,pile:T.filter(plein)};}

  /* ── Ouvrir, fermer ────────────────────────────────────────────────── */
  function installer(L){                                                   /* un document déjà là garde sa place dans la page : déplacé, il se rechargerait */
    V.forEach(function(x){if(L.indexOf(x)<0)x.remove();});
    V=L;choix=null;replie=plis();mesurer();
    for(var i=L.length-1;i>=0;i--)if(!L[i].parentNode)document.body.insertBefore(L[i],L[i+1]||null);}
  function changer(L){ajuster(function(){installer(L);});marquer();outils();}
  function revoir(v){                                                      /* déjà ouvert : montré, sans être relu */
    if(v.style.visibility==='hidden'){if(plat(colonnes(true)).indexOf(v)>=0)replier(true);else changer(V.filter(sans([v])).concat(v));}
    var b=v.querySelector('.vf-barre');if(b.animate)b.animate([{background:'#d08c00'},{background:'#d08c00',offset:.4},{background:getComputedStyle(b).backgroundColor}],{duration:1500});
    focaliser(v);}
  function ouvrir(a,g){
    if(!V.length)tab=tablette();
    var dedans=a.closest('.vf'),e=dedans?null:enonce(a),x=e&&e!==a?e:null,k=(e||a).href,ge=x&&affichable(x),deja=V.filter(function(z){return z.vf.h===a.href&&z.vf.k===k;})[0],neuf=!V.length,etage=pile.length,y0=scrollY,m=a.closest('.vidmenu'),v,S;
    if(deja){revoir(deja);return;}
    v=panneau(a.vfA||a,g);if(x)v.querySelector('.vf-barre').insertBefore(boutonEnonce(x),v.querySelector('.vf-t').nextSibling);
    if(ge&&(ge.t==='v'||ge.u===g.u))ge=null;
    if(!dedans){lien=repere(a);if(lien!==a&&lien.parentNode.classList.contains('open'))lien.click();if(m){m.open=false;lien=m.querySelector('summary');}}   /* le menu se referme : son bouton sert de repère */
    v.vf.k=k;S=regle(v,k,x,ge,a.matches('.n-corrige,.n-rapport,.n-methode')||!!(x&&a.closest('.menu'))||(film(v)&&places(false)>1));   /* vidéo : son énoncé dessous, si l'écran est large */
    if(neuf){sansBouger(function(){R.classList.add('volet-ouvert');installer(S.L);});degager();depart={avant:y0,ouvert:scrollY,lien:lien};}
    else ajuster(function(){installer(S.L);});
    pile=S.pile;marquer();if(pile.length>etage)pousser(pile.length);else if(pile.length<etage)depiler(pile.length+1);
    outils();noter();caler();focaliser(v);}
  function fermerUn(v){
    var L=V.filter(sans([v])),etage=pile.length;if(!L.length){fermer();return;}
    pile=pile.map(function(q){return q.filter(sans([v]));}).filter(plein);changer(L);if(pile.length<etage)depiler(pile.length+1);focaliser(L[0]);}
  function revenir(n){var Q=plat(pile.slice(n));pile=pile.slice(0,n);changer(V.filter(sans(Q)));focaliser(plat(colonnes(replie))[0]);}
  function retirer(){
    if(!V.length)return;
    var L=V,d=depart,r;V=[];pile=[];depart=choix=null;replie=false;R.classList.remove('volet-replie');
    poignees.concat(seuil,bande,pli).forEach(function(p){p.remove();});
    function rendre(){L.forEach(function(v){v.remove();});R.classList.remove('volet-ouvert','volet-pile','volet-asc');decaler(0);if(window.C&&C.hautFixe)C.hautFixe();}
    if(d&&d.lien.isConnected&&Math.abs(scrollY-d.ouvert)<2){rendre();window.scrollTo({top:d.avant,behavior:'instant'});}   /* page non touchée : même place, exactement */
    else sansBouger(rendre);
    marquer();plusTard();if(!lien||!lien.isConnected)return;r=lien.getBoundingClientRect();
    if(r.width&&r.top>=0&&r.bottom<=innerHeight){lien.focus({preventScroll:true});if(lien.animate)lien.animate([{boxShadow:'0 0 0 4px #d08c00'},{boxShadow:'0 0 0 4px #d08c00',offset:.6},{boxShadow:'0 0 0 4px transparent'}],{duration:2000});}}
  function fermer(){retirer();depiler(1);}

  /* ── « Précédent » ─────────────────────────────────────────────────── */
  /* Une étape d'historique par clic qui ouvre un document de plus : « Précédent » le défait. Fermer par un bouton dépile les étapes. cles[n] : l'étape d'où
     la suivante est partie ; bas : première étape de document dans l'historique (plus de 1 si la matière a changé entre deux). */
  var vue=ici(),muet=0,ancre=0,cles=[],tour=0,bas=1;
  function defil(m){try{history.scrollRestoration=m;}catch(e){}}
  function pousser(n){var N=window.navigation,h=history.state;tour++;bas=n<2?1:h&&h.volet===n-1?bas:n;cles[n-1]=N&&N.currentEntry?N.currentEntry.key:'';defil('manual');try{history.pushState({volet:n,bas:bas},'');}catch(e){}defil('auto');vue=ici();}
  function depiler(n){
    var h=history.state||{},k=h.volet||0,N=window.navigation,c,moi=++tour,i=0;if(n<(h.bas||1))n=h.bas;c=cles[n-1];
    if(k<n)return;if(!N||!N.traverseTo||!c){muet=Date.now()+1500;history.go(n-1-k);return;}
    (function va(){                                                        /* pendant le chargement d'un cadre, Chrome et Edge abandonnent parfois ce retour : on recommence */
      if(moi!==tour)return;muet=Date.now()+1500;var r=N.traverseTo(c);
      r.committed.catch(function(){if(++i<10)setTimeout(va,150);});r.finished.catch(function(){});})();}
  /* Vrai si cette étape n'ouvre ou ne ferme qu'un document : la page, qui l'appelle en tête de son propre écouteur, ne se redessine pas. */
  function etape(ev){
    if(ev.vfFait!==undefined)return ev.vfFait;
    var u=ici(),s=ev.state||{},n=s.volet||0,meme=u===vue;vue=u;ev.vfFait=false;
    if(muet&&Date.now()<muet){muet=0;bas=s.bas||1;defil('auto');return ev.vfFait=true;}
    if(!V.length||!meme||Date.now()-ancre<800)return false;
    if(!n&&bas>1)n=bas-1;bas=s.bas||1;defil('auto');
    if(!n)retirer();else if(pile.length>n)revenir(n);
    return ev.vfFait=true;}

  /* ── Signe « ↗ » et évènements ─────────────────────────────────────── */
  function signes(){
    var ok=place();R.classList.toggle('vf-signes',ok);
    if(ok)tous('main a[target="_blank"],.selector-bar a[target="_blank"]').forEach(function(a){if(a.getAttribute('href'))a.classList.toggle('vf-neuf',!affichable(a));});}
  var attente=0,delai=0;
  function plusTard(){clearTimeout(attente);attente=setTimeout(function(){signes();if(V.length)marquer();},150);}
  signes();
  if(window.MutationObserver)tous('#content').forEach(function(x){new MutationObserver(plusTard).observe(x,{childList:true,subtree:true});});
  if((history.state||{}).volet)try{history.replaceState(null,'');}catch(e){}   /* page rechargée, documents refermés : leur étape s'efface */
  window.addEventListener('popstate',etape);
  document.addEventListener('click',function(ev){
    if(V.length)setTimeout(function(){vue=ici();},0);                      /* filière, matière : l'adresse de la page a pu changer */
    if(ev.defaultPrevented||ev.button||ev.metaKey||ev.ctrlKey||ev.shiftKey||ev.altKey)return;
    var a=ev.target&&ev.target.closest&&ev.target.closest('a[href]'),g;if(!a)return;
    if(a.hash&&a.pathname===location.pathname&&a.search===location.search&&a.origin===location.origin){ancre=Date.now();return;}
    if(a.target!=='_blank'||a.matches('.vf-neuf-o')||a.closest('nav,footer')||!place())return;
    g=affichable(a);if(g){ev.preventDefault();ouvrir(a,g);}},true);
  document.addEventListener('change',function(){if(V.length)setTimeout(function(){vue=ici();},0);},true);
  document.addEventListener('keydown',function(ev){                        /* Échap : rend le site replié à la main, sinon défait le dernier clic, sinon ferme */
    if(ev.key!=='Escape'||!V.length)return;
    var n=pile.length-1,f=document.activeElement,dedans=!!f&&(!!f.closest('.vf')||f===bande||f===pli);
    if(!dedans&&document.querySelector('.lnkgroup.open,.vidmenu[open],#volet:not([hidden])'))return;   /* d'abord le menu ou l'analyse de la page */
    if(replie&&choix)replier(false);else if(n>0){revenir(n);depiler(n+1);}else if(dedans)fermer();else return;
    ev.stopPropagation();},true);
  window.addEventListener('resize',function(){
    plusTard();if(!V.length)return;
    clearTimeout(delai);bouge=true;delai=setTimeout(function(){bouge=false;if(V.length){noter();outils();}},300);
    if(choix===null||tab)replie=plis();mesurer();
    if(haut!==null&&lien.isConnected)window.scrollBy({top:lien.getBoundingClientRect().top-Math.min(haut,innerHeight*.6),behavior:'instant'});});
  window.addEventListener('scroll',function(){if(V.length){noter();caler();}},{passive:true});
  window.DOCUMENTS={etape:etape,fermer:fermer,affichable:affichable,enonce:enonce};
})();
