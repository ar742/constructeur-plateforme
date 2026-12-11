/* labos.js — outils interactifs décrits par donnees/labos/*.json (aucun code à écrire) :
   frise (chronologie), cartes (mémorisation), association (paires), courbes (modèle à curseurs), methode (rédaction guidée). */
(function(){
  var L=window.LABO||{},R=document.getElementById('labo'),SEC=L.sections||[L];
  function E(s){return String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
  function T(s){return E(s).replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>').replace(/\*([^*]+)\*/g,'<em>$1</em>');}
  function norm(s){return String(s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');}
  function melange(a){a=a.slice();for(var i=a.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),t=a[i];a[i]=a[j];a[j]=t;}return a;}
  function bloc(s){var x=document.createElement('section');x.className='labo';x.innerHTML=(s.titre&&s!==L?'<h2>'+E(s.titre)+'</h2>':'')+(s.consigne?'<p>'+T(s.consigne)+'</p>':'')+'<div class="z"></div>';R.appendChild(x);return x.querySelector('.z');}
  function pilules(noms,actif){return '<span class="pils">'+noms.map(function(n,i){return '<button type="button" data-k="'+i+'" aria-pressed="'+(i===actif)+'">'+E(n)+'</button>';}).join('')+'</span>';}
  function themes(liste,cle){var o=[];liste.forEach(function(x){if(x[cle]&&o.indexOf(x[cle])<0)o.push(x[cle]);});return o;}
  var COUL=['accent','green','bq-petrole','violet','gold','bq-bleu','bq-rose','bq-brun'];

  var TYPES={
    frise:function(s,z){
      var ths=themes(s.evenements,'theme'),th=-1,cache=false,q='';
      z.innerHTML='<div class="lb-barre"></div><div class="lb-frise"></div>';var b=z.children[0],f=z.children[1];
      function barre(){b.innerHTML=pilules(['Tout'].concat(ths),th+1)+' <button type="button" class="btn'+(cache?' on':'')+'" data-c>'+(cache?'Montrer les dates':'S’entraîner : cacher les dates')+'</button> <input type="search" placeholder="Rechercher…" aria-label="Rechercher" value="'+E(q)+'" style="font:inherit;font-size:.84rem;padding:.25rem .5rem;border:1px solid var(--border);border-radius:6px;background:var(--paper);color:var(--ink)">';
        b.querySelector('input').oninput=function(){q=this.value;corps();};}
      function corps(){f.innerHTML=s.evenements.filter(function(x){return (th<0||x.theme===ths[th])&&(!q||norm(x.date+' '+x.titre+' '+x.texte).indexOf(norm(q))>=0);}).map(function(x){var k=ths.indexOf(x.theme);
        return '<div class="ev" style="--c:var(--'+COUL[Math.max(0,k)%COUL.length]+')"><span class="an">'+(cache?'<button type="button" class="btn" data-v="'+E(x.date)+'" style="padding:0 .4rem">?</button>':E(x.date))+'</span>'+(x.texte&&!cache?'<details><summary>'+T(x.titre)+'</summary><p>'+T(x.texte)+'</p></details>':'<span>'+T(x.titre)+'</span>')+'</div>';}).join('')||'<p>Aucun évènement.</p>';}
      b.onclick=function(ev){var x=ev.target.closest('button');if(!x)return;if(x.hasAttribute('data-c'))cache=!cache;else th=+x.getAttribute('data-k')-1;barre();corps();};
      f.onclick=function(ev){var x=ev.target.closest('button[data-v]');if(x)x.outerHTML=E(x.getAttribute('data-v'));};
      barre();corps();},

    cartes:function(s,z){
      var ths=themes(s.cartes,'theme'),th=-1,pile=[],su=0,verso=false;
      z.innerHTML='<div class="lb-barre"></div><button type="button" class="lb-carte"></button><div class="lb-barre"></div><p class="q-st"></p>';
      var b=z.children[0],c=z.children[1],r=z.children[2],st=z.children[3],tot=0;
      function neuf(){pile=melange(s.cartes.filter(function(x){return th<0||x.theme===ths[th];}));tot=pile.length;su=0;verso=false;b.innerHTML=ths.length>1?pilules(['Tout'].concat(ths),th+1):'';dessin();}
      function dessin(){var x=pile[0];c.innerHTML=x?(verso?T(x.verso):'<b>'+T(x.recto)+'</b>'):'Toutes les cartes sont sues.';
        r.innerHTML=x?(verso?'<button type="button" class="btn" data-a="su">Je savais</button><button type="button" class="btn" data-a="non">À revoir</button>':'<button type="button" class="btn" data-a="voir">Voir la réponse</button>'):'<button type="button" class="btn" data-a="neuf">Recommencer</button>';
        st.textContent=su+' / '+tot+' sues'+(x?' ; clic sur la carte pour la retourner.':'.');}
      c.onclick=function(){if(pile.length){verso=!verso;dessin();}};
      r.onclick=function(ev){var a=ev.target.getAttribute('data-a');if(!a)return;if(a==='voir')verso=true;else if(a==='su'){pile.shift();su++;verso=false;}else if(a==='non'){pile.push(pile.shift());verso=false;}else{neuf();return;}dessin();};
      b.onclick=function(ev){var x=ev.target.closest('button');if(x){th=+x.getAttribute('data-k')-1;neuf();}};
      neuf();},

    association:function(s,z){
      var taille=s.taille||6,essais,ok,g;
      z.innerHTML='<div class="lb-duo"><div></div><div></div></div><div class="lb-barre"><button type="button" class="btn">Autre tirage</button><span class="q-st"></span></div>';
      var A=z.querySelector('.lb-duo').children[0],B=z.querySelector('.lb-duo').children[1],st=z.querySelector('.q-st');
      function neuf(){var t=melange(s.paires).slice(0,taille);essais=ok=0;g=null;
        A.innerHTML=t.map(function(x,i){return '<button type="button" data-i="'+i+'">'+T(x[0])+'</button>';}).join('');
        B.innerHTML=melange(t.map(function(x,i){return [x[1],i];})).map(function(x){return '<button type="button" data-i="'+x[1]+'">'+T(x[0])+'</button>';}).join('');dire(t.length);}
      function dire(n){st.textContent=ok+' / '+(n||A.children.length)+' trouvées, '+essais+' essai'+(essais>1?'s':'')+'.';}
      A.onclick=function(ev){var b=ev.target.closest('button');if(!b||b.classList.contains('ok'))return;[].forEach.call(A.children,function(x){x.classList.remove('on');});b.classList.add('on');g=b;};
      B.onclick=function(ev){var b=ev.target.closest('button');if(!b||!g||b.classList.contains('ok'))return;essais++;
        if(b.getAttribute('data-i')===g.getAttribute('data-i')){b.classList.add('ok');g.classList.add('ok');g.classList.remove('on');g=null;ok++;}
        else{b.classList.add('non');setTimeout(function(){b.classList.remove('non');},600);}dire();};
      z.querySelector('.btn').onclick=neuf;neuf();},

    /* Formules : + - * / ^ parenthèses, x, les curseurs par leur identifiant, et les fonctions usuelles (sqrt, exp, log, sin, min, max…). */
    courbes:function(s,z){
      var val={},noms=Object.getOwnPropertyNames(Math).filter(function(k){return /^[a-zA-Z]\w*$/.test(k);}),f={};
      (s.parametres||[]).forEach(function(p){val[p.id]=p.valeur;});
      function calc(expr,x){var k=expr;if(!f[k]){if(!/^[\w\s+\-*\/().,^<>=?:&|!%]*$/.test(expr))throw new Error('formule refusée : '+expr);
          f[k]=new Function(noms.concat(Object.keys(val),'x').join(','),'return ('+expr.replace(/\^/g,'**')+');');}
        return f[k].apply(null,noms.map(function(n){return Math[n];}).concat(Object.keys(val).map(function(n){return val[n];}),x));}
      function nb(v){return (Math.abs(v)>=1000?Math.round(v).toLocaleString('fr-FR'):String(Math.round(v*100)/100)).replace('.',',');}
      z.innerHTML='<div class="lb-regl">'+(s.parametres||[]).map(function(p){return '<label class="lb-curs"><span>'+T(p.nom)+'</span><input type="range" data-p="'+E(p.id)+'" min="'+p.min+'" max="'+p.max+'" step="'+(p.pas||1)+'" value="'+p.valeur+'"><output></output></label>';}).join('')+'</div><div class="g"></div><div class="lec"></div>';
      var G=z.querySelector('.g'),Z=z.querySelector('.lec'),W=640,H=380,ml=64,mb=52,mt=16,mr=20,X=s.x,Y=s.y;
      function px(x){return ml+(x-X.min)/(X.max-X.min)*(W-ml-mr);}function py(y){return H-mb-(y-Y.min)/(Y.max-Y.min)*(H-mb-mt);}
      function pas(a,b){var e=(b-a)/5,m=Math.pow(10,Math.floor(Math.log(e)/Math.LN10)),k=e/m;return (k<1.5?1:k<3.5?2:k<7.5?5:10)*m;}
      function dessin(){
        var large=G.clientWidth||640;W=large<520?Math.max(280,large):640;H=W<520?300:380;ml=W<520?54:64;   /* téléphone : tracé à la taille de l'écran, lettres lisibles */
        (s.parametres||[]).forEach(function(p){z.querySelector('input[data-p="'+p.id+'"]').nextElementSibling.textContent=nb(val[p.id])+(p.unite?' '+p.unite:'');});
        var h='',t,v;
        for(v=Math.ceil(X.min/pas(X.min,X.max))*pas(X.min,X.max),t=pas(X.min,X.max);v<=X.max+1e-9;v+=t)h+='<line x1="'+px(v)+'" y1="'+mt+'" x2="'+px(v)+'" y2="'+(H-mb)+'" stroke="var(--border)" stroke-width=".6"/><text x="'+px(v)+'" y="'+(H-mb+16)+'" font-size="11" text-anchor="middle">'+nb(v)+'</text>';
        for(t=pas(Y.min,Y.max),v=Math.ceil(Y.min/t)*t;v<=Y.max+1e-9;v+=t)h+='<line x1="'+ml+'" y1="'+py(v)+'" x2="'+(W-mr)+'" y2="'+py(v)+'" stroke="var(--border)" stroke-width=".6"/><text x="'+(ml-7)+'" y="'+(py(v)+4)+'" font-size="11" text-anchor="end">'+nb(v)+'</text>';
        h+='<path d="M'+ml+' '+mt+'V'+(H-mb)+'H'+(W-mr)+'" fill="none" stroke="var(--ink)" stroke-width="1.2"/><text x="'+(ml+(W-ml-mr)/2)+'" y="'+(H-12)+'" font-size="'+(W<520?11:12.5)+'" text-anchor="middle">'+E(X.nom)+'</text><text transform="translate(15 '+(mt+(H-mb-mt)/2)+') rotate(-90)" font-size="'+(W<520?11:12.5)+'" text-anchor="middle">'+E(Y.nom)+'</text>';
        (s.courbes||[]).forEach(function(c,i){var col='var(--'+(c.couleur||COUL[i%COUL.length])+')',d='',lev=true,der=null,k,x,y;
          for(k=0;k<=240;k++){x=X.min+(X.max-X.min)*k/240;y=calc(c.formule,x);if(isFinite(y)&&y>=Y.min-1e-9&&y<=Y.max+1e-9){d+=(lev?'M':'L')+px(x).toFixed(1)+' '+py(y).toFixed(1);lev=false;der=[x,y];}else lev=true;}
          h+='<path d="'+d+'" fill="none" stroke="'+col+'" stroke-width="2.2"'+(c.pointille?' stroke-dasharray="6 5"':'')+'/>';
          if(der&&c.nom)h+='<text x="'+Math.min(px(der[0])-4,W-mr-4)+'" y="'+Math.max(py(der[1])-7,mt+10)+'" font-size="12" text-anchor="end" style="fill:'+col+';font-weight:600;paint-order:stroke;stroke:var(--carte);stroke-width:4px;stroke-linejoin:round">'+E(c.nom)+'</text>';});
        (s.points||[]).forEach(function(p){var x=calc(p.x,0),y=calc(p.y,0);if(isFinite(x)&&isFinite(y)&&x>=X.min&&x<=X.max&&y>=Y.min&&y<=Y.max)
          h+='<path d="M'+px(x)+' '+(H-mb)+'V'+py(y)+'H'+ml+'" fill="none" stroke="var(--muted)" stroke-dasharray="3 4"/><circle cx="'+px(x)+'" cy="'+py(y)+'" r="4.5" fill="var(--ink)"/>'+(p.nom?'<text x="'+(px(x)+8)+'" y="'+(py(y)-8)+'" font-size="12" style="paint-order:stroke;stroke:var(--carte);stroke-width:4px;stroke-linejoin:round">'+E(p.nom)+'</text>':'');});
        G.innerHTML='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+E(s.titre||L.titre||'Graphique')+'">'+h+'</svg>';
        Z.innerHTML=(s.lecture||[]).map(function(l){var v;try{v=calc(l.formule,0);}catch(e){v=NaN;}if(l.si&&!calc(l.si,0))return '';return '<p>'+T(l.nom)+(l.formule?' : <b>'+(isFinite(v)?nb(v)+(l.unite?' '+E(l.unite):''):'—')+'</b>':'')+'</p>';}).join('')+(s.hypotheses?'<p class="q-st">Hypothèses : '+T(s.hypotheses)+'</p>':'');}
      z.addEventListener('input',function(ev){var p=ev.target.getAttribute('data-p');if(p){val[p]=+ev.target.value;dessin();}});
      var lg=0;window.addEventListener('resize',function(){if(G.clientWidth!==lg){lg=G.clientWidth;try{dessin();}catch(e){}}});
      try{dessin();}catch(e){G.textContent='Graphique indisponible ('+e.message+').';}},

    methode:function(s,z){
      var cle='labo:'+(L.titre||'')+':'+(s.titre||''),rep={},t0=null,h=null;try{rep=JSON.parse(sessionStorage.getItem(cle)||'{}');}catch(e){}
      var sujets=s.sujets||[];
      z.innerHTML='<div class="lb-barre">'+(sujets.length?'<button type="button" class="btn" data-a="suj">Tirer un sujet</button>':'')+'<button type="button" class="btn" data-a="temps">Chronomètre</button><span class="q-st"></span></div><p class="suj" style="font-weight:600"></p>'+
        s.etapes.map(function(x,i){return '<div class="lb-etape" data-i="'+i+'"><b>'+(i+1)+'. '+T(x.titre)+'</b>'+(x.duree?' <span class="q-st">'+E(x.duree)+'</span>':'')+(x.consigne?'<p>'+T(x.consigne)+'</p>':'')+(x.aide?'<details><summary>Aide</summary><p>'+T(x.aide)+'</p></details>':'')+'<textarea aria-label="'+E(x.titre)+'">'+E(rep[i]||'')+'</textarea></div>';}).join('')+
        '<div class="lb-barre"><button type="button" class="btn" data-a="copier">Copier mon travail</button><button type="button" class="btn" data-a="raz">Effacer</button></div>';
      var st=z.querySelector('.lb-barre .q-st'),ps=z.querySelector('.suj');
      function sujet(i){if(!sujets[i])return;rep.s=i;var x=sujets[i];ps.innerHTML=typeof x==='string'?T(x):T(x.texte)+(x.lien?' <a href="'+E(x.lien)+'"'+(/^https/.test(x.lien)?' target="_blank" rel="noopener"':'')+'>('+E(x.source||'énoncé')+')</a>':'');garder();}
      function garder(){try{sessionStorage.setItem(cle,JSON.stringify(rep));}catch(e){}[].forEach.call(z.querySelectorAll('.lb-etape'),function(x,i){x.classList.toggle('faite',!!(rep[i]||'').trim());});}
      z.addEventListener('input',function(ev){var e=ev.target.closest('.lb-etape');if(e){rep[e.getAttribute('data-i')]=ev.target.value;garder();}});
      z.addEventListener('click',function(ev){var a=ev.target.getAttribute('data-a');
        if(a==='suj')sujet(Math.floor(Math.random()*sujets.length));
        else if(a==='temps'){if(h){clearInterval(h);h=null;return;}t0=Date.now();h=setInterval(function(){var t=Math.floor((Date.now()-t0)/1000);st.textContent=Math.floor(t/60)+' min '+('0'+t%60).slice(-2)+' s';},1000);}
        else if(a==='copier'){var tx=(ps.textContent?ps.textContent+'\n\n':'')+s.etapes.map(function(x,i){return (i+1)+'. '+x.titre+'\n'+(rep[i]||'')+'\n';}).join('\n');
          if(navigator.clipboard)navigator.clipboard.writeText(tx).then(function(){st.textContent='Copié.';},function(){st.textContent='Copie impossible.';});}
        else if(a==='raz'){rep={};ps.textContent='';[].forEach.call(z.querySelectorAll('textarea'),function(x){x.value='';});garder();}});
      if(rep.s!=null)sujet(rep.s);garder();}
  };
  SEC.forEach(function(s){var z=bloc(s);if(TYPES[s.type])TYPES[s.type](s,z);else z.textContent='Type d’outil inconnu : '+s.type;});
})();
